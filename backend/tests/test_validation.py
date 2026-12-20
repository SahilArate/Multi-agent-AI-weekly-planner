from types import SimpleNamespace as NS

from app.core.scheduling import DAYS
from app.core.validation import (
    find_goal_mismatches,
    find_outside_free_slots,
    find_overlaps,
    find_overloaded_days,
    validate_schedule,
)


def ev(title: str, day: str, start: str, end: str):
    return NS(title=title, day=day, start_time=start, end_time=end)


def test_overlap_is_detected():
    events = [ev("A", "Monday", "09:00", "11:00"), ev("B", "Monday", "10:30", "12:00")]
    assert len(find_overlaps(events)) == 1


def test_back_to_back_events_are_not_an_overlap():
    events = [ev("A", "Monday", "09:00", "10:00"), ev("B", "Monday", "10:00", "11:00")]
    assert find_overlaps(events) == []


def test_event_outside_free_slot_is_flagged():
    free = [ev("", "Monday", "06:00", "09:00")]
    events = [ev("A", "Monday", "08:00", "10:00")]
    assert len(find_outside_free_slots(events, free)) == 1


def test_event_inside_free_slot_is_fine():
    free = [ev("", "Monday", "06:00", "09:00")]
    events = [ev("A", "Monday", "07:00", "09:00")]
    assert find_outside_free_slots(events, free) == []


def test_overloaded_day_is_flagged():
    events = [ev("A", "Monday", "06:00", "17:00")]  # 11 hours
    assert len(find_overloaded_days(events)) == 1


def test_goal_with_too_many_hours_is_flagged():
    goals = [NS(title="Gym", hours_per_week=3.0)]
    events = [ev("Gym", day, "17:00", "18:00") for day in DAYS[:5]]  # 5 hours
    assert len(find_goal_mismatches(events, goals)) == 1


def test_goal_within_tolerance_is_fine():
    goals = [NS(title="DSA Study", hours_per_week=14.0)]
    events = [ev("DSA Study", day, "06:00", "08:00") for day in DAYS[:6]]  # 12 hours
    assert find_goal_mismatches(events, goals) == []


def test_goal_with_no_events_is_flagged():
    goals = [NS(title="Reading", hours_per_week=2.0)]
    assert len(find_goal_mismatches([], goals)) == 1


def test_clean_schedule_has_no_issues():
    events = [ev("DSA Study", "Monday", "06:00", "08:00")]
    free = [ev("", "Monday", "06:00", "09:00")]
    goals = [NS(title="DSA Study", hours_per_week=2.0)]
    result = validate_schedule(events, free, goals)
    assert result.ok
    assert result.issues == []