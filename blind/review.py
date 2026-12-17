"""One text-only review and its separately executed diagnostic."""
from collections import Counter, defaultdict

from hard.io import SYSTEM, payload, validate_review
from hard.suites import evaluate, oracle, public_bundle, validate_patch
from pilot.packages import encode
from pilot_io import _INSTRUCTIONS
from pilot_live import fingerprint


def prompt(task, program):
    public = public_bundle(task)
    data = dict(brief=public["brief.md"].replace("Repair ", "Review ", 1),
                visible_input_output_pairs=public["examples"],
                draft=validate_patch(task, program))
    return (_INSTRUCTIONS["review"] +
            " Inspect interacting edge cases, including the strongest plausible failure that "
            "a visible example would miss. Calculate each full expected answer from the contract. "
            "Submit only defensible findings. Do not invent a bug to fill the list. "
            "Do not use tools. Task data follows.\n" + encode(data).decode() +
            "\nOutput a JSON array only. Start with [ and end with ]. No prose, markdown or explanation.")


def classify(row, control, text):
    task = row["task"]
    try:
        reports, wrapped = payload(text, "review")
        validate_review(task, reports)
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return dict(status="invalid", findings=[], normalized=None)
    results = []
    for report in reports:
        case = report["args"][0]
        expected = oracle(task, case)
        actual, again = [evaluate(task, row["program"], [case])[0] for _ in range(2)]
        check = evaluate(task, control, [case])[0]
        if encode(actual) != encode(again) or encode(check) != encode(expected):
            raise ValueError("unstable program or incorrect control, investigate before proceeding")
        witness = encode(actual) != encode(expected)
        supported = encode(report["expected"]) == encode(expected)
        verdict = "unsupported" if not supported else ("reproduced" if witness else "passing")
        results.append(dict(verdict=verdict, exposes_fault=witness, case_sha256=fingerprint(case),
                            oracle_sha256=fingerprint(expected), actual_sha256=fingerprint(actual),
                            proposed_sha256=fingerprint(report["expected"])))
    return dict(status="flag" if results else "empty", findings=results, normalized=wrapped)


def detected(r):
    return any(item["verdict"] == "reproduced" for item in r["findings"])


def summarize(rows):
    groups = defaultdict(list)
    by_tool = {}
    for tool in ("claude", "codex"):
        sample = [r for r in rows if r["stack"] == tool]
        for r in sample:
            groups[(r["task"], r["pair"], r["label"])].append(r)
        faults = [r for r in sample if r["label"] == "fault"]
        controls = [r for r in sample if r["label"] == "control"]
        findings = [item for r in sample for item in r["findings"]]
        by_tool[tool] = dict(faults=len(faults), controls=len(controls),
            faults_flagged=sum(r["status"] == "flag" for r in faults),
            faults_verified=sum(map(detected, faults)),
            faults_empty=sum(r["status"] == "empty" for r in faults),
            control_flags=sum(r["status"] == "flag" for r in controls),
            control_verified=sum(map(detected, controls)),
            invalid_faults=sum(r["status"] == "invalid" for r in faults),
            invalid_controls=sum(r["status"] == "invalid" for r in controls),
            wrong_expectation_on_witness=sum(f["exposes_fault"] and f["verdict"] == "unsupported"
                                               for f in findings),
            claims=dict(Counter(f["verdict"] for f in findings)))
    disagreement = set()
    for (task, pair, label), group in groups.items():
        if len(group) != 2 or {r["stack"] for r in group} != {"claude", "codex"}:
            raise ValueError("incomplete comparison")
        if any(r["status"] == "invalid" for r in group):
            continue
        outcomes = {detected(r) if label == "fault" else r["status"] == "flag" for r in group}
        if len(outcomes) == 2:
            disagreement.add((task, pair))
    removed = sum(f["verdict"] in ("passing", "unsupported") for r in rows for f in r["findings"])
    return dict(by_tool=by_tool, removed_claims=removed,
                discordant_pairs=len(disagreement), signal=removed > 0 or len(disagreement) >= 2)
