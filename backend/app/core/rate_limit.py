"""Per-user sliding window rate limiting (in memory)."""

import math
import time
from collections import defaultdict, deque
from functools import lru_cache
from typing import Callable, Deque, Optional

from fastapi import HTTPException

from app.core.config import get_settings


class SlidingWindowLimiter:
    """Allows at most `max_calls` per `window_seconds` for each key."""

    def __init__(
        self,
        max_calls: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._clock = clock
        self._calls: dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> Optional[int]:
        """Record a call.

        Returns None if the call is allowed, otherwise the number of
        seconds to wait before the next call would be allowed.
        """
        now = self._clock()
        calls = self._calls[key]

        while calls and now - calls[0] >= self.window_seconds:
            calls.popleft()

        if len(calls) >= self.max_calls:
            return math.ceil(self.window_seconds - (now - calls[0]))

        calls.append(now)
        return None


@lru_cache
def get_plan_limiter() -> SlidingWindowLimiter:
    return SlidingWindowLimiter(get_settings().plan_rate_limit_per_hour, 3600)


@lru_cache
def get_chat_limiter() -> SlidingWindowLimiter:
    return SlidingWindowLimiter(get_settings().chat_rate_limit_per_hour, 3600)


def wait_message(retry_after: int) -> str:
    minutes = max(1, math.ceil(retry_after / 60))
    return f"You have reached the hourly limit. Please try again in about {minutes} minute(s)."


def enforce_http_limit(limiter: SlidingWindowLimiter, key: str) -> None:
    """Raise HTTP 429 when the user is over the limit."""
    retry_after = limiter.check(key)
    if retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail=wait_message(retry_after),
            headers={"Retry-After": str(retry_after)},
        )