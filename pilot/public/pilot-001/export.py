from events import in_window, records
from merge import latest


def solve(case):
    selected = (
        event for event in records(case["sources"])
        if in_window(event, case["start"], case["end"])
    )
    page = [event for event in latest(selected) if not event["deleted"]]
    return sorted(page, key=lambda event: event["tick"])
