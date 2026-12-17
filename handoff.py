"""Stage four offline development prompts and validate two scripted JSON replies."""
import argparse
import json
from pathlib import Path
import re

from run_store import canonical, digest, freeze

CAP_MS = 60_000
EXTRA_CENTS = 0
BRIEF = ("Group sizes are integers from 1 to 10. Sizes 1 through 5 are small and "
         "the rest are large. The sizes.json field small_through is an inclusive "
         "threshold. Use only the text here. Return a JSON object within 512 bytes.")
WRITE = (BRIEF + '\nCurrent sizes.json: {"small_through":4}\n'
         'Propose one edit with exactly "path" equal to "sizes.json" and '
         '"small_through" equal to an integer from 1 to 10.')
CHECK = (BRIEF + '\nDraft sizes.json: %s\n'
         'Review without editing. Return only "counterexample", either null if '
         'correct or an object with exactly "size" (integer), "expected" and '
         '"actual" (each "small" or "large").')

# Deliberately overshoot the boundary in both directions to exercise review.
EDIT = '{"path":"sizes.json","small_through":6}'
REVIEW = '{"counterexample":{"size":6,"expected":"large","actual":"small"}}'


def budget_blocker(limit_cents, upper_bound_cents):
    """Check the entire planned cost. This diagnostic never authorizes a call."""
    if any(type(v) is not int or v < 0 for v in (limit_cents, upper_bound_cents)):
        return "unverified"
    return "over budget" if upper_bound_cents > limit_cents else None


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def _reject_constant(value):
    raise ValueError("non-finite number")


def _parse(raw, elapsed_ms, fields):
    if type(elapsed_ms) is not int or not 0 <= elapsed_ms <= CAP_MS:
        raise TimeoutError("invalid or expired response time")
    if type(raw) is not str or len(raw.encode("utf-8")) > 512:
        raise ValueError("invalid response size")
    obj = json.loads(raw, object_pairs_hook=_unique, parse_constant=_reject_constant)
    if type(obj) is not dict or obj.keys() != fields:
        raise ValueError("unexpected response fields")
    return obj


def _size(value):
    return type(value) is int and 1 <= value <= 10


def edit(raw, elapsed_ms):
    obj = _parse(raw, elapsed_ms, {"path", "small_through"})
    if obj["path"] != "sizes.json" or not _size(obj["small_through"]):
        raise ValueError("disallowed edit")
    return obj["small_through"]


def review(threshold, raw, elapsed_ms):
    finding = _parse(raw, elapsed_ms, {"counterexample"})["counterexample"]
    if not _size(threshold):
        raise ValueError("invalid draft")
    if finding is None and threshold == 5:
        return None
    if type(finding) is not dict or not _size(finding.get("size")):
        raise ValueError("missing counterexample")
    size = finding["size"]
    expected = "small" if size <= 5 else "large"
    actual = "small" if size <= threshold else "large"
    if actual == expected or finding != dict(size=size, expected=expected, actual=actual):
        raise ValueError("counterexample did not reproduce")
    return finding


def review_prompt(threshold):
    """Render a review of exactly the validated proposal, without writer metadata."""
    if not _size(threshold):
        raise ValueError("invalid draft")
    return CHECK % canonical({"small_through": threshold}).decode()


def prepare(name):
    if not re.fullmatch(r"run-[a-zA-Z0-9_-]+", name):
        raise ValueError("choose a fresh local run-* directory")
    root = Path(name)
    root.mkdir(mode=0o700)
    threshold = edit(EDIT, 0)
    sessions = []
    for writer, reviewer in (("codex", "claude"), ("claude", "codex")):
        for role, tool, prompt in (("draft", writer, WRITE), ("review", reviewer, review_prompt(threshold))):
            data = prompt.encode("utf-8")
            file = f"{len(sessions)+1:02d}-{role}.txt"
            freeze(root / file, data)
            sessions.append(dict(file=file, role=role, tool=tool, usage=None, sha256=digest(data)))
    receipt = dict(mode="offline", live_sessions=0, extra_limit_cents=EXTRA_CENTS,
                   budget_blocker=budget_blocker(EXTRA_CENTS, None),
                   planned_cap_ms=CAP_MS, sessions=sessions, scripted_edit=json.loads(EDIT),
                   scripted_counterexample=review(threshold, REVIEW, 0))
    freeze(root / "receipt.json", canonical(receipt))
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.name), indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))
