"""One isolated supervised review per position. Use only verified public excerpts."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

from natural import bank, plan
from hard.verify import _monitor, _time
from pilot.packages import sha
from pilot_live import BINARIES as OLD, check_budget, fingerprint, load_records, stamp
import pilot_provider as provider
from run_store import Job, Result, canonical, open_run, read_private, freeze

NAME = "run-v08-live"
LIMITS = dict(seconds=provider.TIME_LIMIT, maximum_extra_usd=0, minimum_remaining=45)
BINARIES = dict(OLD,codex='3b5d27fa797887349bf144e55dfcd1529edb0aee72f073d0f0ec1afacc7a8b56')
VERSIONS = dict(provider.VERSIONS,codex='0.178.0-alpha.5')


def snapshot():
    paths = list(Path("natural").glob("*.py"))
    paths += [bank.ROOT/p for p in ("admission.json","schedule.json","protocol.md")]
    paths += [Path(p) for p in ("pilot_provider.py","pilot_wasi.py","pilot_io.py","pilot_live.py",
             "hard/verify.py","run_store.py","demo.py","pilot/packages.py","hard/replay.py")]
    jobs = json.loads((bank.ROOT/"schedule.json").read_bytes())
    entries = json.loads((bank.ROOT/"admission.json").read_bytes())
    if len(jobs["jobs"])!=128 or len(entries["items"])!=32 or not all(entries['probes'].values()):
        raise ValueError("unqualified schedule")
    return dict(plan=jobs, sources={str(p):sha(p.read_bytes()) for p in paths}, versions=VERSIONS,
                models=provider.MODELS, limits=LIMITS, binaries=BINARIES, effort="low", human_review="pending",
                python=sys.version, protocol="0.5")


def provision(store,config):
    pool=bank.catalog()
    if plan.schedule(pool)!=config['plan']:
        raise ValueError('schedule mismatch')
    for key,d in pool.items():
        entry=admitted(key)
        if entry['definition']!=fingerprint(d):
            raise ValueError('definition drift')
        for label in plan.LABELS:
            src=bank.sources(d,label)
            meta=entry['versions'][label]
            msg=plan.prompt(d,src).encode()
            if fingerprint(src)!=meta['sources'] or store.put('inputs',msg)!=meta['prompt']:
                raise ValueError('changed source')


def admitted(key):
    return json.loads((bank.ROOT/'admission.json').read_bytes())['items'][key]


def make_request(job):
    meta=admitted(job['key'])['versions'][job['label']]
    inputs=dict(program=meta['sources'],prompt=meta['prompt'],system=sha(plan.SYSTEM.encode()))
    return Job(job['job_id'],job['key'],'review',inputs,LIMITS)


def step(store, job, pos, gate, claude_bin):
    stop = store.root / "STOP"
    stack = job["stack"]
    check_budget(gate)
    exe = claude_bin if stack == "claude" else Path(shutil.which("codex"))
    with exe.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != BINARIES[stack]:
            raise ValueError("changed executable")
    request = make_request(job)
    message = store.read("inputs",request.input_digests["prompt"]).decode()
    record = dict(job_id=job["job_id"], position=pos, stack=stack, kind="review",
                  gate=gate, request=vars(request), state="done", started=stamp(), billed_usd=None,
                  folder=f"slot-{pos:03d}", prompt_sha256=store.put("inputs", message.encode()))
    check_budget(gate)
    if gate.get("baselineControls") is not True or os.path.lexists(stop):
        raise ValueError("stop")
    store.claim(request, [])
    folder = store.root / record["folder"]
    folder.mkdir(mode=0o700)
    (store.root / "supervisor.lease").touch(mode=0o600)
    record["command_start"] = stamp()
    provider.VERSIONS = VERSIONS
    result = provider.run_provider(stack, message, plan.SYSTEM, folder, claude_bin, stop)
    record["command_end"] = stamp()
    record["raw"] = {p.name: sha(read_private(p)) for p in folder.iterdir()}
    status, text = result.pop("status"), result.pop("text")
    record.update(result)
    if status == "done":
        record["reply_sha256"] = sha(text.encode())
    else:
        record["state"] = "timeout" if status == "timeout" else "invalid"
        stop.touch(mode=0o600)
    record["finished"] = stamp()
    digest = store.put("artifacts", canonical(record))
    store.finish(request, Result(record["state"], digest, record["reason"], record["elapsed_ms"], record["usage"]))
    return record


def check_extension(store, config, records):
    decision = json.loads(read_private(store.root/"decision.json"))
    evidence = (bank.ROOT/"wave1.json").read_bytes()
    first = list(records.values())[:64]
    if (len(first) != 64 or decision.get("extend") is not True
            or decision["config"] != fingerprint(config) or decision["first"] != fingerprint(first)
            or decision["evidence"] != sha(evidence) or json.loads(evidence)["summary"]["signal"] is not True):
        raise ValueError("no verified extension")


def main():
    os.umask(0o077)
    config = snapshot()
    init = sys.argv[1:] == ["init"]
    with open_run(NAME, config, not init) as (store, history):
        if init:
            provision(store,config)
            print("frozen", fingerprint(config))
            return
        records = load_records(store, history)
        pos = len(records)
        if len(sys.argv) != 5 or sys.argv[1:3] != ["step", str(pos)] or pos >= 128:
            raise ValueError("expected next position")
        if pos:
            last = list(records.values())[-1]
            _monitor(store.root, last, _time(last["command_start"]), _time(last["command_end"]))
            if any(r["state"] != "done" for r in records.values()):
                raise ValueError("prior failure")
        if pos >= 64:
            check_extension(store, config, records)
        record = step(store, config["plan"]["jobs"][pos], pos, json.loads(sys.argv[3]), Path(sys.argv[4]))
        print(json.dumps({k:record[k] for k in ("job_id", "state", "reason", "elapsed_ms")}))
        if os.path.lexists(store.root/"STOP"):
            sys.exit(2)


if __name__ == "__main__":
    main()
