"""Exercise the offline coordinator through its public CLI, outside the checkout."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import analyze
import schedule


ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "pilot-plan.json"


class CoordinatorCLI(unittest.TestCase):
    def setUp(self):
        self.assertTrue((ROOT / "coordinator.py").is_file())
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.cwd = Path(folder.name)

    def cli(self, *args, reject=False):
        result = subprocess.run([sys.executable, "-B", ROOT / "coordinator.py", *args],
                                cwd=self.cwd, capture_output=True, timeout=60)
        if reject:
            self.assertNotEqual(result.returncode, 0, args)
            self.assertNotIn(b"Traceback", result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr.decode())
        return result.stdout

    def scorecard(self, output, tasks):
        result = json.loads(output)
        self.assertEqual(result["mode"], "scripted")
        self.assertEqual(result["live_sessions"], 0)
        self.assertEqual(result["scheduled_sessions"], tasks * 16)
        rows = result["candidates"]
        self.assertEqual(len(rows), tasks * 12)
        ids = [f"calibration-{i + 1:03d}" for i in range(tasks)]
        return analyze.validate({"task_order": ids}, rows)

    def test_full_schedule_replay_and_distinct_reviews(self):
        first = self.cli("run-full", "--plan", PLAN)
        self.assertEqual(first, self.cli("run-full", "--plan", PLAN, "--resume"))
        book = self.scorecard(first, 4)
        repeat = self.scorecard(self.cli("run-clean", "--plan", PLAN), 4)
        for key, row in book.items():
            self.assertIn(row["outcome"], ("pass", "fail"))
            for field in analyze.FIELDS:
                self.assertEqual(row[field], repeat[key][field], (key, field))
        for task in {key[0] for key in book}:
            hashes = {book[task, w, a]["review_sha256"]
                      for w in ("codex", "claude") for a in ("S", "X")}
            self.assertEqual(len(hashes), 4, task)
        with self.assertRaises(ValueError):
            analyze.validate(json.loads(PLAN.read_text()), list(book.values()))

    def test_mixed_faults_preserve_all_pairs(self):
        args = ("run-faults", "--fault", "pilot-001/codex/D=timeout",
                "--fault", "pilot-001/claude/review-X=invalid",
                "--fault", "pilot-001/claude/R=unavailable",
                "--fault", "pilot-001/claude/D=missing-usage")
        first = self.cli(*args)
        book = self.scorecard(first, 1)
        self.assertEqual(book["calibration-001", "codex", "D"]["outcome"], "timeout")
        self.assertEqual(book["calibration-001", "claude", "R"]["outcome"], "invalid")
        for (_, writer, arm), row in book.items():
            if writer == "claude" and arm in {"D", "S", "SF"}:
                self.assertIn(row["outcome"], ("pass", "fail"))
            elif (writer, arm) not in {("codex", "D"), ("claude", "R")}:
                self.assertEqual(row["outcome"], "blocked", (writer, arm))
        self.cli("run-faults", "--resume", reject=True)
        self.assertEqual(first, self.cli(*args, "--resume"))

    def test_reject_changed_and_invalid_schedules(self):
        plan = self.cwd / "plan.json"
        args = ("run-plan", "--plan", plan)
        original = json.dumps(schedule.build_schedule(1))
        plan.write_text(original)
        first = self.cli(*args)
        plan.write_text(json.dumps(schedule.build_schedule(1, seed=42)))
        self.cli(*args, "--resume", reject=True)
        plan.write_text(original)
        self.assertEqual(first, self.cli(*args, "--resume"))
        altered = json.loads(original)
        altered["jobs"][-1]["depends_on"].pop()
        plan.write_text(json.dumps(altered))
        self.cli("run-tampered", "--plan", plan, reject=True)
        plan.write_text("{")
        self.cli("run-invalid", "--plan", plan, reject=True)

    def test_reject_unsafe_run_names(self):
        (self.cwd / "run-parent").mkdir()
        for path in ("run-parent/../run-escape", "run-parent/run-child",
                     self.cwd / "run-absolute", "pilot-001", "run-parent"):
            with self.subTest(path=path):
                self.cli(path, reject=True)
        self.assertEqual(list(self.cwd.iterdir()), [self.cwd / "run-parent"])
        self.assertFalse(list((self.cwd / "run-parent").iterdir()))
