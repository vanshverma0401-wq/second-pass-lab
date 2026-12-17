"""Frame lookup for a replay timeline."""

from bisect import bisect_left
from typing import List, Optional


def seek_frame(ticks: List[int], position: int) -> Optional[int]:
    """Find the most recent frame available at the requested position."""
    boundary = bisect_left(ticks, position)
    if boundary < len(ticks) and ticks[boundary] == position:
        return boundary
    return boundary - 1 if boundary else None
