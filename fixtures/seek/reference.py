"""Frame lookup for a replay timeline."""

from bisect import bisect_right
from typing import List, Optional


def seek_frame(ticks: List[int], position: int) -> Optional[int]:
    """Find the most recent frame available at the requested position."""
    boundary = bisect_right(ticks, position)
    return boundary - 1 if boundary else None
