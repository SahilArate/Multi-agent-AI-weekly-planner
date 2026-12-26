import asyncio
import json
from datetime import date
from typing import List

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from loguru import logger
from pydantic import BaseModel, Field

from app.agents.goal_agent import run_goal_agent
from app.agents.orchestrator import run_planning_graph, stream_planning_graph
from app.core.rate_limit import (
    enforce_http_limit,
    get_chat_limiter,
    get_plan_limiter,
    wait_message,
)
from app.core.security import authenticate_token, get_current_user_id
from app.db.supabase_client import supabase
from app.rag.memory import save_memory
from app.rag.plan_memory import build_plan_memory_text

router = APIRouter(prefix="/api", tags=["planning"])

MAX_GOALS_CHARS = 2000
MAX_COMMITMENTS_CHARS = 2000
MAX_PREFERENCES_CHARS = 1000
WS_FIRST_MESSAGE_TIMEOUT_SECONDS = 15


# ── Models ───────────────────────────────────────────
class PlanRequest(BaseModel):
    goals: str = Field(min_length=1, max_length=MAX_GOALS_CHARS)


class FullPlanRequest(BaseModel):
    goals: str = Field(min_length=1, max_length=MAX_GOALS_CHARS)
    commitments: str = Field(default="No existing commitments", max_length=MAX_COMMITMENTS_CHARS)
    preferences: str = Field(
        default="I am a morning person, most productive before noon",
        max_length=MAX_PREFERENCES_CHARS,
    )


class SavePlanRequest(BaseModel):
    goals: str = Field(max_length=MAX_GOALS_CHARS)
    commitments: str = Field(max_length=MAX_COMMITMENTS_CHARS)
    preferences: str = Field(max_length=MAX_PREFERENCES_CHARS)
    events: List[dict] = Field(max_length=500)
    week_summary: str = Field(max_length=2000)
    total_hours: float
    duration_weeks: int = Field(default=1, ge=1, le=52)


# ── Goal parse endpoint ──────────────────────────────
@router.post("/goals/parse")
async def parse_goals(request: PlanRequest, user_id: str = Depends(get_current_user_id)):
    enforce_http_limit(get_chat_limiter(), user_id)
    try:
        logger.info("Parsing goals")
        return await run_goal_agent(request.goals)
    except Exception as e:
        logger.exception(f"Goal Agent failed: {e}")
        raise HTTPException(status_code=500, detail="Could not parse your goals.")


# ── Full plan REST endpoint ──────────────────────────
@router.post("/plan/generate")
async def generate_plan(request: FullPlanRequest, user_id: str = Depends(get_current_user_id)):
    enforce_http_limit(get_plan_limiter(), user_id)
    try:
        logger.info("Starting full multi-agent planning...")
        result = await run_planning_graph(
            request.goals, request.commitments, request.preferences, user_id=user_id
        )
        return {
            "status": "success",
            "plan": result.plan.model_dump(),
            "validation_issues": result.issues,
            "attempts": result.attempts,
            "agents_used": [
                "Goal Agent",
                "Calendar Agent",
                "Energy Agent",
                "Balance Agent",
                "Planner Agent",
                "Validator",
            ],
        }
    except Exception as e:
        logger.exception(f"Planning failed: {e}")
        raise HTTPException(status_code=500, detail="Planning failed. Please try again.")


# ── Save plan endpoint ───────────────────────────────
@router.post("/plan/save")
async def save_plan(
    request: SavePlanRequest,
    background_tasks: BackgroundTasks,
    user_id: str = Depends(get_current_user_id),
):
    try:
        data = supabase.table("plans").insert({
            "user_id": user_id,
            "goals": request.goals,
            "commitments": request.commitments,
            "preferences": request.preferences,
            "week_start": str(date.today()),
            "events": request.events,
            "week_summary": request.week_summary,
            "total_hours": request.total_hours,
            "duration_weeks": request.duration_weeks,
        }).execute()
    except Exception as e:
        logger.exception(f"Save plan failed: {e}")
        raise HTTPException(status_code=500, detail="Could not save the plan.")

    plan_id = data.data[0]["id"]
    logger.success(f"Plan saved for user: {user_id}")

    # Remember this plan for next time. Runs after the response is sent.
    background_tasks.add_task(
        save_memory,
        user_id,
        "plan_summary",
        build_plan_memory_text(
            goals=request.goals,
            preferences=request.preferences,
            week_summary=request.week_summary,
            events=request.events,
            total_hours=request.total_hours,
            plan_date=str(date.today()),
        ),
        {"plan_id": str(plan_id), "total_hours": request.total_hours},
        str(plan_id),
    )

    return {"status": "success", "plan_id": plan_id}


# ── Get plans endpoint ───────────────────────────────
@router.get("/plans/me")
async def get_plans(user_id: str = Depends(get_current_user_id)):
    try:
        data = (
            supabase.table("plans")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .execute()
        )
        return {"status": "success", "plans": data.data}
    except Exception as e:
        logger.exception(f"Get plans failed: {e}")
        raise HTTPException(status_code=500, detail="Could not load your plans.")


# ── WebSocket endpoint ───────────────────────────────
async def _send_error(websocket: WebSocket, message: str) -> None:
    await websocket.send_text(json.dumps({
        "agent": "system",
        "status": "error",
        "message": message,
        "data": None,
    }))


@router.websocket("/ws/plan")
async def websocket_plan(websocket: WebSocket):
    await websocket.accept()
    logger.info("WebSocket connection opened")

    try:
        raw = await asyncio.wait_for(
            websocket.receive_text(), timeout=WS_FIRST_MESSAGE_TIMEOUT_SECONDS
        )
        request = json.loads(raw)
        if not isinstance(request, dict):
            await _send_error(websocket, "Invalid request.")
            return

        # The token travels in the message body, not in the URL, so it stays out of logs
        user_id = await authenticate_token(request.get("token"))
        if not user_id:
            await _send_error(websocket, "Please log in to generate a plan.")
            return

        retry_after = get_plan_limiter().check(user_id)
        if retry_after is not None:
            await _send_error(websocket, wait_message(retry_after))
            return

        goals = (request.get("goals") or "").strip()
        commitments = request.get("commitments") or "No existing commitments"
        preferences = request.get("preferences") or "I am a morning person"

        if not goals:
            await _send_error(websocket, "Please enter your goals first.")
            return
        if (
            len(goals) > MAX_GOALS_CHARS
            or len(commitments) > MAX_COMMITMENTS_CHARS
            or len(preferences) > MAX_PREFERENCES_CHARS
        ):
            await _send_error(websocket, "Your input is too long. Please shorten it.")
            return

        async for event in stream_planning_graph(
            goals, commitments, preferences, user_id=user_id
        ):
            await websocket.send_text(json.dumps(event))
            logger.info("WS sent: {} - {}", event["agent"], event["status"])

        logger.success("WebSocket planning complete for user {}", user_id)

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected by client")
    except asyncio.TimeoutError:
        logger.warning("WebSocket closed: no request received in time")
    except Exception as e:
        logger.exception(f"WebSocket error: {e}")
        try:
            await _send_error(websocket, "Something went wrong while planning. Please try again.")
        except Exception:
            pass
    finally:
        logger.info("WebSocket connection closed")