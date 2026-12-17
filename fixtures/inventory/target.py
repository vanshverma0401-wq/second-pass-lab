"""All-or-nothing reservations against a warehouse stock ledger."""

from typing import Dict, List, Tuple


def reserve(stock: Dict[str, int], order: List[Tuple[str, int]]) -> bool:
    """Deduct an order in place if the warehouse can fill it."""
    for item, units in order:
        if stock.get(item, 0) < units:
            return False

    for item, units in order:
        stock[item] -= units
    return True
