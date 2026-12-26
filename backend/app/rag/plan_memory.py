"""Build the text of a 'plan_summary' memory from a saved plan. Pure function, easy to test."""

from typing import Sequence

MAX_MEMORY_CHARS = 2000
MAX_GOALS_CHARS = 500
MAX_PREFERENCES_CHARS = 300
MAX_SUMMARY_CHARS = 400


def _clip(text: str, limit: int) -> str:
    """Collapse whitespace and cut the text to `limit` characters."""
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def _schedule_by_title(events: Sequence[dict]) -> str:
    """'Gym: Mon 16:30-17:30, Wed 16:30-17:30 | DSA Study: Mon 15:00-16:30'"""
    slots: dict[str, list[str]] = {}
    for event in events:
        title = str(event.get("title") or "").strip()
        day = str(event.get("day") or "").strip()
        start = event.get("start_time")
        end = event.get("end_time")
        if not (title and day and start and end):
            continue  # skip malformed events
        slots.setdefault(title, []).append(f"{day[:3]} {start}-{end}")

    return " | ".join(f"{title}: {', '.join(times)}" for title, times in slots.items())


def build_plan_memory_text(
    goals: str,
    preferences: str,
    week_summary: str,
    events: Sequence[dict],
    total_hours: float,
    plan_date: str,
) -> str:
    parts = [
        f"Weekly plan from {plan_date}.",
        f"Goals: {_clip(goals, MAX_GOALS_CHARS)}.",
        f"Preferences: {_clip(preferences, MAX_PREFERENCES_CHARS)}.",
        f"Summary: {_clip(week_summary, MAX_SUMMARY_CHARS)}",
        f"Total scheduled: {total_hours:g} hours.",
    ]

    schedule = _schedule_by_title(events)
    if schedule:
        parts.append(f"Schedule: {schedule}")

    return _clip(" ".join(parts), MAX_MEMORY_CHARS)