"""Dispatch exactly one position in the hard development cohort."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

import analyze
import pilot_provider
import pilot_wasi
from pilot.packages import encode,sha
from pilot_live import BINARIES, stamp, fingerprint, check_budget, load_records, paired_digest
from run_store import Job, Result, canonical, open_run, read_private
from hard import io as pilot_io
from hard.plan import schedule
from hard.suites import (TASKS, REPORT, evaluate, oracle, public_bundle, score, spec)

NAME="run-v06-live"
REPORT_SHA256=sha(REPORT.read_bytes())


def snapshot():
    plan=schedule()
    if plan!=json.loads(Path("docs/hard/plan.json").read_bytes()) or len(plan["jobs"])!=68:
        raise ValueError("schedule")
    report=json.loads(REPORT.read_bytes())
    if (len(report["probes"])!=13 or not all(report["probes"].values()) or
            report["guest_code_sha256"]!=sha(Path("pilot_wasi.py").read_bytes()) or
            report["suites_sha256"]!=sha(Path("hard/suites.py").read_bytes())):
        raise ValueError("admission mismatch")
    for task in TASKS:
        t=report["tasks"][task]
        if (t["module_sha256"]!=sha(Path(spec(task).__file__).read_bytes())
                or t["public_sha256"]!=fingerprint(public_bundle(task)) or t["inputs"]!=2056
                or t["reference_mismatches"] or not all(t["curated_misses"].values())):
            raise ValueError("unqualified")
    paths=["hard/"+s+".py" for s in ["__init__","live","suites","io","plan","verify","replay",
                                        "tasks/__init__",*["tasks/"+t for t in TASKS]]]
    paths+=["docs/hard/"+s for s in ("plan.json","protocol.md","contracts.json","predictions.json",
                                     "independent.md","admission.json")]
    paths+=["demo.py","pilot_live.py","pilot_io.py","pilot_wasi.py","pilot_provider.py",
            "run_store.py","analyze.py","schedule.py","pilot/packages.py","verify_pilot.py"]
    return dict(plan=plan,sources={p:sha(Path(p).read_bytes()) for p in paths},
                qualification=REPORT_SHA256,cli_sha256=BINARIES,python=sys.version,
                models=pilot_provider.MODELS,versions=pilot_provider.VERSIONS,effort="low",
                extra_usd_cap=0,reserve_pct=45,human_review="pending",protocol="0.3")


def filter_claims(task, draft, review):
    kept, decisions = [], []
    for item in review:
        expected = encode(oracle(task, item["args"][0]))
        if encode(item["expected"]) != expected:
            decisions.append("unsupported")
            continue
        try:
            first, second = [encode(evaluate(task, draft, item["args"])[0]) for _ in range(2)]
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
            if not gate.get("baselineControls") or os.path.lexists(stop):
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
            if last.get("gate") and (len(samples)<3 or samples[0]!=last["gate"]
                                     or any(item.get("permitted") is not True for item in samples)):
                raise ValueError("prior monitoring incomplete")
        record = dispatch(store, job, pos, records, json.loads(sys.argv[3]), Path(sys.argv[4]))
        print(json.dumps({k: record[k] for k in ("job_id","state","reason","elapsed_ms")}))
        if os.path.lexists(store.root / "STOP"):
            sys.exit(2)


if __name__ == "__main__":
    main()
