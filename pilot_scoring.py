"""Trusted-side pilot scoring. Only input cases cross into the candidate guest."""
from copy import deepcopy
from functools import cache
import json

from pilot import isolation, qualify
from pilot.checks import oracle
from pilot.packages import ROOT, encode, hashes, modules, public_bundle, sha, validate_patch

REPORT = ROOT.parent / "docs" / "evidence" / "v03-qualification.json"
REPORT_SHA256 = "e1fd6b8f9fcefa847f2b1a4613cae55684ab7962fcba5f25e5bb570f176d6792"
BATCH = 512
SUITES = ("visible", "regression", "private")


@cache
def _qualified(task):
    """Keep the verified cases and encoded answer keys inside the controller."""
    raw = REPORT.read_bytes()
    if sha(raw) != REPORT_SHA256:
        raise ValueError("qualification report changed")
    report = json.loads(raw)
    public = public_bundle(task)
    record = report["tasks"][task]
    if qualify.manifest() != report["sources"] or hashes(public) != record["public"]:
        raise ValueError("qualification sources changed")

    # The original trusted worker sees the pinned public program only.
    base = {name: public[name] for name in sorted(modules(task))}
    count, visible = isolation.evaluate(task, base, collect_visible=True)
    if count != record["visible"]["base"] or len(visible) != count:
        raise ValueError("visible checks changed")

    # Match qualify.check: deduplicate by canonical keys but preserve the
    # insertion order of each retained object on the wire.
    exposed = {encode(case) for case in visible}
    unique = {}
    overlap = duplicates = 0
    draws = qualify.inputs(task, report["seeds"], report["count_per_seed"])
    for case in draws:
        key = encode(case)
        if key in exposed:
            overlap += 1
        elif key in unique:
            duplicates += 1
        else:
            unique[key] = case
    sample = list(unique.values())
    wire = json.dumps(sample, ensure_ascii=True, separators=(",", ":")).encode()
    answers = [encode(oracle(task, case)) for case in sample]
    if (len(sample) != record["inputs"] or overlap != record["public_overlap"]
            or duplicates != record["duplicates"] or sample[:8] != draws[:8]
            or sha(wire) != record["inputs_sha256"]
            or sha(b"\n".join(answers)) != record["expected_sha256"]):
        raise ValueError("case bank differs from qualification")
    return ((visible, [encode(oracle(task, case)) for case in visible]),
            (sample[:8], answers[:8]), (sample[8:], answers[8:]))


def bank(task):
    """Return isolated copies of visible, regression and private inputs in order."""
    return tuple(deepcopy(cases) for cases, _ in _qualified(task))


def _matches(actual, answer):
    try:
        return type(actual) in (dict, list) and encode(actual) == answer
    except (ValueError, TypeError, RecursionError):
        return False


def score(task, patch):
    """Count comparisons, including reverse passes, without disclosing cases."""
    from pilot_wasi import evaluate, CandidateFailure, CandidateTimeout

    patch = validate_patch(task, patch)
    suites = dict(zip(SUITES, _qualified(task), strict=True))
    totals = {name: len(cases) * (1 if name == "private" else 2)
              for name, (cases, _) in suites.items()}
    checked = dict.fromkeys(SUITES, 0)
    mismatches = dict.fromkeys(SUITES, 0)
    result = dict(outcome="fail", totals=totals, checked=checked, mismatches=mismatches,
                  **dict.fromkeys(SUITES, False))
    for name, (cases, expected) in suites.items():
        # Run both orders in one guest to catch reliance on prior invocations.
        if name != "private":
            cases = cases + cases[::-1]
            expected = expected + expected[::-1]
        for start in range(0, len(cases), BATCH):
            batch = cases[start:start+BATCH]
            try:
                outputs = evaluate(task, patch, batch)
                if type(outputs) is not list or len(outputs) != len(batch):
                    raise CandidateFailure("invalid batch response")
            except (CandidateTimeout, CandidateFailure) as error:
                # Unreturned answers are unobserved, never assumed mismatches.
                result["failed_suite"] = name
                if isinstance(error, CandidateTimeout):
                    result["outcome"] = "timeout"
                return result
            correct = expected[start:start+BATCH]
            mismatches[name] += sum(not _matches(actual, answer)
                                    for actual, answer in zip(outputs, correct, strict=True))
            checked[name] += len(batch)
        result[name] = mismatches[name] == 0
    result["outcome"] = "pass" if all(result[name] for name in SUITES) else "fail"
    return result
