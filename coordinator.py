"""Execute a schedule with scripted calibration participants only. No live adapters."""
import argparse
from collections import Counter
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import sqlite3
import sys
from time import monotonic_ns
from typing import Protocol

import analyze
import demo
import run_store
import schedule
import scripted
from run_store import Job, Result, canonical, freeze, open_run

FIXTURES = ("seek", "inventory", "streak")
PROMPTS = {"draft": "write.md", "review": "review.md", "revision": "revise.md"}
FAULTS = {"timeout", "unavailable", "invalid", "missing-usage"}


class Adapter(Protocol):
    def perform(self, role: str, inputs: dict, seconds: int) -> tuple[str | list, dict | None]: ...


@dataclass(frozen=True)
class Record:
    job: Job
    result: Result
    data: bytes


def calibration(task):
    return task.replace("pilot-", "calibration-", 1)


def fixture_for(task):
    return FIXTURES[(int(task.split("-")[1]) - 1) % len(FIXTURES)]


def snapshot(plan, faults):
    # Never interpret arbitrary paths, executables or dependency graphs from a plan.
    try:
        count = plan["summary"]["tasks"]
        seed = plan["seed"]
        cap = plan["summary"]["seconds_cap_per_session"]
        if any(type(n) is not int for n in (count, seed, cap)) or len(plan["jobs"]) != 17 * count:
            raise ValueError("invalid dimensions")
        expected = schedule.build_schedule(count, seed, cap)
        if canonical(expected) != canonical(plan):
            raise ValueError("altered schedule")
    except (TypeError, KeyError, ValueError) as exc:
        raise ValueError("expected an unmodified schedule.py plan") from exc
    session_ids = {j["job_id"] for j in expected["jobs"] if j["fresh_session"]}
    if set(faults) - session_ids or set(faults.values()) - FAULTS:
        raise ValueError("unknown fault or unscheduled session")
    sources = [Path(m.__file__).resolve() for m in (analyze, demo, schedule, run_store, scripted)]
    sources.append(Path(__file__).resolve())
    sources.extend(demo.ROOT / "prompts" / p for p in PROMPTS.values())
    cases = {t: fixture_for(t) for t in expected["task_order"]}
    for name in set(cases.values()):
        sources.extend(p for p in (demo.FIXTURES / name).iterdir() if p.suffix in (".md", ".py"))
    hashes = {str(p.relative_to(demo.ROOT)): demo.digest(p.read_bytes()) for p in sources}
    return dict(mode="scripted", version=2, plan=expected, fixtures=cases,
                python=sys.version, sources=hashes, faults=dict(faults))


def participant_inputs(item, fixture, done):
    """Build fresh, data-only inputs. IDs, scoring outputs and diagnostics stay here."""
    role = item["kind"]
    prompt = (demo.ROOT / "prompts" / PROMPTS[role]).read_text(encoding="utf-8")
    inputs = dict(prompt=prompt, public=scripted.public_inputs(fixture))
    if role != "draft":
        inputs["draft"] = done[item["depends_on"][0]].data.decode("utf-8")
    if role == "revision":
        inputs["feedback"] = []
        if item["review_id"]:
            raw = json.loads(done[item["review_id"]].data)
            if item["inputs"]["feedback"]["view"] == "filtered":
                inputs["feedback"] = scripted.check_review(fixture, inputs["draft"], raw)
            else:
                inputs["feedback"] = raw
    return inputs


def prepare(store, item, done, saved):
    deps = item["depends_on"]
    failed = [key for key in deps if done[key].result.state != "done"]
    task = item["task_id"]
    hashes = {key: done[key].result.artifact_digest for key in deps}
    request = None
    if item["kind"] != "score" and not failed:
        request = participant_inputs(item, fixture_for(task), done)
        payload = canonical(request)
        key = demo.digest(payload)
        if saved:
            store.read("inputs", key)
        else:
            store.put("inputs", payload)
        hashes["request"] = key
        if "feedback" in request:
            hashes["feedback"] = demo.digest(canonical(request["feedback"]))
    job = Job(item["job_id"], task, item["kind"], hashes, {"seconds": item["seconds_cap"]})
    return job, request, failed


def simulate(adapter: Adapter, job, request, fault):
    """Faults are deterministic, never real waits or provider launches."""
    if fault == "timeout":
        raise TimeoutError
    if fault == "unavailable":
        raise FileNotFoundError
    payload, usage = adapter.perform(job.role, request, job.limits["seconds"])
    if fault == "invalid":
        payload = [{"malformed": True}] if job.role == "review" else ""
    if fault == "missing-usage":
        usage = None
    return payload, usage


def failure(job, state, reason):
    receipt = canonical(dict(mode="scripted", job=job.id, state=state, reason=reason))
    return state, reason, receipt, None


def dispatch(job, item, request, fault):
    fixture = fixture_for(job.task)
    variant = 2 * schedule.STACKS.index(item["writer"]) + schedule.STACKS.index(item["stack"])
    adapter = scripted.ScriptedAdapter(fixture, variant)
    try:
        payload, usage = simulate(adapter, job, request, fault)
    except TimeoutError:
        return failure(job, "timeout", "session_timeout")
    except FileNotFoundError:
        return failure(job, "invalid", "tool_unavailable")
    if job.role == "review":
        try:
            scripted.check_review(fixture, request["draft"], payload)
        except ValueError:
            return failure(job, "invalid", "malformed_review")
        data = canonical(payload)
    else:
        if not scripted.trusted_patch(fixture, payload):
            return failure(job, "invalid", "unrecognized_patch")
        data = payload.encode("utf-8")
    return "done", "completed", data, usage


def check_sources(sources):
    for relative, expected in sources.items():
        if demo.digest((demo.ROOT / relative).read_bytes()) != expected:
            raise ValueError(f"{relative} changed during run")


def score_task(store, item, done, items, sources):
    """Only score completed, allowlisted calibration bytes after the whole block locks."""
    fixture = fixture_for(item["task_id"])
    task = calibration(item["task_id"])
    check_sources(sources)
    tests = {}
    for suite in ("test_visible", "test_hidden"):
        path = demo.FIXTURES / fixture / (suite + ".py")
        tests[suite] = path.read_bytes()
        if demo.digest(tests[suite]) != sources[str(path.relative_to(demo.ROOT))]:
            raise ValueError("test suite changed during run")
    cache = {}
    rows = []
    for key in item["depends_on"]:
        spec = items[key]
        record = done[key]
        result = record.result
        data = store.read("artifacts", result.artifact_digest)
        if not spec["route"]:
            continue
        writer = spec["writer"]
        draft = done[f"{item['task_id']}/{writer}/D"].result
        review = done[spec["review_id"]].result if spec["review_id"] else None
        outcome = result.state
        candidate = None
        suites = None
        if outcome == "done":
            if not scripted.trusted_patch(fixture, data.decode("utf-8")):
                raise ValueError("refusing to score an unrecognized candidate")
            candidate = result.artifact_digest
            if candidate not in cache:
                cache[candidate] = {
                    suite: demo.score(data, suite, blob) for suite, blob in tests.items()
                }
            suites = cache[candidate]
            outcome = "pass" if all(suites.values()) else "fail"
        rows.append(dict(task_id=task, fixture=fixture, writer=writer, arm=spec["route"],
                         draft_sha256=draft.artifact_digest, draft_status=draft.state,
                         review_sha256=review.artifact_digest if review else "",
                         review_status=review.state if review else None,
                         delivered_sha256=record.job.input_digests.get("feedback"),
                         candidate_sha256=candidate, suites=suites, outcome=outcome,
                         exit_reason=result.exit_reason))
    analyze.validate({"task_order": [task]}, rows)
    return canonical(rows)


def process(store, item, items, done, history, config, close_interrupted, on_claim):
    state, saved_job, saved_result = history
    job, request, failed = prepare(store, item, done, state != "pending")
    if saved_job is not None and saved_job != demo.encode(asdict(job)):
        raise ValueError("input digest mismatch for " + job.id)
    area = "scores" if job.role == "score" else "artifacts"
    if saved_result is not None:
        result = Result(**json.loads(saved_result))
        if state != result.state:
            raise ValueError("terminal state mismatch")
        return Record(job, result, store.read(area, result.artifact_digest))

    interrupted = state == "running"
    if interrupted and not close_interrupted:
        raise ValueError(f"{job.id} was in flight. Inspect the run before using --resume --close-interrupted")
    if not interrupted:
        store.claim(job, item["depends_on"])
        if on_claim:
            on_claim(job)
    start = monotonic_ns()
    if job.role == "score":
        # Local deterministic scoring is safe to repeat only after explicit recovery.
        data = score_task(store, item, done, items, config["sources"])
        state, reason, usage = "done", "scored", None
    elif failed:
        state, reason, data, usage = failure(job, "blocked", "upstream: " + ", ".join(failed))
    elif interrupted:
        state, reason, data, usage = failure(job, "invalid", "interrupted_unknown")
    else:
        state, reason, data, usage = dispatch(job, item, request, config["faults"].get(job.id))
    elapsed = (monotonic_ns() - start) // 1_000_000
    result = Result(state, store.put(area, data), reason, elapsed, usage)
    store.finish(job, result)
    return Record(job, result, data)


def run(name, *, plan=None, faults=None, resume=False, close_interrupted=False,
        on_claim=None, on_commit=None):
    if close_interrupted and not resume:
        raise ValueError("--close-interrupted requires --resume")
    config = snapshot(schedule.build_schedule(1) if plan is None else plan,
                      {} if faults is None else faults)
    plan = config["plan"]
    items = {item["job_id"]: item for item in plan["jobs"]}
    done = {}
    with open_run(name, config, resume) as (store, history):
        for key, item in items.items():
            record = process(store, item, items, done, history[key], config,
                             close_interrupted, on_claim)
            done[key] = record
            if on_commit and history[key][2] is None:
                on_commit(record.job)
        candidates = [row for r in done.values() if r.job.role == "score" for row in json.loads(r.data)]
        order = [calibration(t) for t in plan["task_order"]]
        analyze.validate({"task_order": order}, candidates)
        sessions = [r for r in done.values() if r.job.role != "score"]
        report = dict(mode="scripted", live_sessions=0, scheduled_sessions=len(sessions),
                      task_order=order, scoring_steps=len(order),
                      states=dict(Counter(r.result.state for r in sessions)),
                      exceptions=[dict(job=calibration(r.job.id), reason=r.result.exit_reason)
                                  for r in sessions if r.result.state != "done"],
                      missing_usage=[calibration(r.job.id) for r in sessions
                                     if r.result.usage is None and r.result.state == "done"],
                      candidates=candidates)
        check_sources(config["sources"])
        freeze(store.root / "report.json", render(report))
        return report


def render(report):
    return (json.dumps(report, sort_keys=True, indent=2) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="new local run-* folder or existing folder with --resume")
    parser.add_argument("--plan", type=Path, help="exact schedule.py JSON (default one task)")
    parser.add_argument("--fault", action="append", default=[], metavar="JOB_ID=KIND",
                        help="simulate one of " + ", ".join(sorted(FAULTS)))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--close-interrupted", action="store_true",
                        help="record a stale session as invalid without retrying it, or redo local scoring")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        faults = dict(f.split("=", 1) for f in args.fault)
        if len(faults) != len(args.fault):
            raise ValueError("duplicate fault target")
        plan = json.loads(args.plan.read_text(encoding="utf-8")) if args.plan else schedule.build_schedule(1)
        if not isinstance(plan, dict):
            raise ValueError("expected a schedule object")
        report = run(args.name, plan=plan, faults=faults, resume=args.resume,
                     close_interrupted=args.close_interrupted)
    except (OSError, ValueError, sqlite3.Error, RecursionError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(render(report))


if __name__ == "__main__":
    main()
