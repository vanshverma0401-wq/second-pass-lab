"""Restricted macOS worker for locally authored task qualification. No host fallback."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

from .packages import MODULES, ROOT, materialize, source, validate_patch

SANDBOX = Path("/usr/bin/sandbox-exec")
PYTHON = Path(sys.executable).resolve()
WORKER = ROOT / "worker.py"


class WorkerError(RuntimeError):
    """An incomplete worker execution is not a failed test."""


class WorkerTimeout(WorkerError):
    """The isolated child exceeded its wall-clock limit."""


def profile():
    return """(version 1)
(deny default)
(import "dyld-support.sb")
(allow process-exec (literal (param "EXEC")))
(allow file-read* file-map-executable
    (subpath "/usr/lib") (subpath "/System/Library")
    (literal (param "EXEC")) (subpath (param "PYLIB")))
(allow file-read* (literal "/dev/urandom") (literal "/dev/null")
    (subpath (param "TASK")))
(allow sysctl-read)
(deny network*)
"""


def execute(folder, code, request, timeout=12):
    """Run with empty provider state, no shell, private stdio and bounded output."""
    if sys.platform != "darwin" or not SANDBOX.is_file():
        raise WorkerError("macOS sandbox unavailable, refusing to run")
    if folder.is_symlink() or not folder.is_dir():
        raise WorkerError("unsafe workspace")
    params = {"EXEC": PYTHON, "PYLIB": Path(sys.base_prefix).resolve() / "lib",
              "TASK": folder.resolve()}
    args = [str(SANDBOX), *(f"-D{k}={v}" for k, v in params.items()), "-p", profile(),
            str(PYTHON), "-I", "-S", "-B", "-c", code]
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        with subprocess.Popen(args, cwd=folder, env={"LC_ALL": "C"}, close_fds=True,
                              start_new_session=True, stdin=subprocess.PIPE, stdout=out, stderr=err) as p:
            try:
                p.communicate(json.dumps(request, allow_nan=False).encode(), timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                p.wait()
                raise WorkerTimeout("worker wall timeout") from exc
            if p.returncode:
                err.seek(0)
                # Diagnostics belong only to the trusted operator, never the participant.
                raise WorkerError(f"worker exit {p.returncode}: {err.read(1200).decode(errors='replace')}")
        out.seek(0)
        return out.read(8 << 20)


def evaluate(task, patch, cases=None, *, collect_visible=False):
    """Run visible checks or a batch of typed inputs, never an answer key."""
    files = validate_patch(task, patch)
    visible = cases is None
    if visible:
        files["test_visible.py"] = source(task)["test_visible.py"]
    request = {"modules": MODULES[task], "visible": visible, "cases": cases}
    with tempfile.TemporaryDirectory(prefix="spl-") as tmp:
        folder = Path(tmp) / "task"
        materialize(files, folder)
        raw = execute(folder, WORKER.read_text(encoding="utf-8"), request)
    try:
        if visible:
            result = json.loads(raw)
            count = result["passed"]
            if type(count) is not int or count < 1:
                raise ValueError("empty public suite")
            return (count, result["cases"]) if collect_visible else count
        rows = [json.loads(line) for line in raw.splitlines()]
        if len(rows) != len(cases):
            raise ValueError("incomplete response")
        return rows
    except (KeyError, ValueError, TypeError) as exc:
        raise WorkerError("invalid worker response") from exc
