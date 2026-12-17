"""Check submitted examples without consulting the private scoring bank."""
from copy import deepcopy

from .checks import validate
from .isolation import evaluate, WorkerTimeout
from .packages import encode, source, validate_patch


def validate_review(task, review):
    if type(review) is not list or len(review) > 3 or len(encode(review)) > 16 * 1024:
        raise ValueError("expected at most three claims in 16 KiB")
    seen = set()
    for item in review:
        if type(item) is not dict or item.keys() != {"claim", "args", "expected"}:
            raise ValueError("unexpected review fields")
        text = item["claim"]
        if (type(text) is not str or not text.strip() or len(text) > 500
                or len(text.splitlines()) != 1 or text.strip() in seen):
            raise ValueError("invalid or duplicate claim")
        seen.add(text.strip())
        args = item["args"]
        if type(args) is not list or len(args) != 1:
            raise ValueError("expected a single task input")
        validate(task, args[0])
        expected = item["expected"]
        container = list if task in {"pilot-001", "pilot-004"} else dict
        if type(expected) is not container:
            raise ValueError("wrong expected answer type")


def check_review(task, draft, review):
    """Return the exact forwarded subset and a separate private decision log."""
    draft = validate_patch(task, draft)
    validate_review(task, review)
    if not review:
        return [], []
    reference = source(task, reference=True)
    keep, decisions = [], []
    for item in review:
        inputs = item["args"]
        expected = evaluate(task, reference, inputs)[0]
        if encode(expected) != encode(item["expected"]):
            decisions.append("unsupported")
            continue
        try:
            first = evaluate(task, draft, inputs)[0]
            second = evaluate(task, draft, inputs)[0]
        except WorkerTimeout:
            decisions.append("timeout")
            continue
        if encode(first) != encode(second):
            decisions.append("unstable")
        elif encode(first) == encode(expected):
            decisions.append("passing")
        else:
            decisions.append("reproduced")
            keep.append(deepcopy(item))
    return keep, decisions
