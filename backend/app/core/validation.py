"""Deterministic checks for a weekly schedule. No LLM calls, so it is easy to test."""

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Protocol, Sequence

from app.core.scheduling import DAYS, to_hhmm, to_minutes

MAX_HOURS_PER_DAY = 10.0
GOAL_TOLERANCE_RATIO = 0.25      # allow 25% difference from the goal's hours
GOAL_TOLERANCE_MIN_HOURS = 1.0   # but never less than 1 hour of slack


class HasTimes(Protocol):
    day: str
    start_time: str
    end_time: str


class HasEventInfo(HasTimes, Protocol):
    title: str


class HasGoalHours(Protocol):
    title: str
    hours_per_week: float


@dataclass
class ValidationResult:
    issues: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues


def _span(item: HasTimes) -> tuple[int, int]:
    return to_minutes(item.start_time), to_minutes(item.end_time)


def find_overlaps(events: Sequence[HasEventInfo]) -> list[str]:
    """Two events on the same day must not share any time."""
    by_day: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    for event in events:
        start, end = _span(event)
        by_day[event.day].append((start, end, event.title))

    issues: list[str] = []
    for day in DAYS:
        for first, second in combinations(sorted(by_day.get(day, [])), 2):
            if second[0] < first[1]:
                issues.append(
                    f"{day}: '{first[2]}' ({to_hhmm(first[0])}-{to_hhmm(first[1])}) "
                    f"overlaps '{second[2]}' ({to_hhmm(second[0])}-{to_hhmm(second[1])})"
                )
    return issues


def find_outside_free_slots(
    events: Sequence[HasEventInfo], free_slots: Sequence[HasTimes]
) -> list[str]:
    """Every event must fit fully inside one free slot of its day."""
    free_by_day: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for slot in free_slots:
        free_by_day[slot.day].append(_span(slot))

    issues: list[str] = []
    for event in events:
        start, end = _span(event)
        fits = any(f_start <= start and end <= f_end for f_start, f_end in free_by_day[event.day])
        if not fits:
            issues.append(
                f"{event.day}: '{event.title}' ({event.start_time}-{event.end_time}) "
                "is not inside a free slot"
            )
    return issues


def find_overloaded_days(
    events: Sequence[HasEventInfo], max_hours: float = MAX_HOURS_PER_DAY
) -> list[str]:
    """No day may have more than max_hours of scheduled tasks."""
    minutes_by_day: dict[str, int] = defaultdict(int)
    for event in events:
        start, end = _span(event)
        minutes_by_day[event.day] += end - start

    return [
        f"{day}: {minutes_by_day[day] / 60:.1f}h scheduled, the limit is {max_hours:g}h"
        for day in DAYS
        if minutes_by_day[day] / 60 > max_hours
    ]


def find_goal_mismatches(
    events: Sequence[HasEventInfo], goals: Sequence[HasGoalHours]
) -> list[str]:
    """Each goal's scheduled hours must be close to what the goal asked for.

    Events are matched to goals by title (case-insensitive).
    """
    hours_by_title: dict[str, float] = defaultdict(float)
    for event in events:
        start, end = _span(event)
        hours_by_title[event.title.strip().lower()] += (end - start) / 60

    issues: list[str] = []
    for goal in goals:
        scheduled = round(hours_by_title.get(goal.title.strip().lower(), 0.0), 1)
        target = goal.hours_per_week
        tolerance = max(GOAL_TOLERANCE_MIN_HOURS, target * GOAL_TOLERANCE_RATIO)
        if abs(scheduled - target) > tolerance:
            issues.append(
                f"'{goal.title}': {scheduled}h scheduled, but the goal needs about {target:g}h per week"
            )
    return issues


def validate_schedule(
    events: Sequence[HasEventInfo],
    free_slots: Sequence[HasTimes],
    goals: Sequence[HasGoalHours],
) -> ValidationResult:
    """Run every check and collect the problems in one list."""
    issues = (
        find_overlaps(events)
        + find_outside_free_slots(events, free_slots)
        + find_overloaded_days(events)
        + find_goal_mismatches(events, goals)
    )
    return ValidationResult(issues=issues)