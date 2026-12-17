"""Strict contract checks for private inputs. Error messages omit case data."""

import re


def _require(condition):
    if not condition:
        raise ValueError("invalid task input")


def _object(value, *keys):
    _require(type(value) is dict and value.keys() == set(keys))


def _array(value, limit):
    _require(type(value) is list and len(value) <= limit)
    return value


def _integer(value, low=-100, high=100):
    _require(type(value) is int and low <= value <= high)


def _identifier(value):
    _require(type(value) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,16}", value))


def _unit(value):
    _require(type(value) is str and value in ("kg", "lb"))


def event_history(case):
    _object(case, "sources", "start", "end")
    _integer(case["start"])
    _integer(case["end"], case["start"])
    seen = {}
    count = 0
    for source in _array(case["sources"], 6):
        for event in _array(source, 30):
            count += 1
            _object(event, "id", "revision", "tick", "payload", "deleted")
            _identifier(event["id"])
            _integer(event["revision"], 0, 100)
            _integer(event["tick"])
            payload = event["payload"]
            _require(type(payload) is str and re.fullmatch(r"[ -~]{0,32}", payload))
            _require(type(event["deleted"]) is bool)
            key = event["id"], event["revision"]
            _require(seen.setdefault(key, event) == event)
    _require(count <= 30)


def readiness(case):
    _object(case, "jobs", "completed")
    jobs = case["jobs"]
    _require(type(jobs) is dict and len(jobs) <= 8)
    for job, parents in jobs.items():
        _identifier(job)
        for name in _array(parents, 12):
            _identifier(name)
            _require(name in jobs)
    completed = _array(case["completed"], 8)
    for name in completed:
        _identifier(name)
        _require(name in jobs)
    _require(len(completed) == len(set(completed)))


def credits(case):
    _object(case, "grants", "requests", "T")
    _integer(case["T"])
    seen = set()
    for grant in _array(case["grants"], 12):
        _object(grant, "id", "issue", "expiry", "units")
        _integer(grant["issue"])
        _integer(grant["expiry"], grant["issue"] + 1)
        _integer(grant["units"], 1, 30)
        _identifier(grant["id"])
        _require(grant["id"] not in seen)
        seen.add(grant["id"])
    for request in _array(case["requests"], 12):
        _object(request, "id", "tick", "units")
        _integer(request["tick"])
        _integer(request["units"], 1, 60)
        _identifier(request["id"])
        _require(request["id"] not in seen)
        seen.add(request["id"])


def workouts(case):
    _object(case, "sets", "display")
    _unit(case["display"])
    for row in _array(case["sets"], 30):
        _object(row, "workout", "exercise", "weight", "unit", "reps")
        _identifier(row["workout"])
        _identifier(row["exercise"])
        _integer(row["reps"], 1, 100)
        _unit(row["unit"])
        weight = row["weight"]
        _require(type(weight) is str
                 and re.fullmatch(r"[0-9]{1,5}(\.[0-9]{1,8})?", weight)
                 and weight.strip("0."))
