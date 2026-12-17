"""Regression checks for the offline stress campaign, using temporary runs only."""
from collections import Counter
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from demo import digest
import schedule
import soak


class SoakTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = list(soak.cases())

    def test_balanced_seeded_coverage(self):
        self.assertEqual(self.cases, list(soak.cases()))
        self.assertEqual(len(self.cases), 120)
        self.assertEqual(len({case.seed for case in self.cases}), 120)
        coverage, lost, orders = Counter(), Counter(), set()
        for case in self.cases:
            plan = schedule.build_schedule(4, case.seed)
            coverage[tuple(plan["task_order"]), case.scenario] += 1
            orders.add(tuple(job["job_id"] for job in plan["jobs"]))
            states = soak.expected_states(plan, case)
            if case.lost:
                lost[next(j["kind"] for j in plan["jobs"] if j["job_id"] == case.lost)] += 1
            if case.saved:
                self.assertEqual(states[case.saved], "done")
            if case.faults:
                self.assertEqual(Counter(states.values()),
                                 {"done": 56, "timeout": 1, "invalid": 2, "blocked": 9})
        self.assertEqual(len(orders), 120)
        self.assertEqual(len(coverage), 120)
        self.assertEqual(lost, {"draft": 8, "review": 8, "revision": 8})

    def fresh_folder(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(folder.name)

    def test_lost_result_is_closed_once_in_both_copies(self):
        self.fresh_folder()
        case = next(c for c in self.cases if c.lost)
        with patch("socket.socket", side_effect=AssertionError("network access")):
            row = soak.pair(case)
        self.assertEqual(row["counts"]["states"], {"done": 56, "invalid": 1, "blocked": 7})
        for name, expected in row["audit_sha256"].items():
            data = (Path(name) / "audit.json").read_bytes()
            self.assertEqual(digest(data), expected)
            self.assertEqual(json.loads(data)["adapter_calls"].count(case.lost), 1)
            self.assertEqual(digest((Path(name) / "report.json").read_bytes()), row["report_sha256"])

    def test_mixed_recovery_and_negative_controls(self):
        self.fresh_folder()
        case = next(c for c in self.cases if c.faults and c.saved)
        plan = schedule.build_schedule(4, case.seed)
        counts, *_ = soak.execute("run-test", plan, case, False)
        self.assertEqual((counts["dispatches"], counts["adapter_calls"]), (55, 53))
        self.assertEqual(counts["outcomes"]["blocked"], 7)
        root = Path("run-test")
        report = json.loads((root / "report.json").read_bytes())
        trace = json.loads((root / "audit.json").read_bytes())
        calls = trace["adapter_calls"]
        args = ("run-test", plan, case, report, trace["dispatches"])
        with self.assertRaisesRegex(AssertionError, "repeated scripted"):
            soak.audit(*args, calls + calls[:1])
        passed = next(row for row in report["candidates"] if row["outcome"] == "pass")
        passed["outcome"] = "fail"
        with self.assertRaisesRegex(AssertionError, "wrong outcome"):
            soak.audit(*args, calls)
        passed["outcome"] = "pass"
        passed["draft_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "inconsistent draft"):
            soak.audit(*args, calls)


if __name__ == "__main__":
    unittest.main()
