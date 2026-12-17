"""Checks for pilot packaging, control separation and deterministic qualification."""
import copy
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from pilot import feedback, isolation, packages, probe, qualify
from pilot.checks import cases, oracle
from pilot.mutants import variants


TASK = "pilot-002"


def base(task):
    files = packages.source(task)
    files.pop("test_visible.py")
    return files


class PackageTests(unittest.TestCase):
    def test_allowlisted_public_content_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            previous = Path.cwd()
            os.chdir(tmp)
            try:
                for task in packages.MODULES:
                    target = "run-" + task
                    hashes = packages.export(task, target)
                    root = Path(target)
                    files = {f.name: f.read_text() for f in root.iterdir()}
                    self.assertEqual(set(files), packages.modules(task) | {"brief.md", "test_visible.py"})
                    self.assertEqual(hashes, packages.hashes(files))
                    self.assertNotIn("pilot-", files["brief.md"])
                    self.assertNotIn("private", files["brief.md"].lower())
                    with self.assertRaises(FileExistsError):
                        packages.export(task, target)
                with self.assertRaises(ValueError):
                    packages.export(TASK, "../escape")
            finally:
                os.chdir(previous)

    def test_reject_unsafe_files_and_unsupported_platform(self):
        for extra in ("../a.py", "test_visible.py", "runner.py", "config.py"):
            with self.assertRaises(ValueError):
                isolation.evaluate(TASK, {**base(TASK), extra: ""}, [])
        with patch.object(isolation.sys, "platform", "unsupported"), \
             patch("subprocess.Popen", side_effect=AssertionError("host fallback")):
            with self.assertRaises(isolation.WorkerError):
                isolation.evaluate(TASK, base(TASK), [])

    def test_review_rejected_before_any_worker(self):
        valid = dict(claim="A claim.", args=[{"jobs": {}, "completed": []}], expected={})
        with patch.object(feedback, "evaluate", side_effect=AssertionError("invalid input executed")):
            for invalid in ([valid]*2, [valid]*4, [dict(valid, reason="r")],
                            [dict(valid, claim=" "*2)], [dict(valid, args=[{"jobs": {}}])],
                            [dict(valid, expected=[])], [dict(valid, expected={"huge": "x"*17000})]):
                with self.assertRaises(ValueError):
                    feedback.check_review(TASK, base(TASK), invalid)
            self.assertEqual(feedback.check_review(TASK, base(TASK), []), ([], []))

    def test_review_instability_and_timeout(self):
        item = dict(claim="Check output.", args=[{"jobs": {}, "completed": []}],
                    expected={"waves": [], "unresolved": []})
        for runs, reason in (([[item["expected"]], [{}], [item["expected"]]], "unstable"),
                             ([[item["expected"]], isolation.WorkerTimeout()], "timeout")):
            with patch.object(feedback, "evaluate", side_effect=runs):
                self.assertEqual(feedback.check_review(TASK, base(TASK), [item]), ([], [reason]))

    def test_later_waves_independently_detected(self):
        reference = packages.source(TASK, reference=True)
        self.assertIn("later_wave_order", variants(TASK, reference))
        self.assertTrue(any(len(waves) > 1 and len(waves[1]) >= 2
                            for waves in (oracle(TASK, x)["waves"] for x in cases(TASK, 0, 0))))


@unittest.skipUnless(sys.platform == "darwin", "requires macOS isolation")
class IsolatedEvaluation(unittest.TestCase):
    def test_independent_checks_and_all_retained_mutants(self):
        for task in packages.MODULES:
            result = qualify.check(task, [17, 43], 16)
            self.assertEqual(result["unique_inputs"], result["inputs"])
            self.assertEqual(result["differences"]["reference"], 0)
            self.assertEqual(result["inputs"] + result["public_overlap"] + result["duplicates"],
                             8 + 32)
            self.assertEqual(result["visible"], {"base": 3, "reference": 3})
            self.assertTrue(all(n > 0 for k,n in result["differences"].items() if k != "reference"))

    def test_detect_independent_later_wave_mutant_on_curated_inputs(self):
        ref = packages.source(TASK, reference=True)
        program = variants(TASK, ref)["later_wave_order"]
        self.assertEqual(program["planner.py"], base(TASK)["planner.py"])
        sample = cases(TASK, 0, 0)
        answers = [oracle(TASK, x) for x in sample]
        self.assertNotEqual(answers, isolation.evaluate(TASK, program, sample))

    def test_no_public_or_repeated_cases_in_scoring(self):
        # Verify that only unique non-public inputs in the pool
        # reach the trusted scorer and each program.
        task = "pilot-004"
        _, public = isolation.evaluate(task, base(task), collect_visible=True)
        sample = cases(task, 0, 0)
        with patch.object(qualify, "inputs", return_value=public + sample + sample):
            result = qualify.check(task, [17], 0)
        self.assertEqual(result["public_overlap"], len(public))
        self.assertEqual(result["duplicates"], len(sample))
        self.assertEqual(result["inputs"], len(sample))

    def test_worker_keeps_json_types_and_discards_module_state(self):
        program = base(TASK)
        sample = dict(jobs={}, completed=[])
        for bad in ("(1,2)", "{1: 'text'}", "[1.0]"):
            program["report.py"] = "def solve(case): return " + bad
            with self.assertRaises(isolation.WorkerError):
                isolation.evaluate(TASK, program, [sample])
        program["report.py"] = "count = 0\ndef solve(case):\n global count\n count += 1\n return count\n"
        self.assertEqual(isolation.evaluate(TASK, program, [sample, sample]), [1, 1])

    def test_check_public_example_only_and_forward_no_verdict(self):
        good = dict(claim="A repeated prerequisite prevents dispatch.",
                    args=[dict(jobs={"x": [], "next": ["x", "x"]}, completed=[])],
                    expected={"waves": [["x"], ["next"]], "unresolved": []})
        unsupported = dict(good, claim="The order differs.", expected={"waves": [], "unresolved": []})
        passing = dict(unsupported, claim="Empty jobs have a wave.", args=[dict(jobs={}, completed=[])])
        original = [unsupported, good, passing]
        before = copy.deepcopy(original)
        with patch("pilot.checks.cases", side_effect=AssertionError("private suite consulted")), \
             patch("pilot.checks.oracle", side_effect=AssertionError("private scorer consulted")):
            subset, log = feedback.check_review(TASK, base(TASK), original)
        self.assertEqual(original, before)
        self.assertEqual(subset, [good])
        self.assertEqual(log, ["unsupported", "reproduced", "passing"])
        subset[0]["args"].clear()
        self.assertEqual(original, before)

    def test_isolation_probe(self):
        evidence = probe.verify()
        self.assertGreaterEqual(len(evidence), 13)
        self.assertTrue(all(evidence.values()))

    def test_input_mutation_rejected(self):
        program = base(TASK)
        program["report.py"] = "def solve(case):\n    case.clear()\n    return {}\n"
        with self.assertRaisesRegex(isolation.WorkerError, "mutated input"):
            isolation.evaluate(TASK, program, [dict(jobs={}, completed=[])])

    def test_timeout_stops_child(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(isolation.WorkerTimeout):
                isolation.execute(Path(tmp), "import time; time.sleep(2)", {}, timeout=0.2)
