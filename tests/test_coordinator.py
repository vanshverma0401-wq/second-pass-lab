"""Exercise durable claims and replay with the only supported offline adapter."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import coordinator
import demo
import schedule
import scripted


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(folder.name)
        self.name = "run-test"
        self.root = Path(self.name)
        self.plan = schedule.build_schedule(1)

    def sql(self, statement):
        with sqlite3.connect(self.root / "queue.sqlite") as db:
            return db.execute(statement).fetchall()

    def crash(self, hook):
        code = f"""
import os, sys
sys.path.insert(0, sys.argv[1])
import coordinator
coordinator.run('run-test', {hook}=lambda job: os._exit(43) if job.role=='review' else None)
"""
        child = subprocess.run([sys.executable, "-B", "-c", code, str(Path(coordinator.__file__).parent)],
                               timeout=10)
        self.assertEqual(child.returncode, 43)

    def test_kill_after_review_and_finish_without_repeating_it(self):
        self.crash("on_commit")
        committed = []
        with patch("socket.socket", side_effect=AssertionError("network call")):
            report = coordinator.run(self.name, resume=True, on_commit=committed.append)
        self.assertEqual(len(committed), 14)
        self.assertEqual(committed[-1].role, "score")
        self.assertEqual(report, coordinator.run("run-fresh"))
        self.assertEqual(self.sql("SELECT job_id FROM events WHERE state='running' ORDER BY seq"),
                         [(j["job_id"],) for j in self.plan["jobs"]])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM events"), [(34,)])
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("DELETE FROM events")
        self.assertEqual((self.root.stat().st_mode & 0o777), 0o700)
        for directory in ("inputs", "artifacts", "scores"):
            for file in (self.root / directory).iterdir():
                self.assertEqual(file.stat().st_mode & 0o777, 0o400)

    def test_in_flight_claim_is_never_dispatched_twice(self):
        self.crash("on_claim")
        with patch.object(scripted.ScriptedAdapter, "perform", side_effect=AssertionError("redispatch")):
            with self.assertRaisesRegex(ValueError, "in flight"):
                coordinator.run(self.name, resume=True)
        report = coordinator.run(self.name, resume=True, close_interrupted=True)
        self.assertEqual(len(report["candidates"]), 12)
        self.assertEqual(sum(r["outcome"] == "blocked" for r in report["candidates"]), 2)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM events WHERE state='running'"), [(17,)])
        self.assertEqual(report, coordinator.run(self.name, resume=True))

    def test_tamper_with_committed_file_or_ledger(self):
        self.crash("on_commit")
        file = next((self.root / "artifacts").iterdir())
        original = file.read_bytes()
        file.chmod(0o600)
        file.write_bytes(b'[]')
        file.chmod(0o400)
        with self.assertRaisesRegex(ValueError, "digest"):
            coordinator.run(self.name, resume=True)
        file.chmod(0o600)
        file.write_bytes(original)
        file.chmod(0o400)
        self.sql("UPDATE jobs SET result='{}' WHERE state='done'")
        with self.assertRaisesRegex(ValueError, "history"):
            coordinator.run(self.name, resume=True)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM events"), [(6,)])

    def test_mixed_fault_receipts_and_no_hidden_feedback(self):
        fault = {"pilot-001/codex/review-X":"invalid", "pilot-001/claude/R":"missing-usage",
                 "pilot-001/codex/R":"timeout", "pilot-001/claude/S":"unavailable"}
        result = coordinator.run(self.name, faults=fault)
        rows = {(r["writer"], r["arm"]): r for r in result["candidates"]}
        self.assertEqual(rows["codex", "R"]["outcome"], "timeout")
        self.assertEqual(rows["claude", "S"]["outcome"], "invalid")
        self.assertEqual(rows["codex", "X"]["review_sha256"], rows["codex", "XF"]["review_sha256"])
        self.assertIsNone(rows["codex", "XF"]["candidate_sha256"])
        self.assertEqual(rows["codex", "XF"]["outcome"], "blocked")
        usage, = self.sql("SELECT result FROM jobs WHERE job_id='pilot-001/claude/R'")[0]
        self.assertIsNone(json.loads(usage)["usage"])
        self.assertEqual(len(result["candidates"]), 12)
        for f in (self.root / "inputs").iterdir():
            value = json.loads(f.read_bytes())
            self.assertEqual(set(value["public"]), {"brief.md", "target.py", "test_visible.py"})
            self.assertLessEqual(value.keys(), {"prompt", "public", "draft", "feedback"})
            for claim in value.get("feedback", []):
                self.assertEqual(set(claim), {"claim", "args", "expected"})

    def test_no_adapter_or_network_on_resume(self):
        original = coordinator.run(self.name)
        with patch.object(scripted.ScriptedAdapter, "perform", side_effect=AssertionError("redispatch")), \
             patch("socket.socket", side_effect=AssertionError("network call")), \
             patch("subprocess.Popen", side_effect=AssertionError("unexpected process")):
            self.assertEqual(original, coordinator.run(self.name, resume=True))
        self.assertEqual(json.loads((self.root / "report.json").read_bytes()), original)

    def test_no_alias_or_unsafe_resume(self):
        self.crash("on_commit")
        Path("run-alias").symlink_to(self.name)
        with self.assertRaises(ValueError):
            coordinator.run("run-alias", resume=True)
        (self.root / "inputs").rename("backup")
        (self.root / "inputs").symlink_to(Path.cwd() / "backup")
        with self.assertRaises(ValueError):
            coordinator.run(self.name, resume=True)

    def test_preblocked_job_stays_blocked_after_interruption(self):
        key = "pilot-001/codex/review-X"
        faults = {"pilot-001/codex/D": "timeout"}

        def interrupt(job):
            if job.id == key:
                raise InterruptedError

        with self.assertRaises(InterruptedError):
            coordinator.run(self.name, faults=faults, on_claim=interrupt)
        report = coordinator.run(self.name, faults=faults, resume=True, close_interrupted=True)
        self.assertEqual(report["states"], {"done": 8, "blocked": 7, "timeout": 1})
        self.assertEqual(self.sql("SELECT state FROM jobs WHERE job_id='pilot-001/codex/review-X'"),
                         [("blocked",)])

    def test_concurrent_resume_cannot_close_an_active_claim(self):
        def competing_worker(job):
            if job.id != self.plan["jobs"][0]["job_id"]:
                return
            child = subprocess.run([sys.executable, "-B", coordinator.__file__, self.name,
                                    "--resume", "--close-interrupted"], timeout=5, capture_output=True)
            self.assertNotEqual(child.returncode, 0)
            self.assertIn(b"active worker", child.stderr)
        result = coordinator.run(self.name, on_claim=competing_worker)
        self.assertEqual(result["states"], {"done": 16})

    def test_detect_suite_drift_without_editing_fixtures(self):
        original = Path.read_bytes
        suite = demo.FIXTURES / "seek" / "test_hidden.py"
        changed = False

        def read(path):
            return original(path) + (b"# changed" if changed and path == suite else b"")

        def after_review(job):
            nonlocal changed
            if job.role == "review":
                changed = True

        with patch.object(Path, "read_bytes", read), \
             patch.object(demo, "score", side_effect=AssertionError("scored altered fixture")), \
             self.assertRaisesRegex(ValueError, "changed during run"):
            coordinator.run(self.name, on_commit=after_review)
        self.assertFalse((self.root / "report.json").exists())

    def test_fresh_run_allows_only_trusted_offline_scoring(self):
        run = subprocess.run
        def checked(command, *args, **kwargs):
            self.assertEqual(command[:-1], [sys.executable, "-B", "-E", "-s", "-S", "-m", "unittest"])
            self.assertIn(command[-1], ("test_visible", "test_hidden"))
            self.assertTrue(scripted.trusted_patch("seek", (Path(kwargs["cwd"]) / "target.py").read_text()))
            return run(command, *args, **kwargs)
        with patch("socket.socket", side_effect=AssertionError("network call")), \
             patch("socket.getaddrinfo", side_effect=AssertionError("name resolution")), \
             patch("subprocess.run", side_effect=checked) as calls:
            result = coordinator.run(self.name)
        self.assertEqual(calls.call_count, 4)
        self.assertEqual(result["live_sessions"], 0)
