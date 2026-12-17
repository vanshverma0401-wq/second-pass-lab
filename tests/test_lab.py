import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import demo
import analyze
import schedule


class Calibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = demo.demo()
        cls.cases = {c["id"]:c for c in cls.data["cases"]}

    def test_outcomes(self):
        self.assertEqual(self.data["live_sessions"], 0)
        for name, pattern in [("seek","011"), ("inventory","101"), ("streak","010")]:
            cases = self.cases[name]["scores"]
            self.assertEqual([r["arm"] for r in cases], ["draft","raw","filtered"])
            self.assertTrue(all(r["visible"] for r in cases))
            self.assertEqual([int(r["hidden"]) for r in cases], list(map(int, pattern)))

    def test_filter(self):
        self.assertEqual(self.cases["seek"]["routes"], {"raw":[0,1], "filtered":[0]})
        self.assertFalse(self.cases["inventory"]["routes"]["filtered"])
        self.assertFalse(self.cases["streak"]["routes"]["filtered"])
        self.assertFalse(demo.identical(1, True))

    def test_flaky_failure(self):
        with patch.object(demo, "evaluate", side_effect=[1, 2, 2]):
            result = demo.route("seek", demo.CASES["seek"]["findings"][0])
        self.assertEqual(result["decision"], "withhold")

    def test_export_is_allowlisted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "example"
            demo.export("seek", path)
            self.assertEqual({p.name for p in path.iterdir()}, {"target.py","brief.md","test_visible.py"})
            with self.assertRaises(FileExistsError):
                demo.export("inventory", path)

    def test_report_escaping(self):
        html = demo.render({"cases":[], "probe":"</script><script>bad()"})
        self.assertNotIn("<script>bad()", html)
        self.assertNotIn("__DEMO_JSON__", html)

    def test_all_base_and_reference_suites(self):
        for name in demo.CASES:
            r = demo.FIXTURES / name
            for candidate in ("target.py","reference.py"):
                for suite in ("test_visible","test_hidden"):
                    expected = candidate == "reference.py" or suite == "test_visible"
                    self.assertEqual(demo.score((r/candidate).read_bytes(), suite,
                                      (r/(suite+".py")).read_bytes()), expected, (name,candidate,suite))


class Analysis(unittest.TestCase):
    def setUp(self):
        self.plan = schedule.build_schedule(2)
        self.rows = analyze.blank(self.plan)
        for r in self.rows:
            r["outcome"] = "pass" if r["arm"] == "XF" and r["writer"] == "codex" else "fail"
            r["draft_sha256"] = "a"*64
            if r["arm"] not in ("D", "R"):
                r["review_sha256"] = "b"*64

    def test_paired_estimate(self):
        result = analyze.summarize(self.plan,self.rows)
        self.assertEqual(result["primary_XF_minus_X_pp"],50)
        self.assertEqual(result["by_writer"]["codex"]["XF_only"],2)
        self.assertNotIn("exploratory_task_bootstrap_95_pp",result)

    def test_timeout_counts_and_denominator(self):
        next(r for r in self.rows if r["outcome"]=="pass")["outcome"] = "timeout"
        self.assertEqual(analyze.summarize(self.plan,self.rows)["primary_XF_minus_X_pp"],25)

    def test_reject_bad_inputs(self):
        for data in [self.rows[:-1], self.rows+[self.rows[0]]]:
            with self.assertRaises(ValueError):
                analyze.validate(self.plan,data)
        for key, value in [("review_sha256","c"*64), ("draft_sha256","f"*64), ("outcome","")]:
            rows = copy.deepcopy(self.rows)
            rows[-1][key] = value
            with self.assertRaises(ValueError):
                analyze.validate(self.plan,rows)
