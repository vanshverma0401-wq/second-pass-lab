"""Recalculate the matched-pair table from the redacted, frozen review ledger."""
import csv
import io
import json
from pathlib import Path
import sys

from blind import fixtures, review
from hard.suites import bank
from hard.stress import cases
from pilot_live import fingerprint

ROOT = fixtures.ROOT


def check(ok):
    if not ok:
        raise ValueError("inconsistent blinded review evidence")


def calculate():
    ledger = json.loads((ROOT/"v07-wave1.json").read_bytes())
    rows = ledger["rows"]
    check(ledger["wave"] == 1 and len(rows) == 64)
    jobs = fixtures.agenda()["jobs"][:64]
    pool = fixtures.programs()
    admission = json.loads(fixtures.ADMISSION.read_bytes())["tasks"]
    known = {t:({fingerprint(c) for g in bank(t).values() for c,_ in g}
                | {fingerprint(c) for c in cases(t)}) for t in fixtures.TASKS}
    witnesses = set()
    outside = 0
    pairs = {}
    previous = ""
    for job, row in zip(jobs, rows, strict=True):
        p = pool[job["sha256"]]
        check(all(row[k] == p[k] for k in ("task", "fault", "pair", "label")))
        check(row["program_sha256"] == job["sha256"] and row["stack"] == job["stack"]
              and row["job_id"] == job["job_id"])
        check(previous <= row["command_start"] < row["command_end"])
        previous = row["command_end"]
        task = p["task"]
        prompt = review.prompt(task, p["program"])
        check(row["prompt_sha256"] == fixtures.sha(prompt.encode()))
        key = (task, p["pair"])
        item = pairs.setdefault(key, dict(task=task, pair=p["pair"], change=p["fault"]))
        if p["label"] == "fault":
            missed = admission[task]["programs"][job["sha256"]]["mismatches"]
            check(missed["visible"] == 0 and sum(missed.values()) > 0)
            item["failed_hidden_of_2184"] = sum(missed.values())
        check(row["status"] in ("empty", "invalid", "flag"))
        check(bool(row["findings"]) == (row["status"] == "flag"))
        for f in row["findings"]:
            supported = f["proposed_sha256"] == f["oracle_sha256"]
            exposed = f["actual_sha256"] != f["oracle_sha256"]
            verdict = "unsupported" if not supported else ("reproduced" if exposed else "passing")
            check(f["verdict"] == verdict and f["exposes_fault"] == exposed)
            if verdict == "reproduced":
                check(p["label"] == "fault")
                witnesses.add((task, f["case_sha256"]))
                outside += f["case_sha256"] not in known[task]
        item[row["stack"]+"_"+p["label"]] = "verified" if review.detected(row) else row["status"]
    summary = review.summarize(rows)
    check(summary == ledger["summary"] and len(pairs) == 16)
    fields = ["task", "pair", "change", "failed_hidden_of_2184", "claude_control",
              "codex_control", "claude_fault", "codex_fault"]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fields, lineterminator="\n", extrasaction="raise")
    writer.writeheader()
    for k in sorted(pairs):
        check(set(pairs[k]) == set(fields))
        writer.writerow(pairs[k])
    return buffer.getvalue(), dict(summary, distinct_witness_inputs=len(witnesses),
                                    reproduced_outside_bank=outside)


if __name__ == "__main__":
    table, results = calculate()
    if sys.argv[1:] == ["--csv"]:
        print(table, end="")
    elif not sys.argv[1:]:
        check(table.encode() == (ROOT/"v07-pairs.csv").read_bytes())
        print(json.dumps(results, indent=2, sort_keys=True))
    else:
        raise SystemExit("usage: analyze_blind.py [--csv]")
