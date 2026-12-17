"""Run a restartable, local simulation using only the bundled seek example."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import random
import re
import sqlite3
import sys

import analyze
import demo
import schedule

TASK = "calibration-seek"
SOURCE = demo.FIXTURES / "seek"
EXAMPLE = demo.CASES["seek"]


def fingerprint(value):
    return demo.digest(demo.encode(value).encode())


def snapshot(seed):
    # Give a rehearsal its own namespace so a pilot scorecard will reject its rows.
    jobs = schedule.task_jobs(TASK, random.Random(seed), 300)
    files = [Path(__file__), Path(demo.__file__), Path(schedule.__file__), Path(analyze.__file__)]
    files.extend(SOURCE / name for name in (*demo.PUBLIC, "partial.py", "reference.py", "test_hidden.py"))
    return dict(mode="scripted", seed=seed, jobs=jobs, python=sys.version,
                sources={p.name: demo.digest(p.read_bytes()) for p in files})


def score(jobs, done):
    """The only executable code is from the trusted calibration fixture."""
    rows = []
    # Both fake writers can return the same bytes. Score identical bytes once.
    outcomes = {}
    for name in ("partial.py", "reference.py"):
        patch = (SOURCE / name).read_bytes()
        checks = [demo.score(patch, suite, (SOURCE / (suite + ".py")).read_bytes())
                  for suite in ("test_visible", "test_hidden")]
        outcomes[demo.digest(patch)] = "pass" if all(checks) else "fail"
    for job in jobs:
        if not job["route"]:
            continue
        result = done[job["job_id"]]
        rows.append(dict(task_id=TASK, writer=job["writer"], arm=job["route"], **result,
                         outcome=outcomes[result["candidate_sha256"]]))
    analyze.validate({"task_order": [TASK]}, rows)
    return dict(mode="scripted", fixture="seek", live_sessions=0, scripted_sessions=len(done),
                candidates=rows)


def execute(job, jobs, done):
    """Simulate the scheduled role. Only a verified example changes the filtered list."""
    if job["kind"] == "score":
        return score(jobs, done)
    if job["kind"] == "review":
        return dict(source=job["job_id"], findings=EXAMPLE["findings"])

    if job["kind"] == "draft":
        draft = demo.digest((SOURCE / EXAMPLE["draft"]).read_bytes())
    else:
        draft = done[job["depends_on"][0]]["candidate_sha256"]
    feedback = []
    review_digest = ""
    source = None
    if job["review_id"]:
        review = done[job["review_id"]]
        source, raw = review["source"], review["findings"]
        expected = f"{TASK}/{job['writer']}/review-{job['route'][0]}"
        if source != expected or raw != EXAMPLE["findings"]:
            raise ValueError("unexpected scripted review")
        review_digest = fingerprint(raw)
        feedback = raw
        if job["inputs"]["feedback"]["view"] == "filtered":
            feedback = [f for f in raw if demo.route("seek", f)["decision"] == "forward"]
    # The scripted writer fixes the bug when given any feedback.
    candidate = demo.digest((SOURCE / EXAMPLE["if_forward"]).read_bytes()) if feedback else draft
    return dict(draft_sha256=draft, review_sha256=review_digest, candidate_sha256=candidate,
                review_source=source, findings=len(feedback), delivered_sha256=fingerprint(feedback))


def initialize(db, plan):
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE config (snapshot TEXT NOT NULL)")
        db.execute("INSERT INTO config VALUES (?)", (demo.encode(plan),))
        db.execute("""CREATE TABLE jobs (id TEXT PRIMARY KEY, payload TEXT, digest TEXT,
                    CHECK ((payload IS NULL) = (digest IS NULL)))""")
        db.executemany("INSERT INTO jobs (id) VALUES (?)", [(j["job_id"],) for j in plan["jobs"]])
        db.execute("CREATE TABLE events (seq INTEGER PRIMARY KEY, job TEXT, event TEXT)")


def run(name, *, seed=17, resume=False, on_commit=None):
    if not re.fullmatch(r"run-[a-zA-Z0-9_-]+", name):
        raise ValueError("use a local directory name like run-rehearsal")
    root = Path(name)
    path = root / "queue.sqlite"
    if resume:
        if root.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError("missing or unsafe rehearsal database")
    else:
        root.mkdir(mode=0o700)
        path.touch(mode=0o600, exist_ok=False)
    plan = snapshot(seed)
    jobs = plan["jobs"]
    done = {}
    with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=rw", uri=True)) as db:
        if not resume:
            initialize(db, plan)
        if db.execute("SELECT snapshot FROM config").fetchall() != [(demo.encode(plan),)]:
            raise ValueError("snapshot mismatch, start a fresh run")
        for job in jobs:
            key = job["job_id"]
            if not set(job["depends_on"]) <= done.keys():
                raise ValueError("unsatisfied dependency")
            # Only deterministic, offline fixture work may be repeated on rollback.
            # Never hold this transaction around a provider request.
            with db:
                db.execute("BEGIN IMMEDIATE")
                saved = db.execute("SELECT payload, digest FROM jobs WHERE id=?", (key,)).fetchone()
                if saved is None:
                    raise ValueError("missing scheduled job")
                payload, digest = saved
                history = db.execute("SELECT event FROM events WHERE job=? ORDER BY seq", (key,)).fetchall()
                expected = [] if payload is None else [("started",), ("done",)]
                if history != expected:
                    raise ValueError("inconsistent job history for " + key)
                if payload is not None:
                    if demo.digest(payload.encode()) != digest:
                        raise ValueError("saved digest mismatch for " + key)
                    done[key] = json.loads(payload)
                    continue
                db.execute("INSERT INTO events(job, event) VALUES (?, 'started')", (key,))
                result = execute(job, jobs, done)
                db.execute("UPDATE jobs SET payload=?, digest=? WHERE id=?",
                           (demo.encode(result), fingerprint(result), key))
                db.execute("INSERT INTO events(job, event) VALUES (?, 'done')", (key,))
            done[key] = result
            if on_commit:
                on_commit(job)
    return done[jobs[-1]["job_id"]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="fresh run-* folder or a previous folder with --resume")
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        result = run(args.name, seed=args.seed, resume=args.resume)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
