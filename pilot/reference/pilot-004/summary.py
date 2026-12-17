from decimal import Decimal, localcontext

from records import grouped
from units import display, kilograms


def solve(case):
    rows = []
    with localcontext() as context:
        context.prec = 40
        for group in grouped(case["sets"]):
            total = sum((kilograms(item) for item in group), Decimal(0))
            rows.append({
                "workout": group[0]["workout"],
                "exercise": group[0]["exercise"],
                "total": display(total, case["display"]),
            })
    return sorted(rows, key=lambda row: (row["workout"], row["exercise"]))
