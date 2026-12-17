"""Count consecutive training days on an athlete's calendar."""

from datetime import datetime, timedelta, timezone
from typing import List


def longest_streak(sessions: List[datetime], local_offset_minutes: int) -> int:
    """Return the longest run of consecutive days with a workout."""
    local_zone = timezone(timedelta(minutes=local_offset_minutes))
    days = sorted({session.astimezone(local_zone).date() for session in sessions})
    best = current = 0
    previous = None
    for day in days:
        if previous is not None and day - previous == timedelta(days=1):
            current += 1
        else:
            current = 1
        best = max(best, current)
        previous = day
    return best
