"""One private SQLite queue per run, with content-addressed files and durable claims."""
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
import fcntl
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from demo import digest, encode


@dataclass(frozen=True)
class Job:
    id: str
    task: str
    role: str
    input_digests: dict
    limits: dict


@dataclass(frozen=True)
class Result:
    state: str
    artifact_digest: str
    exit_reason: str
    elapsed_ms: int
    usage: dict | None


TERMINAL = {"done", "invalid", "timeout", "blocked"}


def canonical(value):
    return encode(value).encode("utf-8")


def read_private(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o377:
        raise ValueError(f"missing or unsafe artifact: {path.name}")
    return path.read_bytes()


def freeze(path, data):
    """Commit once under the run lock. Refuse to replace even a damaged object."""
    if os.path.lexists(path):
        if read_private(path) != data:
            raise ValueError(f"artifact digest mismatch: {path.name}")
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fchmod(tmp.fileno(), 0o400)
            os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


class Store:
    def __init__(self, root, db):
        self.root, self.db = root, db

    def put(self, area, data):
        key = digest(data)
        freeze(self.root / area / key, data)
        return key

    def read(self, area, key):
        if not re.fullmatch("[0-9a-f]{64}", key):
            raise ValueError("invalid artifact digest")
        data = read_private(self.root / area / key)
        if digest(data) != key:
            raise ValueError(f"artifact digest mismatch in {area}")
        return data

    def initialize(self, ids):
        self.db.executescript("""
            CREATE TABLE jobs (
                run_id TEXT NOT NULL, job_id TEXT NOT NULL, position INTEGER UNIQUE,
                state TEXT NOT NULL DEFAULT 'pending', request TEXT, result TEXT,
                PRIMARY KEY (run_id, job_id));
            CREATE TABLE events (
                seq INTEGER PRIMARY KEY, run_id TEXT NOT NULL, job_id TEXT NOT NULL,
                state TEXT NOT NULL, detail TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TRIGGER keep_events BEFORE DELETE ON events
                BEGIN SELECT RAISE(ABORT, 'append-only history'); END;
            CREATE TRIGGER freeze_events BEFORE UPDATE ON events
                BEGIN SELECT RAISE(ABORT, 'append-only history'); END;
        """)
        with self.db:
            self.db.executemany("INSERT INTO jobs(run_id,job_id,position) VALUES (?,?,?)",
                                ((self.root.name, key, pos) for pos, key in enumerate(ids)))

    def history(self, ids):
        """Require one terminal prefix, at most one unresolved claim, then pending jobs."""
        rows = self.db.execute("SELECT run_id,job_id,state,request,result FROM jobs ORDER BY position").fetchall()
        if [(run, key) for run, key, *_ in rows] != [(self.root.name, key) for key in ids]:
            raise ValueError("job order differs from snapshot")
        events = []
        pending = False
        for run, key, state, request, result in rows:
            if state == "pending" and request is None and result is None:
                pending = True
                continue
            if pending or request is None:
                raise ValueError("noncontiguous history")
            events.append((run, key, "running", request))
            if state == "running" and result is None:
                pending = True
            elif state in TERMINAL and result is not None:
                events.append((run, key, state, result))
            else:
                raise ValueError("invalid job state")
        actual = self.db.execute("SELECT run_id,job_id,state,detail FROM events ORDER BY seq").fetchall()
        if actual != events:
            raise ValueError("job history differs from ledger")
        return {key: (state, request, result) for _, key, state, request, result in rows}

    def claim(self, job, dependencies):
        request = encode(asdict(job))
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for key in dependencies:
                row = self.db.execute("SELECT state FROM jobs WHERE run_id=? AND job_id=?",
                                      (self.root.name, key)).fetchone()
                if not row or row[0] not in TERMINAL:
                    raise ValueError("dependency is not terminal")
            changed = self.db.execute("""UPDATE jobs SET state='running',request=?
                WHERE run_id=? AND job_id=? AND state='pending'""",
                                      (request, self.root.name, job.id))
            if changed.rowcount != 1:
                raise ValueError("job already claimed")
            self.db.execute("INSERT INTO events(run_id,job_id,state,detail) VALUES (?,?,'running',?)",
                            (self.root.name, job.id, request))

    def finish(self, job, result):
        if result.state not in TERMINAL:
            raise ValueError("invalid terminal state")
        detail = encode(asdict(result))
        with self.db:
            changed = self.db.execute("""UPDATE jobs SET state=?,result=?
                WHERE run_id=? AND job_id=? AND state='running' AND request=?""",
                                      (result.state, detail, self.root.name, job.id, encode(asdict(job))))
            if changed.rowcount != 1:
                raise ValueError("job is not claimed")
            self.db.execute("INSERT INTO events(run_id,job_id,state,detail) VALUES (?,?,?,?)",
                            (self.root.name, job.id, result.state, detail))


@contextmanager
def open_run(name, snapshot, resume):
    if not re.fullmatch(r"run-[A-Za-z0-9_-]+", name):
        raise ValueError("choose a direct child named run-*")
    root = Path(name)
    path = root / "queue.sqlite"
    lock_path = root / "run.lock"
    areas = ("inputs", "artifacts", "scores")
    if not resume:
        root.mkdir(mode=0o700)
        for area in areas:
            (root / area).mkdir(mode=0o700)
        path.touch(mode=0o600, exist_ok=False)
        lock_path.touch(mode=0o600, exist_ok=False)
    for directory in (root, *(root / area for area in areas)):
        if directory.is_symlink() or not directory.is_dir() or directory.stat().st_mode & 0o077:
            raise ValueError("unsafe run directory")
    for file in (path, lock_path):
        if file.is_symlink() or not file.is_file() or file.stat().st_mode & 0o077:
            raise ValueError("missing or unsafe queue/lock")
    ids = [j["job_id"] for j in snapshot["plan"]["jobs"]]
    # On Darwin an exclusive flock on the database conflicts with SQLite itself.
    with lock_path.open("rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("run already has an active worker") from exc
        config = root / "snapshot.json"
        if resume:
            if read_private(config) != canonical(snapshot):
                raise ValueError("snapshot mismatch, use the original settings or a new run")
        else:
            freeze(config, canonical(snapshot))
        with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=rw", uri=True)) as db:
            db.execute("PRAGMA synchronous=FULL")
            store = Store(root, db)
            if not resume:
                store.initialize(ids)
            yield store, store.history(ids)
