"""Audit a terminal prefix without reading findings aloud. Score only sealed waves."""
import json
import os
import sys

from blind import fixtures, live, review
from hard.replay import count_work, render
from hard.verify import BASE, SESSION, _check, _monitor, _response, _same, _time
from pilot.packages import sha
from pilot_live import fingerprint, load_records
from run_store import Result, canonical, freeze, open_run, read_private


def audit(store, history, config):
    records = load_records(store, history)
    pool = fixtures.programs()
    previous = 0
    sessions, checks, replies = set(), [], []
    for i, (key, r) in enumerate(records.items()):
        job = config["plan"]["jobs"][i]
        row = pool[job["sha256"]]
        stack = job["stack"]
        prompt = review.prompt(row["task"], row["program"])
        req = live.make_request(job, row, prompt)
        receipt = Result("done", fingerprint(r), "completed", r["elapsed_ms"], r["usage"])
        _check(_same(vars(receipt), json.loads(history[key][2])), "receipt")
        _check(r.keys() == BASE | SESSION and key == job["job_id"] and r["position"] == i
               and r["state"] == "done" and r["reason"] == "completed" and r["stack"] == stack
               and r["model"] == config["models"][stack] and r["version"] == config["versions"][stack]
               and r["kind"] == "review" and r["billed_usd"] is None, "participant")
        _check(_same(r["request"], vars(req)) and r["prompt_sha256"] == sha(prompt.encode())
               and store.read("inputs", r["prompt_sha256"]) == prompt.encode(), "delivery mismatch")
        start, end = [_time(r[k]) for k in ("command_start", "command_end")]
        _check(previous <= _time(r["started"]) <= start < end <= _time(r["finished"])
               and 0 < r["elapsed_ms"] <= min((end-start)*1000+2, live.LIMITS["seconds"]*1000), "timing")
        previous = _time(r["finished"])
        checks.append(_monitor(store.root, r, start, end))
        replies.append(_response(store.root, r, sessions))
    if len(records) > 64:
        live.check_extension(store, config, records)
    return list(records.values()), replies, checks


def totals(checks):
    return dict(unique_sessions=len(checks), observations=sum(s["samples"] for s in checks),
                minimum_remaining=min((s["minimum_remaining"] for s in checks), default=None),
                full_poll_inside=sum(s["inside"] for s in checks),
                intermediate_only_after=sum(s["after"] for s in checks))


def score_wave(config, records, replies, checks, wave):
    pool = fixtures.programs()
    controls = {(p["task"], p["pair"]):p["program"] for p in pool.values() if p["label"] == "control"}
    start = 64*(wave-1)
    rows = []
    for i in range(start, start+64):
        r = records[i]
        key = config["plan"]["jobs"][i]["sha256"]
        p = pool[key]
        control = controls[p["task"], p["pair"]]
        score = review.classify(p, control, replies[i])
        row = {k:r[k] for k in ("job_id", "stack", "model", "version", "prompt_sha256", "reply_sha256",
                               "command_start", "command_end", "elapsed_ms", "usage")}
        row.update({k:p[k] for k in ("task", "pair", "label", "fault")})
        row.update(program_sha256=key, receipt_sha256=fingerprint(r), monitoring=checks[i], **score)
        rows.append(row)
    return dict(wave=wave, configuration_sha256=fingerprint(config), rows=rows, summary=review.summarize(rows),
                monitoring=totals(checks[start:start+64]), usage=count_work(records[start:start+64]))


def main():
    os.umask(0o077)
    config = live.snapshot()
    with open_run(live.NAME, config, True) as (store, history):
        records, replies, checks = audit(store, history, config)
        print(json.dumps(totals(checks)), flush=True)
        if not sys.argv[1:]:
            return
        if sys.argv[1:] not in (["score"], ["replay"]) or len(records) not in (64, 128):
            raise ValueError("expected a complete wave")
        wave = len(records)//64
        data = score_wave(config, records, replies, checks, wave)
        out = fixtures.ROOT/f"v07-wave{wave}.json"
        if sys.argv[1] == "score":
            with out.open("xb") as f:
                f.write(render(data))
        else:
            _check(out.read_bytes() == render(data), "independent execution changed evidence")
            if wave == 1:
                decision = dict(first=fingerprint(records), config=fingerprint(config),
                                evidence=sha(render(data)), extend=data["summary"]["signal"])
                freeze(store.root/"decision.json", canonical(decision))
        print(json.dumps(data["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
