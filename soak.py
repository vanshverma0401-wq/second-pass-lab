"""Exercise v0.2 with 120 offline schedules and one clean-directory replay each.

On macOS run from the checkout with a fresh name:
sandbox-exec -p '(version 1) (allow default) (deny network*)' .venv/bin/python3 -B soak.py run-soak --workers 2
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from unittest.mock import patch

import analyze
import coordinator
from demo import digest
from run_store import canonical, freeze
import schedule
import scripted

SCENARIOS = ("healthy", "saved-review", "mixed", "mixed-saved-review", "lost-result")
# Expected test results of the authored examples, independent of coordinator routing.
PASSES = {"seek": {"S", "X", "SF", "XF"}, "inventory": {"D", "R", "SF", "XF"},
          "streak": {"S", "X"}}
FIXTURES = {"pilot-001": "seek", "pilot-002": "inventory",
            "pilot-003": "streak", "pilot-004": "seek"}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


@dataclass(frozen=True)
class Case:
    seed: int
    scenario: str
    faults: dict
    saved: str | None = None
    lost: str | None = None


def cases():
    """Assign five distinct seeds per block permutation, one per scenario."""
    groups = {}
    for seed in range(17, 1017):
        plan = schedule.build_schedule(4, seed)
        order = tuple(plan["task_order"])
        seeds = groups.setdefault(order, [])
        if len(seeds) < len(SCENARIOS):
            seeds.append(seed)
        if sum(map(len, groups.values())) == 24 * len(SCENARIOS):
            break
    require(len(groups) == 24 and all(len(s) == len(SCENARIOS) for s in groups.values()),
            "incomplete block-order coverage")
    for index, order in enumerate(sorted(groups)):
        for scenario, seed in zip(SCENARIOS, groups[order]):
            jobs = schedule.build_schedule(4, seed)["jobs"]
            faults = {}

            def select(block, role):
                return next(j["job_id"] for j in jobs if j["task_id"] == order[block]
                            and j["kind"] == role and j["job_id"] not in faults
                            and not faults.keys() & set(j["depends_on"]))

            if scenario.startswith("mixed"):
                faults[select(0, "draft")] = "timeout"
                faults[select(1, "review")] = "invalid"
                faults[select(2, "revision")] = "unavailable"
                faults[select(3, "revision")] = "missing-usage"
            saved = select(index % 4, "review") if scenario.endswith("saved-review") else None
            lost = None
            if scenario == "lost-result":
                lost = select(index // 3 % 4, ("draft", "review", "revision")[index % 3])
            yield Case(seed, scenario, faults, saved, lost)


def expected_states(plan, case):
    states = {}
    for job in plan["jobs"]:
        key = job["job_id"]
        if job["fresh_session"] and any(states[k] != "done" for k in job["depends_on"]):
            states[key] = "blocked"
        elif key == case.lost or case.faults.get(key) in ("invalid", "unavailable"):
            states[key] = "invalid"
        elif case.faults.get(key) == "timeout":
            states[key] = "timeout"
        else:
            states[key] = "done"
    return states


def audit(name, plan, case, report, dispatches, calls):
    """Check order, dependencies, actual calls, paired hashes and known outcomes."""
    states = expected_states(plan, case)
    sessions = [j["job_id"] for j in plan["jobs"] if j["fresh_session"]]
    expected = [key for key in sessions if states[key] != "blocked"]
    require(dispatches == expected, "unexpected, missing or repeated dispatch")
    require(calls == [key for key in expected if case.faults.get(key) not in ("timeout", "unavailable")],
            "unexpected, missing or repeated scripted adapter call")
    order = [coordinator.calibration(t) for t in plan["task_order"]]
    counts = Counter(states[k] for k in sessions)
    missing = [coordinator.calibration(k) for k in sessions if case.faults.get(k) == "missing-usage"]
    require(report["mode"] == "scripted" and report["live_sessions"] == 0
            and report["scheduled_sessions"] == len(sessions) == 64 and report["scoring_steps"] == 4
            and report["task_order"] == order and report["states"] == counts
            and report["missing_usage"] == missing, "session accounting mismatch")
    root = Path(name)
    with closing(sqlite3.connect((root / "queue.sqlite").absolute().as_uri() + "?mode=ro", uri=True)) as db:
        events = db.execute("SELECT job_id,state FROM events ORDER BY seq").fetchall()
        require(events == [(k, s) for k, state in states.items() for s in ("running", state)],
                "incorrect claim, barrier or terminal sequence")
        results = {k: json.loads(r) for k, r in db.execute("SELECT job_id,result FROM jobs")}
    if case.lost:
        require(results[case.lost]["exit_reason"] == "interrupted_unknown", "lost call retried or misclassified")
    book = analyze.validate({"task_order": order}, report["candidates"])
    for item in plan["jobs"]:
        key = item["job_id"]
        task, writer, arm = item["task_id"], item["writer"], item["route"]
        require(results[key]["state"] == states[key], f"unexpected state for {key}")
        if not arm:
            continue
        row = book[coordinator.calibration(task), writer, arm]
        outcome = states[key]
        candidate = None
        if outcome == "done":
            outcome = "pass" if arm in PASSES[FIXTURES[task]] else "fail"
            candidate = results[key]["artifact_digest"]
        review = results[item["review_id"]]["artifact_digest"] if item["review_id"] else ""
        require(row["outcome"] == outcome and row["fixture"] == FIXTURES[task]
                and row["candidate_sha256"] == candidate and row["review_sha256"] == review
                and row["draft_sha256"] == results[f"{task}/{writer}/D"]["artifact_digest"],
                f"wrong outcome or pairing for {key}")
    return dict(scheduled_sessions=len(sessions), scoring_steps=4, candidate_rows=len(book),
                dispatches=len(dispatches), adapter_calls=len(calls), missing_usage=len(missing),
                states=counts, outcomes=Counter(row["outcome"] for row in book.values()))


class InjectedStop(Exception):
    """Drop the current Python call stack while retaining the actual queue on disk."""


def execute(name, plan, case, replay):
    # Replays omit the harmless post-commit stop. A lost response must be dropped
    # in both copies, since explicit closure changes its terminal outcome.
    saved = None if replay else case.saved
    dispatches, calls = [], []
    dispatch, perform = coordinator.dispatch, scripted.ScriptedAdapter.perform

    def trace_dispatch(job, *args):
        dispatches.append(job.id)
        result = dispatch(job, *args)
        if job.id == case.lost:
            raise InjectedStop
        return result

    def trace_call(adapter, *args):
        calls.append(dispatches[-1])
        return perform(adapter, *args)

    def after_commit(job):
        if job.id == saved:
            raise InjectedStop

    def run(**kwargs):
        return coordinator.run(name, plan=plan, faults=case.faults, **kwargs)

    with patch.object(coordinator, "dispatch", trace_dispatch), \
            patch.object(scripted.ScriptedAdapter, "perform", trace_call):
        if saved or case.lost:
            try:
                run(on_commit=after_commit)
            except InjectedStop:
                pass
            else:
                raise AssertionError("interruption was not reached")
            if case.lost:
                try:
                    run(resume=True)
                except ValueError as error:
                    require(case.lost + " was in flight" in str(error), "unexpected refusal")
                else:
                    raise AssertionError("ordinary resume accepted an ambiguous call")
            report = run(resume=True, close_interrupted=bool(case.lost))
        else:
            report = run()
        require(run(resume=True) == report, "completed resume changed the report")
    counts = audit(name, plan, case, report, dispatches, calls)
    root = Path(name)
    data = (root / "report.json").read_bytes()
    require(data == coordinator.render(report), "saved report differs from return value")
    snapshot = (root / "snapshot.json").read_bytes()
    evidence = dict(name=name, after_commit=saved, lost_response=case.lost,
                    dispatches=dispatches, adapter_calls=calls, counts=counts,
                    report_sha256=digest(data), snapshot_sha256=digest(snapshot))
    freeze(root / "audit.json", canonical(evidence))
    return counts, digest(data), digest(snapshot), digest(canonical(evidence))


def pair(case):
    plan = schedule.build_schedule(4, case.seed)
    name = f"run-{case.seed:04d}"
    primary = execute(name, plan, case, False)
    repeat = execute(name + "-replay", plan, case, True)
    require(primary[:3] == repeat[:3], f"replay mismatch for seed {case.seed}")
    return dict(seed=case.seed, scenario=case.scenario, faults=case.faults,
                after_commit=case.saved, lost_response=case.lost, task_order=plan["task_order"],
                job_order_sha256=digest(canonical([j["job_id"] for j in plan["jobs"]])),
                counts=primary[0], report_sha256=primary[1], snapshot_sha256=primary[2],
                audit_sha256={name: primary[3], name + "-replay": repeat[3]})


def totals(rows, replay):
    counts = [r["counts"] for r in rows]
    total = {}
    for field in counts[0]:
        if field in ("states", "outcomes"):
            total[field] = sum((Counter(c[field]) for c in counts), Counter())
        else:
            total[field] = sum(c[field] for c in counts)
    total.update(runs=len(rows), completed_resumes=len(rows),
                 post_commit_stops=0 if replay else sum(bool(r["after_commit"]) for r in rows),
                 refused_resumes=sum(bool(r["lost_response"]) for r in rows),
                 explicit_closures=sum(bool(r["lost_response"]) for r in rows))
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", help="new direct child named run-*")
    parser.add_argument("--workers", choices=(1, 2), type=int, default=1)
    args = parser.parse_args()
    if not re.fullmatch(r"run-[A-Za-z0-9_-]+", args.output):
        parser.error("expected a direct child named run-*")
    os.umask(0o077)
    root = Path(args.output).absolute()
    root.mkdir(mode=0o700)
    source = Path(__file__).resolve()
    code_hash = digest(source.read_bytes())
    rows = []
    with ProcessPoolExecutor(args.workers, initializer=os.chdir, initargs=(root,)) as workers:
        for row in workers.map(pair, cases()):
            rows.append(row)
            if len(rows) % 10 == 0:
                print(f"{len(rows)} schedules checked with replays", flush=True)
    require(len({r["job_order_sha256"] for r in rows}) == len(rows) == 120, "repeated schedule")
    require(digest(source.read_bytes()) == code_hash, "campaign code changed")
    sources = [json.loads(path.read_bytes())["sources"] for path in root.glob("run-*/snapshot.json")]
    require(len(sources) == 240 and all(s == sources[0] for s in sources), "input drift")
    summary = dict(mode="scripted", live_sessions=0, python=sys.version, soak_sha256=code_hash,
                   sources=sources[0], fixtures=FIXTURES, distinct_schedules=len(rows),
                   block_orders=len({tuple(r["task_order"]) for r in rows}),
                   scenarios=Counter(r["scenario"] for r in rows), matched_replays=len(rows),
                   primary=totals(rows, False), replay=totals(rows, True), cases=rows)
    data = (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode()
    freeze(root / "summary.json", data)
    print(json.dumps({k: summary[k] for k in ("primary", "replay")}, indent=2))
    print(digest(data), root / "summary.json")


if __name__ == "__main__":
    main()
