"""Check supervised JSON handoffs locally, with no provider access or retries."""
import argparse
import json
from datetime import datetime
from pathlib import Path

from handoff import WRITE, edit, review, review_prompt
from run_store import digest

# IDs describe the two independent chains. They do not specify wall-clock order.
SLOTS = {
    "01-draft":  ("codex", None),
    "02-review": ("claude", "01-draft"),
    "03-draft":  ("claude", None),
    "04-review": ("codex", "03-draft"),
}


def verify(records):
    """Reconstruct each prompt and test each response without calling a model."""
    if type(records) is not list or len(records) > len(SLOTS):
        raise ValueError("expected up to four supervised sessions")
    seen, results = {}, {}
    for item in records:
        if type(item) is not dict:
            raise ValueError("missing session record")
        job = item.get("job")
        if type(job) is not str or job not in SLOTS or job in seen:
            raise ValueError("unknown or repeated session")
        tool, parent = SLOTS[job]
        if item.get("tool") != tool or item.get("extra_limit_cents") != 0 or type(item["extra_limit_cents"]) is not int:
            raise ValueError("wrong provider or spending limit")
        if parent and parent not in seen:
            raise ValueError("review has no validated draft")
        expected_input = WRITE if not parent else review_prompt(results[parent]["small_through"])
        if item.get("input_sha256") != digest(expected_input.encode()):
            raise ValueError("input digest mismatch")
        if parent and item.get("draft_sha256") != seen[parent]["answer_sha256"]:
            raise ValueError("wrong draft for review")
        answer = item.get("answer")
        if type(answer) is not str or item.get("answer_sha256") != digest(answer.encode()):
            raise ValueError("answer digest mismatch")
        elapsed = item.get("elapsed_ms")
        if parent:
            example = review(results[parent]["small_through"], answer, elapsed)
            results[job] = {"draft": parent, "counterexample": example}
        else:
            cutoff = edit(answer, elapsed)
            expected = ("small",)*5 + ("large",)*5
            actual = ("small",)*cutoff + ("large",)*(10-cutoff)
            wrong = [i for i, pair in enumerate(zip(expected, actual, strict=True), start=1) if pair[0] != pair[1]]
            results[job] = {"small_through": cutoff, "correct": 10-len(wrong), "incorrect_sizes": wrong}
        seen[job] = item
    return {"checked": results, "completed": len(results),
            "remaining": [job for job in SLOTS if job not in seen],
            "paired_handoffs": sum(1 for job in results if SLOTS[job][1])}


def verify_campaign(ledger):
    """Check timing and observed account limits in the completed development run."""
    records = ledger["records"]
    result = verify(records)
    if ledger.get("mode") != "supervised_synthetic_development" or result["remaining"]:
        raise ValueError("expected the completed development handoff")
    previous_end = None
    observations = []
    for record in records:
        start = datetime.fromisoformat(record["started_utc"])
        end = datetime.fromisoformat(record["finished_utc"])
        if start.utcoffset() is None or end.utcoffset() is None or start >= end:
            raise ValueError("invalid session time")
        if previous_end is not None and start < previous_end:
            raise ValueError("overlapping sessions")
        if record["turns"] != 1 or (end-start).total_seconds() > 60:
            raise ValueError("session limit exceeded")
        previous_end = end
        # The account-monitoring instruction arrived after the first Claude draft.
        if record["job"] == "03-draft" and record is records[0]:
            continue
        samples = record.get("codex_account_checks", [])
        if len(samples) < 2 or samples[0]["utcSeconds"] > start.timestamp() or samples[-1]["utcSeconds"] + 1 <= end.timestamp():
            raise ValueError("missing account check before or after session")
        last = None
        for sample in samples:
            if "passed" in sample:
                # Public edition: the usage readings are withheld. Each sample records only when the
                # check ran and whether it met the stop rule, unchanged credits and permission.
                ok, used = sample["passed"] is True and set(sample) == {"passed", "utcSeconds"}, None
            else:
                used = sample["used"]
                ok = (type(used) in (int, float) and 0 <= used < 38 and sample["remaining"] == 100 - used
                      and sample["creditsUnchanged"] is True and sample["permitted"] is True)
            if not ok or (last is not None and sample["utcSeconds"] < last):
                raise ValueError("account check failed")
            last = sample["utcSeconds"]
            observations.append(used)
    readings = [used for used in observations if used is not None]
    return dict(result, monitored_samples=len(observations),
                peak_observed_used_percent=max(readings) if readings else None,
                total_elapsed_ms=sum(row["elapsed_ms"] for row in records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    args = parser.parse_args()
    ledger = json.loads(args.ledger.read_text(encoding="utf-8"))
    print(json.dumps(verify_campaign(ledger), indent=2))
