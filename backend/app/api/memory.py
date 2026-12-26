from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from loguru import logger
from pydantic import BaseModel, Field, field_validator

from app.core.rate_limit import enforce_http_limit, get_chat_limiter
from app.core.security import get_current_user_id
from app.db.supabase_client import supabase
from app.rag.memory import save_memory

router = APIRouter(prefix="/api", tags=["memory"])

MAX_LISTED_MEMORIES = 100
MIN_FEEDBACK_CHARS = 3
MAX_FEEDBACK_CHARS = 500


class FeedbackRequest(BaseModel):
    message: str = Field(max_length=MAX_FEEDBACK_CHARS)
    kind: Literal["feedback", "completion"] = "feedback"
    plan_id: Optional[str] = Field(default=None, max_length=64)

    @field_validator("message")
    @classmethod
    def message_must_have_content(cls, value: str) -> str:
        value = value.strip()
        if len(value) < MIN_FEEDBACK_CHARS:
            raise ValueError(f"Feedback must be at least {MIN_FEEDBACK_CHARS} characters")
        return value


def _require_database() -> None:
    if supabase is None:
        raise HTTPException(status_code=503, detail="Database is not available.")


def _list_rows(user_id: str) -> list[dict]:
    response = (
        supabase.table("user_memories")
        .select("id, kind, content, metadata, created_at")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(MAX_LISTED_MEMORIES)
        .execute()
    )
    return response.data or []


def _delete_rows(user_id: str, memory_id: Optional[str]) -> list[dict]:
    # Always filtered by user_id, so one user can never touch another user's rows
    query = supabase.table("user_memories").delete().eq("user_id", user_id)
    if memory_id:
        query = query.eq("id", memory_id)
    return query.execute().data or []


@router.post("/feedback")
async def send_feedback(
    request: FeedbackRequest, user_id: str = Depends(get_current_user_id)
):
    enforce_http_limit(get_chat_limiter(), user_id)

    metadata = {"plan_id": request.plan_id} if request.plan_id else {}
    saved = await save_memory(user_id, request.kind, request.message, metadata)
    if not saved:
        raise HTTPException(
            status_code=503,
            detail="Could not save your feedback right now. Please try again.",
        )
    return {"status": "saved"}


@router.get("/memories")
async def list_memories(user_id: str = Depends(get_current_user_id)):
    _require_database()
    try:
        rows = await run_in_threadpool(_list_rows, user_id)
    except Exception as exc:
        logger.exception("Listing memories failed: {}", exc)
        raise HTTPException(status_code=500, detail="Could not load your memories.")
    return {"memories": rows}


@router.delete("/memories/{memory_id}")
async def delete_memory(memory_id: UUID, user_id: str = Depends(get_current_user_id)):
    _require_database()
    try:
        deleted = await run_in_threadpool(_delete_rows, user_id, str(memory_id))
    except Exception as exc:
        logger.exception("Deleting memory failed: {}", exc)
        raise HTTPException(status_code=500, detail="Could not delete the memory.")
    return {"status": "deleted", "count": len(deleted)}


@router.delete("/memories")
async def delete_all_memories(user_id: str = Depends(get_current_user_id)):
    _require_database()
    try:
        deleted = await run_in_threadpool(_delete_rows, user_id, None)
    except Exception as exc:
        logger.exception("Clearing memories failed: {}", exc)
        raise HTTPException(status_code=500, detail="Could not delete your memories.")
    return {"status": "deleted", "count": len(deleted)}