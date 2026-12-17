"""One supervised position of the original seed-17 plan. No retry or batch command."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

import analyze
from pilot import qualify
from pilot.checks import oracle
from pilot.packages import encode, sha, public_bundle
import pilot_io
import pilot_provider
from pilot_scoring import score, REPORT, REPORT_SHA256
import pilot_wasi
from run_store import Job, Result, canonical, open_run, read_private, freeze
from schedule import build_schedule

NAME = "run-v05-live"
BINARIES = {
    "claude": "5dc9dac5dede526b8c9fc7b8cceebc3c8b731f0bf705ba59b569897412894e57",
    "codex": "f991064ea7a2557d663c68eacc5767a18cf5022217b7e2e0f3d30babcef99b9a",
}


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def fingerprint(value):
    return sha(canonical(value))


def snapshot():
    plan = json.loads(Path("docs/pilot-plan.json").read_bytes())
    if plan != build_schedule() or sha(REPORT.read_bytes()) != REPORT_SHA256:
        raise ValueError("unexpected plan or qualification")
    if qualify.manifest() != json.loads(REPORT.read_bytes())["sources"]:
        raise ValueError("changed task packages")
    admission = json.loads(Path("docs/evidence/v05-admission.json").read_bytes())
    if (admission["code_sha256"] != sha(Path(pilot_wasi.__file__).read_bytes())
            or len(admission["probes"]) != 13 or not all(admission["probes"].values())
            or set(admission["tasks"]) != set(plan["task_order"])
            or sum(r["inputs"] for r in admission["tasks"].values()) != 48171
            or any(r["reference_differences"] or not all(r["curated_differences"].values())
                   for r in admission["tasks"].values())):
        raise ValueError("guest qualification failed")
    paths = ["pilot_live.py", "pilot_io.py", "pilot_provider.py", "pilot_scoring.py",
             "pilot_wasi.py", "pilot_admission.py", "demo.py", "run_store.py", "analyze.py",
             "schedule.py", "docs/STUDY.md", "docs/review/independent.md",
             "docs/review/predictions.md", "docs/evidence/v05-admission.json", "docs/pilot-plan.json"]
    return dict(plan=plan, sources={p: sha(Path(p).read_bytes()) for p in paths},
                qualification=REPORT_SHA256, cli_sha256=BINARIES, python=sys.version,
                models=pilot_provider.MODELS, versions=pilot_provider.VERSIONS, effort="low",
                extra_usd_cap=0, reserve_pct=45, human_review="pending", protocol="0.2")


def check_budget(gate):
    used = gate.get("used")
    if (gate.get("permitted") is not True or gate.get("creditsUnchanged") is not True
            or type(used) not in (int, float) or not 0 <= used < 55
            or gate["remaining"] != 100 - used or not -3 <= time.time()-gate["utcSeconds"] <= 30):
        raise ValueError("stale or failed subscription check")


def filter_claims(task, draft, review):
    kept, decisions = [], []
    for item in review:
        expected = encode(oracle(task, item["args"][0]))
        if encode(item["expected"]) != expected:
            decisions.append("unsupported")
            continue
        try:
            first, second = [encode(pilot_wasi.evaluate(task, draft, item["args"])[0]) for _ in range(2)]
        except pilot_wasi.CandidateTimeout:
            decisions.append("timeout")
            continue
        except pilot_wasi.CandidateFailure:
            decisions.append("candidate_error")
            continue
        if first != second:
            decisions.append("unstable")
        elif first == expected:
            decisions.append("passing")
        else:
            decisions.append("reproduced")
            kept.append(item)
    return kept, decisions


def compose(job, records):
    inputs = [records[key] for key in job["depends_on"]]
    if any(item["state"] != "done" for item in inputs):
        return None, None, None
    draft = inputs[0]["value"] if inputs else None
    feedback = None
    if job["kind"] == "revision":
        feedback = []
        if len(inputs) == 2:
            filtered = job["inputs"]["feedback"]["view"] == "filtered"
            feedback = inputs[1]["filtered" if filtered else "value"]
    return pilot_io.prompt(job["task_id"], job["kind"], draft, feedback), draft, feedback


def load_records(store, history):
    records = {}
    for key, (state, request, result) in history.items():
        if state == "pending":
            break
        if state == "running":
            raise RuntimeError("unresolved attempt, never redispatch " + key)
        area = "scores" if key.endswith("/score") else "artifacts"
        receipt = json.loads(result)
        record = json.loads(store.read(area, receipt["artifact_digest"]))
        if record["state"] != state or record["job_id"] != key or record["request"] != json.loads(request):
            raise ValueError("inconsistent receipt")
        if record.get("prompt_sha256"):
            store.read("inputs", record["prompt_sha256"])
        for filename, expected in record.get("raw", {}).items():
            if sha(read_private(store.root / record["folder"] / filename)) != expected:
                raise ValueError("modified provider output")
        records[key] = record
    return records


def paired_digest(record):
    if record["state"] != "done":
        return fingerprint(record)
    return record["reply_sha256"] if record["kind"] == "review" else record["candidate_sha256"]


def score_task(task, records):
    details, cache = {}, {}
    rows = analyze.blank({"task_order": [task]})
    for row in rows:
        prefix = task + "/" + row["writer"] + "/"
        arm = row["arm"]
        record = records[prefix + arm]
        row["draft_sha256"] = paired_digest(records[prefix + "D"])
        if arm[0] in "SX":
            row["review_sha256"] = paired_digest(records[prefix + "review-" + arm[0]])
        if record["state"] != "done":
            detail = dict(outcome=record["state"])
        else:
            key = record["candidate_sha256"]
            if fingerprint(record["value"]) != key:
                raise ValueError("candidate changed")
            if key not in cache:
                cache[key] = score(task, record["value"])
            detail = cache[key]
        details[prefix + arm] = detail
        row["outcome"] = detail["outcome"]
    analyze.validate({"task_order": [task]}, rows)
    return dict(rows=rows, details=details, distinct_patches=len(cache))


def dispatch(store, job, position, records, gate, claude_bin):
    role, task, key = job["kind"], job["task_id"], job["job_id"]
    stop = store.root / "STOP"
    inputs = {k: fingerprint(records[k]) for k in job["depends_on"]}
    inputs["public"] = fingerprint(public_bundle(task))
    limits = dict(seconds=job["seconds_cap"], maximum_extra_usd=0, minimum_remaining=45)
    record = dict(job_id=key, kind=role, stack=job["stack"], position=position, state="done",
                  reason="completed", started=stamp(), elapsed_ms=0, usage=None, billed_usd=None)
    if role != "score":
        prompt, draft, feedback = compose(job, records)
        if prompt is not None:
            check_budget(gate)
            exe = claude_bin if job["stack"] == "claude" else Path(shutil.which("codex"))
            with exe.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != BINARIES[job["stack"]]:
                    raise ValueError("CLI changed")
            check_budget(gate)
            if os.path.lexists(stop):
                raise ValueError("halted")
            record.update(gate=gate, folder=f"slot-{position:03d}")
            inputs["prompt"] = record["prompt_sha256"] = store.put("inputs", prompt.encode())
            inputs["system"] = sha(pilot_io.SYSTEM.encode())
            if feedback is not None:
                record["delivered_sha256"] = fingerprint(feedback)
                record["delivered_count"] = len(feedback)
        else:
            record.update(state="blocked", reason="upstream")
    else:
        inputs["qualification"] = REPORT_SHA256
    request = Job(key, task, role, inputs, limits)
    record["request"] = vars(request)
    store.claim(request, job["depends_on"])
    pause = False
    if role == "score":
        start, cpu = time.monotonic(), time.process_time()
        record["scoring"] = score_task(task, records)
        record["cpu_ms"] = round((time.process_time()-cpu)*1000)
        record["elapsed_ms"] = round((time.monotonic()-start)*1000)
    elif record["state"] != "blocked":
        folder = store.root / record["folder"]
        folder.mkdir(mode=0o700)
        (store.root / "supervisor.lease").touch(mode=0o600)
        record["command_start"] = stamp()
        result = pilot_provider.run_provider(job["stack"], prompt, pilot_io.SYSTEM, folder, claude_bin, stop)
        record["command_end"] = stamp()
        record["raw"] = {p.name: sha(read_private(p)) for p in folder.iterdir()}
        status, text = result.pop("status"), result.pop("text")
        record.update(result)
        if status != "done":
            record["state"] = "timeout" if status == "timeout" else "invalid"
            pause = True
        else:
            record["reply_sha256"] = sha(text.encode())
            try:
                value = pilot_io.parse(task, role, text, draft)
            except (ValueError, OverflowError, RecursionError):
                record.update(state="invalid", reason="schema")
            else:
                record["value"] = value
                if role == "review":
                    cpu = time.process_time()
                    subset, decisions = filter_claims(task, draft, value)
                    record.update(filtered=subset, decisions=decisions, filtered_sha256=fingerprint(subset),
                                  cpu_ms=round((time.process_time()-cpu)*1000))
                else:
                    record["candidate_sha256"] = fingerprint(value)
    record["finished"] = stamp()
    area = "scores" if role == "score" else "artifacts"
    digest = store.put(area, canonical(record))
    store.finish(request, Result(record["state"], digest, record["reason"], record["elapsed_ms"], record["usage"]))
    if pause:
        stop.touch(mode=0o600)
    return record


def main():
    os.umask(0o077)
    config = snapshot()
    init = sys.argv[1:] == ["init"]
    with open_run(NAME, config, not init) as (store, history):
        if init:
            print("frozen", fingerprint(config))
            return
        records = load_records(store, history)
        if sys.argv[1:] == ["status"]:
            print("terminal", len(records))
            return
        if len(sys.argv) != 5 or sys.argv[1] != "step" or int(sys.argv[2]) != len(records):
            raise ValueError("expected the next schedule position")
        pos = len(records)
        job = config["plan"]["jobs"][pos]
        if pos and (pos-1) % 17 != 16:
            last = records[config["plan"]["jobs"][pos-1]["job_id"]]
            samples = json.loads(read_private(store.root / f"usage-{pos-1:03d}.json"))
            if last.get("gate") and (len(samples)<2 or samples[0]!=last["gate"]
                                     or any(item.get("permitted") is not True for item in samples)):
                raise ValueError("prior monitoring incomplete")
        record = dispatch(store, job, pos, records, json.loads(sys.argv[3]), Path(sys.argv[4]))
        print(json.dumps({k: record[k] for k in ("job_id","state","reason","elapsed_ms")}))
        if os.path.lexists(store.root / "STOP"):
            sys.exit(2)


if __name__ == "__main__":
    main()
