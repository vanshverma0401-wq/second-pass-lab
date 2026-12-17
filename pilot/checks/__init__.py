"""Independent, private specifications for the four offline pilot tasks."""

from random import Random

from . import domain, oracles

__all__ = ["oracle", "cases", "validate"]

_TASKS = {
    "pilot-001": "event_history",
    "pilot-002": "readiness",
    "pilot-003": "credits",
    "pilot-004": "workouts",
}


def _task(task_id):
    if type(task_id) is not str or task_id not in _TASKS:
        raise ValueError("unknown pilot task")
    return _TASKS[task_id]


def validate(task_id: str, case: dict) -> None:
    """Raise ValueError for an unknown task or a nonconforming JSON input."""
    check = getattr(domain, _task(task_id))
    check(case)


def oracle(task_id: str, case: dict) -> list | dict:
    """Validate a JSON input and evaluate it without calling participant code."""
    validate(task_id, case)
    solve = getattr(oracles, _task(task_id))
    return solve(case)


def cases(task_id: str, seed: int, count: int) -> list[dict]:
    """Return eight hand-worked cases followed by count seeded draws."""
    from . import examples, generate  # Never load the case bank for a public check.

    task = _task(task_id)
    if type(seed) is not int or type(count) is not int or count < 0:
        raise ValueError("expected integer seed and nonnegative integer count")
    curated = getattr(examples, task)
    draw = getattr(generate, task)
    # Random treats opposite integer seeds identically. Keep their streams separate.
    rng = Random(seed if seed >= 0 else hex(seed))
    result = [case for case, _ in curated()]
    result.extend(draw(rng) for _ in range(count))
    for case in result:
        validate(task_id, case)
    return result
