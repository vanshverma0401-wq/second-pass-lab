"""Deterministic, offline participants for the bundled calibration examples only."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

import demo


# Four phrasings distinguish review sources without identifying either tool.
_CLAIMS = {
    "seek": (
        "An exact seek into a burst returns the first matching frame instead of the last.",
        "The last frame at the requested timestamp is skipped when ticks repeat.",
        "An exact match on duplicate ticks should select the final matching index.",
        "Frame selection stops too early when several frames share the requested tick.",
    ),
    "inventory": (
        "The shipment should be approved because each order line fits individually.",
        "Checking each line against initial stock should allow this order.",
        "Repeated requests for the same item should each use the original balance.",
        "An order should succeed when no single line exceeds the opening balance.",
    ),
    "streak": (
        "A duplicate workout can break a longer streak.",
        "Multiple sessions on the same calendar date can reset the run.",
        "A second workout on a training day can shorten the reported streak.",
        "The streak can restart when two sessions share a local date.",
    ),
}


def _spec(fixture):
    if type(fixture) is not str or fixture not in _CLAIMS:
        raise ValueError("unknown calibration fixture")
    return demo.CASES[fixture]


def _source(fixture, name):
    return (demo.FIXTURES / fixture / name).read_bytes().decode("utf-8")


def public_inputs(fixture: str) -> dict[str, str]:
    _spec(fixture)
    return {name: _source(fixture, name) for name in demo.PUBLIC}


def trusted_patch(fixture: str, text: str) -> bool:
    """Accept only the exact contents of candidate files selected by the demo."""
    spec = _spec(fixture)
    return type(text) is str and any(text == _source(fixture, spec[key])
                                     for key in ("draft", "raw", "if_forward"))


def _valid_example(fixture, args, expected):
    if type(args) is not list or len(args) != 2:
        return False
    first, second = args
    if fixture == "seek":
        return (type(first) is list and all(type(t) is int and t >= 0 for t in first)
                and sorted(first) == first and type(second) is int
                and (expected is None or type(expected) is int))
    if fixture == "inventory":
        return (type(first) is dict and type(expected) is bool
                and all(type(k) is str and type(v) is int and v >= 0 for k, v in first.items())
                and type(second) is list
                and all(type(pair) is list and len(pair) == 2 and type(pair[0]) is str
                        and type(pair[1]) is int and pair[1] > 0 for pair in second))
    if not (type(first) is list and type(second) is int and -720 <= second <= 840
            and type(expected) is int and expected >= 0):
        return False
    shift = timedelta(minutes=second)
    for stamp in first:
        if type(stamp) is not str:
            return False
        session = datetime.fromisoformat(stamp)
        if session.tzinfo is None:
            return False
        # Both the reference conversion and the calibration draft must be representable.
        session.astimezone(timezone(shift))
        _ = session + shift
    return True


def _validate(fixture, review):
    if type(review) is not list or len(review) > 3:
        raise ValueError("expected an array of zero to three findings")
    seen = set()
    for item in review:
        if type(item) is not dict or item.keys() != {"claim", "args", "expected"}:
            raise ValueError("invalid finding fields")
        claim = item["claim"]
        if (type(claim) is not str or not claim.strip() or len(claim) > 500
                or claim.strip() in seen or len(claim.splitlines()) != 1):
            raise ValueError("invalid or duplicate claim")
        seen.add(claim.strip())
        try:
            valid = _valid_example(fixture, item["args"], item["expected"])
        except (ValueError, OverflowError) as exc:
            raise ValueError("invalid timestamp") from exc
        if not valid:
            raise ValueError("example outside the task domain")
    if len(demo.encode(review).encode("utf-8")) > 16 * 1024:
        raise ValueError("review exceeds 16 KiB")


def check_review(fixture: str, draft: str, review: list) -> list:
    """Validate the whole batch before replay. No supplied source is executed."""
    if draft != _source(fixture, _spec(fixture)["draft"]):
        raise ValueError("unexpected calibration draft")
    _validate(fixture, review)
    return [deepcopy(item) for item in review if demo.route(fixture, item)["decision"] == "forward"]


class ScriptedAdapter:
    def __init__(self, fixture: str, variant: int):
        self.spec = _spec(fixture)
        if type(variant) is not int or variant not in range(4):
            raise ValueError("unknown review variant")
        self.fixture = fixture
        self.variant = variant

    def perform(self, role: str, inputs: dict, seconds: int):
        if type(seconds) is not int or seconds <= 0:
            raise TimeoutError("no session time available")
        fields = {"draft": set(), "review": {"draft"}, "revision": {"draft", "feedback"}}
        if (role not in fields or type(inputs) is not dict
                or inputs.keys() != {"public", "prompt"} | fields[role]
                or inputs["public"] != public_inputs(self.fixture) or type(inputs["prompt"]) is not str):
            raise ValueError("unexpected participant inputs")
        original = _source(self.fixture, self.spec["draft"])
        if role != "draft" and inputs["draft"] != original:
            raise ValueError("unexpected calibration draft")
        payload = original
        if role == "review":
            payload = deepcopy(self.spec["findings"])
            payload[0]["claim"] = _CLAIMS[self.fixture][self.variant]
        elif role == "revision":
            _validate(self.fixture, inputs["feedback"])
            # The scripted writer acts on any nonempty list, regardless of the source.
            if inputs["feedback"]:
                payload = _source(self.fixture, self.spec["if_forward"])
        return payload, dict(requests=0, input_tokens=0, output_tokens=0, cost_usd=0)
