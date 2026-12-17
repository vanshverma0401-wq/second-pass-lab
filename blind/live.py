"""One supervised review. No response scoring during collection."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

from blind import fixtures, review
from hard.live import snapshot as hard_snapshot
from hard.verify import _monitor, _time
from pilot.packages import sha
from pilot_live import BINARIES, check_budget, fingerprint, load_records, stamp
import pilot_provider as provider
import pilot_wasi
from run_store import Job, Result, canonical, open_run, read_private

NAME = "run-v07-live"
LIMITS = dict(seconds=provider.TIME_LIMIT, maximum_extra_usd=0, minimum_remaining=45)


def snapshot():
    config = hard_snapshot()
    plan = fixtures.agenda()
    report = json.loads(fixtures.ADMISSION.read_bytes())
    if (plan != json.loads((fixtures.ROOT/"schedule.json").read_bytes()) or len(plan["jobs"]) != 128
            or len(report["probes"]) != 13 or not all(report["probes"].values())
            or report["guest"] != pilot_wasi.WASM_SHA
            or report["runner_sha256"] != sha(Path(fixtures.__file__).read_bytes())
            or report["execution_sha256"] != sha(Path("pilot_wasi.py").read_bytes())):
        raise ValueError("admission mismatch")
    pool = fixtures.programs()
    for digest, row in pool.items():
        task = row["task"]
        entry = report["tasks"][task]
        record = entry["programs"][digest]
        if (entry["source_sha256"] != sha(Path("blind", task+".py").read_bytes())
                or record["mismatches"]["visible"] != 0
                or bool(sum(record["mismatches"].values())) != (row["label"] == "fault")
                or bool(record["witness"]) != (row["label"] == "fault")):
            raise ValueError("program qualification changed")
    paths = list(Path("blind").glob("*.py")) + [Path("hard/stress.py")]
    paths += [fixtures.ROOT/p for p in ("protocol.md", "schedule.json", "admission.json", "independent.md")]
    config["sources"].update({str(p):sha(p.read_bytes()) for p in paths})
    config.update(plan=plan, protocol="0.4", qualification=sha(fixtures.ADMISSION.read_bytes()))
    return config


def make_request(job, row, message):
    inputs = dict(program=job["sha256"], prompt=sha(message.encode()), system=sha(review.SYSTEM.encode()))
    return Job(job["job_id"], row["task"], "review", inputs, LIMITS)


def step(store, job, pos, gate, claude_bin):
    stop = store.root / "STOP"
    stack = job["stack"]
    check_budget(gate)
    exe = claude_bin if stack == "claude" else Path(shutil.which("codex"))
    with exe.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != BINARIES[stack]:
            raise ValueError("changed executable")
    row = fixtures.programs()[job["sha256"]]
    message = review.prompt(row["task"], row["program"])
    request = make_request(job, row, message)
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
    result = provider.run_provider(stack, message, review.SYSTEM, folder, claude_bin, stop)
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
    evidence = (fixtures.ROOT/"v07-wave1.json").read_bytes()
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
