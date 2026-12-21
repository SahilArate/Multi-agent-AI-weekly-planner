"""Authentication helpers shared by REST and WebSocket routes."""

from typing import Optional

from fastapi import Header, HTTPException
from fastapi.concurrency import run_in_threadpool

from app.db.supabase_client import get_user_from_token


async def authenticate_token(token: Optional[str]) -> Optional[str]:
    """Return the user id for a valid token, otherwise None.

    The Supabase client is synchronous, so it runs in a thread
    and does not block the event loop.
    """
    if not token:
        return None
    return await run_in_threadpool(get_user_from_token, token)


async def get_current_user_id(authorization: Optional[str] = Header(default=None)) -> str:
    """FastAPI dependency: returns the logged-in user's id or raises 401."""
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    user_id = await authenticate_token(token)
    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Please log in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_id