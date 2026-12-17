"""Offline coordinator acceptance checks. No provider or external patch is used."""
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import rehearse


class Rehearsal(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        start = Path.cwd()
        self.addCleanup(os.chdir, start)
        os.chdir(temp.name)
        self.run_name = "run-check"

    def test_crash_after_first_review_and_replay(self):
        # Abrupt exit immediately after a committed review. No graceful cleanup.
        code = """
import os, sys
sys.path.insert(0, sys.argv[1])
import rehearse
rehearse.run('run-check', on_commit=lambda j: os._exit(37) if j['kind']=='review' else None)
"""
        child = subprocess.run([sys.executable, "-B", "-c", code, str(Path(rehearse.__file__).parent)])
        self.assertEqual(child.returncode, 37)
        events = []
        with patch("socket.socket", side_effect=AssertionError("network access")), \
             patch.object(rehearse, "execute", wraps=rehearse.execute) as execute:
            result = rehearse.run(self.run_name, resume=True, on_commit=events.append)
            self.assertEqual(execute.call_count, 14)
            self.assertEqual(events[-1]["kind"], "score")
            self.assertEqual(rehearse.run(self.run_name, resume=True), result)
            self.assertEqual(execute.call_count, 14)
        self.assertEqual(result, rehearse.run("run-clean"))
        self.assertEqual(result["live_sessions"], 0)
        self.assertEqual(result["scripted_sessions"], 16)
        self.assertEqual(len(result["candidates"]), 12)
        for writer in ("codex", "claude"):
            arms = {r["arm"]:r for r in result["candidates"] if r["writer"] == writer}
            self.assertEqual(set(arms), {"D", "R", "S", "SF", "X", "XF"})
            self.assertEqual(len({r["draft_sha256"] for r in arms.values()}), 1)
            for a in ("S", "X"):
                self.assertEqual(arms[a]["review_sha256"], arms[a+"F"]["review_sha256"])
                self.assertEqual(arms[a]["review_source"], f"calibration-seek/{writer}/review-{a}")
                self.assertEqual(arms[a]["review_source"], arms[a+"F"]["review_source"])
                self.assertEqual(arms[a]["findings"], 2)
                self.assertEqual(arms[a+"F"]["findings"], 1)
            self.assertEqual(arms["D"]["outcome"], "fail")
            self.assertEqual(arms["R"]["outcome"], "fail")
            self.assertEqual(arms["XF"]["outcome"], "pass")

    def test_refuse_changes_before_doing_more_work(self):
        def stop(job):
            if job["kind"] == "review":
                raise InterruptedError
        with self.assertRaises(InterruptedError):
            rehearse.run(self.run_name, on_commit=stop)
        with patch.object(rehearse, "execute", side_effect=AssertionError("unexpected call")):
            with self.assertRaisesRegex(ValueError, "snapshot"):
                rehearse.run(self.run_name, resume=True, seed=42)
            with sqlite3.connect("run-check/queue.sqlite") as db:
                db.execute("UPDATE jobs SET digest='broken' WHERE digest IS NOT NULL")
            with self.assertRaisesRegex(ValueError, "digest"):
                rehearse.run(self.run_name, resume=True)

    def test_cli_is_byte_stable_and_lost_output_is_not_rerun(self):
        command = [sys.executable, "-B", rehearse.__file__, self.run_name]
        fresh = subprocess.check_output(command)
        self.assertEqual(fresh, subprocess.check_output([*command, "--resume"]))
        with sqlite3.connect("run-check/queue.sqlite") as db:
            db.execute("UPDATE jobs SET payload=NULL, digest=NULL WHERE rowid=1")
        with self.assertRaisesRegex(ValueError, "history"):
            rehearse.run(self.run_name, resume=True)

    def test_run_directory_boundary(self):
        for bad in ("../run-bad", "run-x/y", "pilot", "run-..", "/tmp/run-test"):
            with self.assertRaises(ValueError):
                rehearse.run(bad)
        Path("run-old").mkdir()
        Path("run-link").symlink_to("run-old")
        with self.assertRaises(FileExistsError):
            rehearse.run("run-old")
        with self.assertRaises(ValueError):
            rehearse.run("run-link", resume=True)
