"""Contract checks for the development-only, non-executable handoff."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import handoff


class Handoff(unittest.TestCase):
    def test_mirror_prompts_are_private_and_never_dispatched(self):
        with tempfile.TemporaryDirectory() as folder:
            cwd = Path.cwd()
            os.chdir(folder)
            try:
                with patch("socket.socket", side_effect=AssertionError("network")), \
                     patch("subprocess.Popen", side_effect=AssertionError("dispatch")):
                    run = handoff.prepare("run-example")
                root = Path("run-example")
                self.assertEqual(json.loads((root / "receipt.json").read_bytes()), run)
                self.assertEqual(run["live_sessions"], 0)
                self.assertEqual(run["extra_limit_cents"], 0)
                self.assertEqual(run["budget_blocker"], "unverified")
                sessions = run["sessions"]
                self.assertEqual([s["tool"] for s in sessions], ["codex","claude","claude","codex"])
                prompts = []
                for session in sessions:
                    self.assertIsNone(session["usage"])
                    p = root / session["file"]
                    self.assertEqual(p.stat().st_mode & 0o777, 0o400)
                    prompts.append(p.read_text())
                    self.assertNotRegex(prompts[-1].lower(), r"codex|claude|pilot|receipt|session")
                self.assertEqual(prompts[:2], prompts[2:])
                self.assertIn('"small_through":6', prompts[1])
                with self.assertRaises(FileExistsError):
                    handoff.prepare("run-example")
                with self.assertRaises(ValueError):
                    handoff.prepare("run-example/../run-unsafe")
            finally:
                os.chdir(cwd)

    def test_reject_unsafe_edit_and_timeout(self):
        for raw in ('{}', '[]', '{', '{"path":"../sizes.json","small_through":6}',
                    '{"path":"sizes.json","small_through":true}',
                    '{"path":"sizes.json","small_through":NaN}',
                    '{"path":"sizes.json","small_through":6,"small_through":5}',
                    '{"path":"sizes.json","small_through":5,"code":"pass"}',
                    handoff.EDIT + " " * 512):
            with self.assertRaises(ValueError, msg=raw):
                handoff.edit(raw, 0)
        with self.assertRaises(TimeoutError):
            handoff.edit(handoff.EDIT, handoff.CAP_MS + 1)
        with self.assertRaises(TimeoutError):
            handoff.review(6, handoff.REVIEW, handoff.CAP_MS + 1)

    def test_verify_counterexample_or_valid_abstention(self):
        self.assertEqual(handoff.edit(handoff.EDIT, 0), 6)
        self.assertEqual(handoff.review(6, handoff.REVIEW, 0)["size"], 6)
        self.assertIsNone(handoff.review(5, '{"counterexample":null}', 0))
        for raw in ('{"counterexample":null}', 'invalid', '{"counterexample":{}}',
                    '{"counterexample":{"size":7,"expected":"large","actual":"small"}}'):
            with self.assertRaises(ValueError):
                handoff.review(6, raw, 0)

    def test_every_threshold_and_counterexample(self):
        for limit in range(1, 11):
            proposal = json.dumps(dict(path="sizes.json", small_through=limit))
            actual_limit = handoff.edit(proposal, handoff.CAP_MS)
            prompt = handoff.review_prompt(actual_limit)
            self.assertIn(f'{{"small_through":{limit}}}', prompt)
            for size in range(1, 11):
                expected = "large" if size > 5 else "small"
                actual = "large" if size > limit else "small"
                for reported in ("small", "large"):
                    for predicted in ("small", "large"):
                        claim = dict(size=size, expected=reported, actual=predicted)
                        raw = json.dumps(dict(counterexample=claim))
                        if (reported, predicted) == (expected, actual) and actual != expected:
                            self.assertEqual(handoff.review(limit, raw, 1), claim)
                        else:
                            with self.assertRaises(ValueError):
                                handoff.review(limit, raw, 1)
        with self.assertRaises(ValueError):
            handoff.review_prompt(True)

    def test_unverified_cost_is_blocked(self):
        for limit, upper in ((None, 0), (100, None), (False, 0), (100, -1), (10, 11)):
            self.assertTrue(handoff.budget_blocker(limit, upper))
        self.assertIsNone(handoff.budget_blocker(10, 10))
