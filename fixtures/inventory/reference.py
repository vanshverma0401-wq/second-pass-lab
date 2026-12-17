"""All-or-nothing reservations against a warehouse stock ledger."""

from collections import Counter
from typing import Dict, List, Tuple


def reserve(stock: Dict[str, int], order: List[Tuple[str, int]]) -> bool:
    """Deduct an order in place if the warehouse can fill it."""
    requested = Counter()
    for item, units in order:
        requested[item] += units
        if stock.get(item, 0) < requested[item]:
            return False

    for item, units in requested.items():
        stock[item] -= units
    return True
