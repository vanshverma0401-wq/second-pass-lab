"""Verify captured pilot evidence offline. Never dispatch or evaluate a submission."""
from collections import Counter
from datetime import datetime, timedelta
import json
import os

import analyze
import pilot_io
import pilot_live as live
import pilot_provider as provider
from pilot.packages import public_bundle, sha
from run_store import canonical, open_run, read_private

BASE = set("job_id kind stack position state reason started elapsed_ms usage billed_usd finished request".split())
SESSION = set("gate folder prompt_sha256 command_start command_end raw reply_sha256 model version api_equivalent_usd".split())
SUITES = ("visible", "regression", "private")


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _same(a, b):
    return canonical(a) == canonical(b)


def _time(stamp):
    when = datetime.fromisoformat(stamp)
    _check(when.utcoffset() == timedelta(0), "expected UTC timestamps")
    return when.timestamp()


def _monitor(root, record, start, end):
    samples = provider._json(read_private(root / f"usage-{record['position']:03d}.json"))
    _check(type(samples) is list and len(samples) >= 3 and _same(samples[0], record["gate"]),
           "missing gate or monitoring samples")
    times = []
    for sample in samples:
        used = sample["used"]
        stamp = sample["utcSeconds"]
        _check(type(stamp) is int and type(used) in (int, float) and 0 <= used < 55
               and sample["remaining"] == 100 - used and sample["permitted"] is True
               and sample["creditsUnchanged"] is True, "failed account check")
        if times:
            # The adapter halts when the supervision lease is over 25 seconds old.
            _check(0 <= stamp - times[-1] <= 26, "monitoring order or coverage")
        times.append(stamp)
    _check(0 <= start - times[0] <= 31 and times[-1] + 1 > end, "missing pre/post check")
    # Samples are whole seconds. A short command can finish while a poll is
    # in flight. Report the distinction instead of claiming exact poll timing.
    middle = times[1:-1]
    _check(any(t + 1 > start for t in middle), "no monitoring after start")
    return dict(samples=len(times), minimum_remaining=min(s["remaining"] for s in samples),
                inside=any(start <= t and t + 1 <= end for t in middle),
                after=all(t > end for t in middle))


def _response(root, record, sessions):
    folder = root / f"slot-{record['position']:03d}"
    files = {"response.json", "stderr.txt"}
    _check(record["folder"] == folder.name and not folder.is_symlink() and folder.is_dir()
           and not folder.stat().st_mode & 0o077 and {p.name for p in folder.iterdir()} == files,
           "unexpected capture folder")
    raw = {name: read_private(folder / name) for name in files}
    stdout = raw["response.json"]
    _check(len(stdout) <= provider.STDOUT_LIMIT and len(raw["stderr.txt"]) <= provider.STDERR_LIMIT
           and record["raw"] == {name: sha(data) for name, data in raw.items()}, "raw digest or size")
    stack = record["stack"]
    parsed = provider._parse(stack, stdout)
    if stack == "codex":
        first = provider._json(next(line for line in stdout.splitlines() if line.strip()))
        _check(first["type"] == "thread.started", "missing session start")
        identity = first["thread_id"]
    else:
        identity = provider._json(stdout)["session_id"]
    _check(type(identity) is str and identity.strip() and identity == identity.strip()
           and identity not in sessions, "missing or repeated session")
    sessions.add(identity)
    _check(_same(parsed["usage"], record["usage"])
           and _same(parsed["api_equivalent_usd"], record["api_equivalent_usd"])
           and record["reply_sha256"] == sha(parsed["text"].encode()), "reply or usage changed")
    return parsed["text"]


def _participant(store, job, record, parents, inputs, sessions):
    role, task, stack = job["kind"], job["task_id"], job["stack"]
    start, end = (_time(record[k]) for k in ("command_start", "command_end"))
    elapsed = record["elapsed_ms"]
    _check(_time(record["started"]) <= start < end <= _time(record["finished"])
           and 0 < elapsed <= job["seconds_cap"] * 1000 and elapsed <= (end - start)*1000 + 2,
           "invalid command interval or elapsed cap")
    _check(record["model"] == provider.MODELS[stack] and record["version"] == provider.VERSIONS[stack],
           "unexpected provider configuration")
    monitoring = _monitor(store.root, record, start, end)
    draft = parents[0]["value"] if parents else None
    feedback = None
    fields = BASE | SESSION
    if role == "revision":
        feedback = [] if len(parents) == 1 else parents[1][
            "filtered" if job["route"].endswith("F") else "value"]
        _check(record["delivered_sha256"] == live.fingerprint(feedback)
               and _same(record["delivered_count"], len(feedback)), "delivered feedback changed")
        fields |= {"delivered_count", "delivered_sha256"}
    prompt = pilot_io.prompt(task, role, draft, feedback).encode()
    inputs.update(prompt=sha(prompt), system=sha(pilot_io.SYSTEM.encode()))
    _check(record["prompt_sha256"] == inputs["prompt"]
           and store.read("inputs", inputs["prompt"]) == prompt, "prompt changed")
    text = _response(store.root, record, sessions)
    try:
        value = pilot_io.parse(task, role, text, draft)
    except (ValueError, OverflowError, RecursionError):
        _check((record["state"], record["reason"]) == ("invalid", "schema"), "invalid schema status")
    else:
        _check((record["state"], record["reason"]) == ("done", "completed")
               and _same(record["value"], value), "parsed result changed")
        fields.add("value")
        if role == "review":
            fields |= {"filtered", "decisions", "filtered_sha256", "cpu_ms"}
            decisions = record["decisions"]
            allowed = {"reproduced", "unsupported", "timeout", "candidate_error", "unstable", "passing"}
            _check(type(decisions) is list and len(decisions) == len(value)
                   and all(d in allowed for d in decisions), "invalid review decisions")
            subset = [item for item, decision in zip(value, decisions) if decision == "reproduced"]
            _check(_same(subset, record["filtered"]) and record["filtered_sha256"] == live.fingerprint(subset),
                   "filtered review changed")
        else:
            fields.add("candidate_sha256")
            _check(record["candidate_sha256"] == live.fingerprint(value), "candidate changed")
    _check(record.keys() == fields, "unexpected participant fields")
    return monitoring


def _detail(detail, totals):
    _check(_same(detail["totals"], totals)
           and detail["checked"].keys() == detail["mismatches"].keys() == totals.keys(),
           "suite totals changed")
    failed = detail.get("failed_suite")
    _check(failed is None or failed in SUITES, "unknown failed suite")
    halted = False
    for suite in SUITES:
        count, errors = detail["checked"][suite], detail["mismatches"][suite]
        _check(type(count) is type(errors) is int and 0 <= errors <= count <= totals[suite],
               "invalid suite counts")
        if suite == failed:
            _check(count < totals[suite] and count % 512 == 0, "invalid partial batch")
            halted = True
        else:
            _check(count == (0 if halted else totals[suite]), "incomplete suite")
        _check(detail[suite] is (not halted and errors == 0), "suite flag disagrees")
    outcome = detail["outcome"]
    if failed:
        _check(outcome in {"fail", "timeout"}, "invalid suite failure")
    else:
        _check(outcome == ("pass" if all(detail[k] for k in SUITES) else "fail"), "outcome disagrees")


def _link(record, field):
    return record[field] if record["state"] == "done" else live.fingerprint(record)


def _block(task, records, scoring, qualification):
    rows, details = scoring["rows"], scoring["details"]
    analyze.validate({"task_order": [task]}, rows)
    _check(len(details) == 12, "incomplete scoring details")
    totals = dict(visible=2 * qualification["visible"]["base"],
                  regression=16, private=qualification["inputs"] - 8)
    patches = {}
    for row in rows:
        prefix, arm = f"{task}/{row['writer']}/", row["arm"]
        key = prefix + arm
        draft = _link(records[prefix + "D"], "candidate_sha256")
        review = ("" if arm in {"D", "R"} else
                  _link(records[prefix + "review-" + arm[0]], "reply_sha256"))
        _check(row["draft_sha256"] == draft and row["review_sha256"] == review,
               "scorecard does not link to locked inputs")
        participant, detail = records[key], details[key]
        if participant["state"] == "done":
            _detail(detail, totals)
            prior = patches.setdefault(participant["candidate_sha256"], detail)
            _check(_same(detail, prior), "same patch scored inconsistently")
        else:
            _check(detail == {"outcome": participant["state"]}, "upstream outcome changed")
        _check(row["outcome"] == detail["outcome"], "scorecard outcome changed")
    _check(_same(scoring["distinct_patches"], len(patches)), "distinct patch count changed")
    return Counter(row["outcome"] for row in rows)


def verify(store, records, config):
    """Verify a terminal prefix. Only a fully checked schedule is marked complete."""
    _check(canonical(config) == read_private(store.root / "snapshot.json")
           and _same(config, live.snapshot()), "configuration or frozen sources changed")
    jobs = config["plan"]["jobs"]
    _check(list(records) == [j["job_id"] for j in jobs[:len(records)]], "not a terminal prefix")
    qualification = json.loads(live.REPORT.read_bytes())["tasks"]
    states, outcomes = Counter(), Counter()
    sessions, samples, locked = set(), [], {}
    previous_end, blocks, elapsed, unknown_usage = 0, 0, 0, 0
    for position, (job, record) in enumerate(zip(jobs, records.values())):
        key, task, role = job["job_id"], job["task_id"], job["kind"]
        start, finish = (_time(record[k]) for k in ("started", "finished"))
        _check(previous_end <= start <= finish, "overlapping or out-of-order jobs")
        previous_end = finish
        _check(record["job_id"] == key and record["kind"] == role and record["stack"] == job["stack"]
               and _same(record["position"], position) and record["billed_usd"] is None
               and type(record["elapsed_ms"]) is int and record["elapsed_ms"] >= 0,
               "session identity or accounting changed")
        if "cpu_ms" in record:
            _check(type(record["cpu_ms"]) is int and record["cpu_ms"] >= 0, "invalid CPU usage")
        dependencies = job["depends_on"]
        _check(all(dep in locked for dep in dependencies), "dependency not terminal")
        parents = [locked[dep] for dep in dependencies]
        inputs = {dep: live.fingerprint(locked[dep]) for dep in dependencies}
        inputs["public"] = live.fingerprint(public_bundle(task))
        folder = store.root / f"slot-{position:03d}"
        if role == "score":
            _check(len(parents) == 16 and record.keys() == BASE | {"cpu_ms", "scoring"}
                   and record["state"] == "done" and record["reason"] == "completed"
                   and record["usage"] is None and not os.path.lexists(folder), "invalid scoring barrier")
            inputs["qualification"] = config["qualification"]
            outcomes.update(_block(task, locked, record["scoring"], qualification[task]))
            blocks += 1
        elif any(r["state"] != "done" for r in parents):
            _check(record.keys() == BASE and record["state"] == "blocked" and record["reason"] == "upstream"
                   and record["elapsed_ms"] == 0 and record["usage"] is None
                   and not os.path.lexists(folder), "blocked slot has provider activity")
        else:
            samples.append(_participant(store, job, record, parents, inputs, sessions))
            elapsed += record["elapsed_ms"]
            unknown_usage += record["usage"] is None
        limits = dict(seconds=job["seconds_cap"], maximum_extra_usd=0, minimum_remaining=45)
        _check(_same(record["request"], dict(id=key, task=task, role=role,
                                             input_digests=inputs, limits=limits)), "request mismatch")
        if role != "score":
            states[record["state"]] += 1
        locked[key] = record
    return dict(complete=len(records) == len(jobs), terminal_positions=len(records),
                frozen_sources=len(config["sources"]), scored_blocks=blocks,
                candidate_records=sum(outcomes.values()), outcomes=dict(outcomes),
                participant_states=dict(states), unique_sessions=len(sessions),
                sessions_missing_token_usage=unknown_usage, provider_elapsed_ms=elapsed,
                monitoring_samples=sum(s["samples"] for s in samples),
                minimum_remaining_percent=min((s["minimum_remaining"] for s in samples), default=None),
                commands_with_full_sample_second_inside=sum(s["inside"] for s in samples),
                commands_with_intermediate_samples_only_after_end=sum(s["after"] for s in samples))


def main():
    """Run on the original host after the operator has stopped dispatching."""
    config = live.snapshot()
    with open_run(live.NAME, config, True) as (store, history):
        records = live.load_records(store, history)
        for key, record in records.items():
            receipt = json.loads(history[key][2])
            expected = dict(state=record["state"], artifact_digest=live.fingerprint(record),
                            exit_reason=record["reason"], elapsed_ms=record["elapsed_ms"],
                            usage=record["usage"])
            _check(_same(receipt, expected), "ledger receipt mismatch")
        print(json.dumps(verify(store, records, config), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
