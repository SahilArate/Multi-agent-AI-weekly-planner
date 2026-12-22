from app.rag.plan_memory import MAX_MEMORY_CHARS, build_plan_memory_text

EVENTS = [
    {"title": "Gym", "day": "Monday", "start_time": "16:30", "end_time": "17:30"},
    {"title": "DSA Study", "day": "Monday", "start_time": "15:00", "end_time": "16:30"},
    {"title": "Gym", "day": "Wednesday", "start_time": "16:30", "end_time": "17:30"},
]


def build(**overrides) -> str:
    values = dict(
        goals="Study DSA, gym 3 times a week",
        preferences="Morning person",
        week_summary="Busy mornings, lighter evenings.",
        events=EVENTS,
        total_hours=38.0,
        plan_date="2026-12-21",
    )
    values.update(overrides)
    return build_plan_memory_text(**values)


def test_groups_events_by_title():
    text = build()
    assert "Gym: Mon 16:30-17:30, Wed 16:30-17:30" in text
    assert "DSA Study: Mon 15:00-16:30" in text


def test_includes_goals_summary_and_hours():
    text = build()
    assert "Study DSA, gym 3 times a week" in text
    assert "Busy mornings, lighter evenings." in text
    assert "38 hours" in text


def test_stays_within_the_memory_size_limit():
    many_events = [
        {"title": f"Task {i}", "day": "Monday", "start_time": "06:00", "end_time": "07:00"}
        for i in range(300)
    ]
    text = build(goals="x" * 5000, events=many_events)
    assert len(text) <= MAX_MEMORY_CHARS


def test_malformed_events_are_ignored():
    text = build(events=[{"title": "Only a title"}, {}])
    assert "Schedule:" not in text