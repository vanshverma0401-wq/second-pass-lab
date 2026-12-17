from events import in_window, records
from merge import latest


def solve(case):
    winners = latest(records(case["sources"]))
    page = [
        event for event in winners
        if not event["deleted"] and in_window(event, case["start"], case["end"])
    ]
    return sorted(page, key=lambda event: (event["tick"], event["id"]))
