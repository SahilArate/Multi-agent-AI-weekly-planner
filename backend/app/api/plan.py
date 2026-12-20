import json
from datetime import date
from typing import List

from fastapi import APIRouter, Header, HTTPException, WebSocket, WebSocketDisconnect
from loguru import logger
from pydantic import BaseModel

from app.agents.goal_agent import run_goal_agent
from app.agents.orchestrator import run_planning_graph, stream_planning_graph
from app.db.supabase_client import get_user_from_token, supabase

router = APIRouter(prefix="/api", tags=["planning"])


# ── Models ───────────────────────────────────────────
class PlanRequest(BaseModel):
    goals: str


class FullPlanRequest(BaseModel):
    goals: str
    commitments: str = "No existing commitments"
    preferences: str = "I am a morning person, most productive before noon"


class SavePlanRequest(BaseModel):
    goals: str
    commitments: str
    preferences: str
    events: List[dict]
    week_summary: str
    total_hours: float
    duration_weeks: int = 1


# ── Goal parse endpoint ──────────────────────────────
@router.post("/goals/parse")
async def parse_goals(request: PlanRequest):
    try:
        logger.info("Parsing goals")
        return await run_goal_agent(request.goals)
    except Exception as e:
        logger.error(f"Goal Agent failed: {e}")
        raise HTTPException(status_code=500, detail="Could not parse your goals.")


# ── Full plan REST endpoint ──────────────────────────
@router.post("/plan/generate")
async def generate_plan(request: FullPlanRequest):
    try:
        logger.info("Starting full multi-agent planning...")
        result = await run_planning_graph(
            request.goals, request.commitments, request.preferences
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
async def save_plan(request: SavePlanRequest, authorization: str = Header(None)):
    token = authorization.replace("Bearer ", "") if authorization else None
    user_id = get_user_from_token(token)

    if not user_id:
        raise HTTPException(status_code=401, detail="Please log in to save a plan.")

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
        logger.success(f"Plan saved for user: {user_id}")
        return {"status": "success", "plan_id": data.data[0]["id"]}
    except Exception as e:
        logger.error(f"Save plan failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ── Get plans endpoint ───────────────────────────────
@router.get("/plans/me")
async def get_plans(authorization: str = Header(None)):
    token = authorization.replace("Bearer ", "") if authorization else None
    user_id = get_user_from_token(token)

    if not user_id:
        raise HTTPException(status_code=401, detail="Please log in to view your plans.")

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
        logger.error(f"Get plans failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ── WebSocket endpoint ───────────────────────────────
@router.websocket("/ws/plan")
async def websocket_plan(websocket: WebSocket):
    await websocket.accept()
    logger.info("WebSocket connection opened")

    try:
        request = json.loads(await websocket.receive_text())

        goals = (request.get("goals") or "").strip()
        commitments = request.get("commitments") or "No existing commitments"
        preferences = request.get("preferences") or "I am a morning person"

        if not goals:
            await websocket.send_text(json.dumps({
                "agent": "system",
                "status": "error",
                "message": "Please enter your goals first.",
                "data": None,
            }))
            return

        async for event in stream_planning_graph(goals, commitments, preferences):
            await websocket.send_text(json.dumps(event))
            logger.info("WS sent: {} - {}", event["agent"], event["status"])

        logger.success("WebSocket planning complete")

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected by client")
    except Exception as e:
        logger.exception(f"WebSocket error: {e}")
        await websocket.send_text(json.dumps({
            "agent": "system",
            "status": "error",
            "message": "Something went wrong while planning. Please try again.",
            "data": None,
        }))
    finally:
        logger.info("WebSocket connection closed")