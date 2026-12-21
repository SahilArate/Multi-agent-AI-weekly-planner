from typing import List, Literal

from loguru import logger
from pydantic import BaseModel, Field

from app.core.llm import run_structured
from app.core.scheduling import (
    DAYS,
    free_intervals,
    merge_intervals,
    to_hhmm,
    to_minutes,
)

Day = Literal[
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"
]


# ── Output shape (unchanged, so the API and frontend keep working) ──
class TimeSlot(BaseModel):
    day: str
    start_time: str
    end_time: str
    is_free: bool


class CalendarAgentOutput(BaseModel):
    free_slots: List[TimeSlot]
    busy_slots: List[TimeSlot]
    total_free_hours: float
    summary: str


# ── What the LLM extracts (this is the only thing it does) ──────────
class BusyBlock(BaseModel):
    day: Day
    start_time: str = Field(description="24-hour time as HH:MM, for example 09:00")
    end_time: str = Field(description="24-hour time as HH:MM, for example 15:30")
    label: str = Field(description="Short name of the commitment, for example College")


class ExtractedCommitments(BaseModel):
    blocks: List[BusyBlock]


SYSTEM_PROMPT = """You are the Calendar Agent in a multi-agent weekly planning system.

Read the user's existing commitments and list every busy time block.

Rules:
- Create one block per day. Expand ranges like "Monday to Friday" into 5 blocks
  and "daily" or "every day" into 7 blocks.
- Convert all times to 24-hour HH:MM format (3pm becomes 15:00).
- Only include commitments that have a clear start and end time.
- If the user has no commitments, return an empty list."""


async def run_calendar_agent(existing_commitments: str) -> CalendarAgentOutput:
    logger.info("Calendar Agent started")

    extracted = await run_structured(
        system=SYSTEM_PROMPT,
        human="My existing commitments this week: {commitments}",
        schema=ExtractedCommitments,
        variables={"commitments": existing_commitments},
    )

    # Group the busy blocks by day (skip anything with bad times)
    busy_by_day: dict[str, list[tuple[int, int]]] = {day: [] for day in DAYS}
    for block in extracted.blocks:
        try:
            start = to_minutes(block.start_time)
            end = to_minutes(block.end_time)
        except ValueError:
            logger.warning("Skipping block with invalid time: {}", block)
            continue
        if end <= start:
            logger.warning("Skipping block that ends before it starts: {}", block)
            continue
        busy_by_day[block.day].append((start, end))

    # Plain-code calculation of busy and free slots
    busy_slots: List[TimeSlot] = []
    free_slots: List[TimeSlot] = []
    total_free_minutes = 0
    days_with_free_time = 0

    for day in DAYS:
        for start, end in merge_intervals(busy_by_day[day]):
            busy_slots.append(
                TimeSlot(day=day, start_time=to_hhmm(start), end_time=to_hhmm(end), is_free=False)
            )

        day_free = free_intervals(busy_by_day[day])
        if day_free:
            days_with_free_time += 1
        for start, end in day_free:
            total_free_minutes += end - start
            free_slots.append(
                TimeSlot(day=day, start_time=to_hhmm(start), end_time=to_hhmm(end), is_free=True)
            )

    total_free_hours = round(total_free_minutes / 60, 1)
    result = CalendarAgentOutput(
        free_slots=free_slots,
        busy_slots=busy_slots,
        total_free_hours=total_free_hours,
        summary=f"You have {total_free_hours} free hours this week across {days_with_free_time} days",
    )

    logger.success("Calendar Agent done: {} free hours", total_free_hours)
    return result