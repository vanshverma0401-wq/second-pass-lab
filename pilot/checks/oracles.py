"""Specification models for trusted-side use only. No candidate imports."""

from collections import Counter
from fractions import Fraction
from functools import cache

_KG = {"kg": Fraction(1), "lb": Fraction(45359237, 100000000)}


def event_history(case):
    records = [record for source in case["sources"] for record in source]
    kept = []
    for name in {item["id"] for item in records}:
        history = [item for item in records if item["id"] == name]
        last = max(history, key=lambda item: item["revision"])
        if not last["deleted"] and case["start"] <= last["tick"] < case["end"]:
            kept.append(last.copy())
    return sorted(kept, key=lambda item: (item["tick"], item["id"]))


def readiness(case):
    jobs = case["jobs"]
    complete = set(case["completed"])

    # Can a job finish within k rounds? Even on cycles the horizon shrinks.
    # A reachable job needs at most one round per outstanding job.
    @cache
    def feasible(name, k):
        if name in complete:
            return True
        return k > 0 and all(feasible(parent, k - 1) for parent in jobs[name])

    pending = sorted(jobs.keys() - complete)
    by_round = [[] for _ in pending]
    blocked = []
    for name in pending:
        for index, wave in enumerate(by_round):
            if feasible(name, index + 1):
                wave.append(name)
                break
        else:
            blocked.append(name)
    return {"waves": [wave for wave in by_round if wave], "unresolved": blocked}


def credits(case):
    # A ticket represents one unit. Its position defines spending priority.
    grants = sorted(case["grants"], key=lambda g: (g["expiry"], g["id"]))
    tickets = [grant for grant in grants for _ in range(grant["units"])]
    unused = set(range(len(tickets)))

    def active(tick):
        for index, grant in enumerate(tickets):
            if index in unused and grant["issue"] <= tick < grant["expiry"]:
                yield index

    decisions = []
    for request in sorted(case["requests"], key=lambda r: (r["tick"], r["id"])):
        if request["tick"] > case["T"]:
            break
        available = list(active(request["tick"]))
        units = request["units"]
        accepted = len(available) >= units
        if accepted:
            unused.difference_update(available[:units])
        decisions.append({"id": request["id"], "accepted": accepted})

    counts = Counter(tickets[i]["id"] for i in active(case["T"]))
    return {"decisions": decisions, "balances": dict(counts)}


def _round_total(amount):
    cents, remainder = divmod(100 * amount.numerator, amount.denominator)
    if 2 * remainder >= amount.denominator:
        cents += 1
    return f"{cents // 100}.{cents % 100:02d}"


def workouts(case):
    groups = {}
    for row in case["sets"]:
        key = row["workout"], row["exercise"]
        kg = Fraction(row["weight"]) * row["reps"] * _KG[row["unit"]]
        groups[key] = groups.get(key, 0) + kg
    return [
        {"workout": workout, "exercise": exercise,
         "total": _round_total(kg / _KG[case["display"]])}
        for (workout, exercise), kg in sorted(groups.items())
    ]
