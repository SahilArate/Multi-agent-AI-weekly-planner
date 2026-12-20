"""Pure, deterministic time helpers. No LLM calls in this file, so it is easy to test."""

DAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]

DAY_START_MINUTES = 6 * 60   # 06:00
DAY_END_MINUTES = 23 * 60    # 23:00
MIN_SLOT_MINUTES = 60        # ignore free gaps shorter than 1 hour

Interval = tuple[int, int]


def to_minutes(hhmm: str) -> int:
    """'09:30' -> 570. Raises ValueError for anything that is not a valid time."""
    hours_text, minutes_text = hhmm.strip().split(":")
    hours, minutes = int(hours_text), int(minutes_text)
    total = hours * 60 + minutes
    if not 0 <= minutes <= 59 or not 0 <= total <= 24 * 60:
        raise ValueError(f"Invalid time: {hhmm}")
    return total


def to_hhmm(minutes: int) -> str:
    """570 -> '09:30'."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def merge_intervals(intervals: list[Interval]) -> list[Interval]:
    """Combine overlapping or touching intervals into one."""
    merged: list[list[int]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(start, end) for start, end in merged]


def free_intervals(
    busy: list[Interval],
    day_start: int = DAY_START_MINUTES,
    day_end: int = DAY_END_MINUTES,
    min_length: int = MIN_SLOT_MINUTES,
) -> list[Interval]:
    """Return the gaps between busy blocks inside the day window."""
    clipped = [
        (max(start, day_start), min(end, day_end))
        for start, end in busy
        if end > start and end > day_start and start < day_end
    ]

    free: list[Interval] = []
    cursor = day_start
    for start, end in merge_intervals(clipped):
        if start - cursor >= min_length:
            free.append((cursor, start))
        cursor = max(cursor, end)

    if day_end - cursor >= min_length:
        free.append((cursor, day_end))
    return free