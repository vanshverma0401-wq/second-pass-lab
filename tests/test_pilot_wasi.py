"""Offline checks for the WASI runner. Use only locally authored fixtures."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pilot_wasi as guest
from pilot.packages import materialize, source


TASK = "pilot-002"
CASE = {"jobs": {"a": [], "b": ["a", "a"]}, "completed": []}
AVAILABLE = (importlib.util.find_spec("wasmtime") is not None
             and guest.ARCHIVE.is_file()
             and (guest.HOME / "python.wasm").is_file()
             and (guest.HOME / "lib").is_dir())


class WireTests(unittest.TestCase):
    """These checks exercise only the controller, even without a local guest."""

    def test_reject_changed_archive_before_opening(self):
        with patch.object(guest, "ARCHIVE") as archive, patch.object(guest.zipfile, "ZipFile") as opened:
            archive.read_bytes.return_value = b"unexpected data"
            with self.assertRaisesRegex(RuntimeError, "archive"):
                guest._archive()
            opened.assert_not_called()

    def test_reject_invalid_batches_and_patch_before_execution(self):
        files = source(TASK, reference=True)
        with patch.object(guest, "_execute") as execute:
            for cases in ([], [CASE] * 513, (CASE,), None):
                with self.subTest(cases=type(cases)), self.assertRaises(ValueError):
                    guest.evaluate(TASK, files, cases)
            with self.assertRaises(ValueError):
                guest.evaluate(TASK, {**files, "test_visible.py": ""}, [CASE])
            execute.assert_not_called()

    def test_reject_incomplete_extra_or_malformed_guest_output(self):
        files = source(TASK, reference=True)
        for raw in (b"", b"{}\n{}\n", b"not json\n", b'{"k":{"a":1,"a":2}}\n',
                    b"[1.0]", b"[NaN]", b"[Infinity]", b'["\\ud800"]', b'["\xff"]',
                    b"[" * 60000 + b"]" * 60000):
            with self.subTest(raw=raw[:30]), patch.object(guest, "_execute", return_value=raw):
                with self.assertRaises(guest.CandidateFailure):
                    guest.evaluate(TASK, files, [CASE])

    def test_answer_size_is_enforced_per_line(self):
        files = source(TASK, reference=True)
        line = b'["' + b"x" * ((128 << 10) - 4) + b'"]'
        with patch.object(guest, "_execute", return_value=(line + b"\n") * 2):
            self.assertEqual(len(guest.evaluate(TASK, files, [CASE, CASE])), 2)
        with patch.object(guest, "_execute", return_value=line + b" \n"):
            with self.assertRaises(guest.CandidateFailure):
                guest.evaluate(TASK, files, [CASE])


@unittest.skipUnless(AVAILABLE, "requires local Wasmtime and the pinned WASI guest")
class GuestTests(unittest.TestCase):
    def setUp(self):
        self.files = source(TASK, reference=True)

    def test_reference_and_guest_state_lifetime(self):
        self.assertEqual(guest.evaluate(TASK, self.files, [CASE]),
                         [{"waves": [["a"], ["b"]], "unresolved": []}])
        self.files["report.py"] = """
count = 0
def solve(case):
    global count
    count += 1
    return {"count": count}
"""
        self.assertEqual(guest.evaluate(TASK, self.files, [CASE, CASE]), [{"count": 1}, {"count": 2}])
        self.assertEqual(guest.evaluate(TASK, self.files, [CASE]), [{"count": 1}])

    def test_mutation_invalid_types_and_exceptions(self):
        for action in ("case['jobs']['b'].clear(); return {}", "return (1,)",
                       "return [1.0]", "return {1: 'x'}", "raise ValueError('fixture')"):
            with self.subTest(action=action), self.assertRaises(guest.CandidateFailure):
                self.files["report.py"] = "def solve(case):\n    " + action + "\n"
                guest.evaluate(TASK, self.files, [CASE])

    def test_disposable_markers_and_environment(self):
        script = """
import json, os, sys
def denied(name, mode):
    try:
        with open(name, mode):
            return False
    except OSError:
        return True
print(json.dumps({
    "own": open("/task/sample.py").read(),
    "host": denied(sys.argv[1], "r"),
    "sibling": denied("/task/../marker", "r"),
    "existing": denied("/task/sample.py", "w"),
    "new": denied("/task/new", "w"),
    "minimal": set(os.environ) <= {"PYTHONHOME", "PYTHONHASHSEED"}
}))
"""
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, SPL_WASI_MARKER="local"):
            root = Path(directory)
            task = root / "task"
            materialize({"sample.py": "fixture"}, task)
            (task / "sample.py").chmod(0o600)
            marker = root / "marker"
            marker.write_text("private fixture")
            stream = root / "input"
            stream.write_bytes(b"")
            result = json.loads(guest._guest(task, script, str(marker.resolve()), stream))
            self.assertEqual(result, dict(own="fixture", host=True, sibling=True,
                                          existing=True, new=True, minimal=True))
            self.assertEqual((task / "sample.py").read_text(), "fixture")
            self.assertFalse((task / "new").exists())
            self.assertEqual(marker.read_text(), "private fixture")

    def test_memory_ceiling(self):
        script = f"""
try:
    bytearray({guest.MEMORY + 1})
except MemoryError:
    print('bounded')
"""
        self.assertEqual(guest._execute(self.files, script, "", b"").strip(), b"bounded")

    def test_both_output_limits(self):
        for stream, limit in (("stdout", 8 << 20), ("stderr", 16 << 10)):
            with self.subTest(stream=stream):
                script = f"import sys; sys.{stream}.write('x'*{limit})"
                actual = guest._execute(self.files, script, "", b"")
                self.assertEqual(len(actual), limit if stream == "stdout" else 0)
                script = f"import sys; sys.{stream}.write('x'*{limit+1})"
                with self.assertRaises(guest.CandidateFailure) as caught:
                    guest._execute(self.files, script, "", b"")
                self.assertNotIsInstance(caught.exception, guest.CandidateTimeout)

    def test_limits_and_recovery_in_fresh_store(self):
        for limits in ({"fuel": 2_000_000_000}, {"wall": 0.1}):
            with self.subTest(limits=limits), self.assertRaises(guest.CandidateTimeout):
                guest._execute(self.files, "while True: pass", "", b"", **limits)
        self.assertEqual(guest._execute(self.files, "print(42)", "", b"").strip(), b"42")
