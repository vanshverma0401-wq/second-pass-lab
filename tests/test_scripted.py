"""Calibration-only adapter and review validation."""
import copy
import unittest
from unittest.mock import patch

import demo
from scripted import ScriptedAdapter, check_review, public_inputs, trusted_patch


def draft(fixture):
    return (demo.FIXTURES / fixture / demo.CASES[fixture]["draft"]).read_text(encoding="utf-8")


class Scripts(unittest.TestCase):
    def test_four_distinct_reviews_per_case_and_feedback_only_revision(self):
        for fixture, spec in demo.CASES.items():
            reviews = set()
            for variant in range(4):
                adapter = ScriptedAdapter(fixture, variant)
                inputs = dict(public=public_inputs(fixture), prompt="Example")
                self.assertEqual(set(inputs["public"]), set(demo.PUBLIC))
                code, usage = adapter.perform("draft", inputs, 10)
                self.assertEqual(code, draft(fixture))
                self.assertTrue(trusted_patch(fixture, code))
                self.assertEqual(usage["requests"], 0)
                inputs["draft"] = code
                before = copy.deepcopy(inputs)
                raw, _ = adapter.perform("review", inputs, 10)
                self.assertEqual(inputs, before)
                reviews.add(demo.encode(raw))
                filtered = check_review(fixture, code, raw)
                self.assertEqual(filtered, raw[:1] if fixture == "seek" else [])
                for feedback in (raw, filtered, []):
                    updated, _ = adapter.perform("revision", dict(inputs, feedback=feedback), 10)
                    name = spec["raw"] if feedback else spec["draft"]
                    self.assertEqual(updated, (demo.FIXTURES / fixture / name).read_text(encoding="utf-8"))
                    self.assertTrue(trusted_patch(fixture, updated))
            self.assertEqual(len(reviews), 4)

    def test_reviewer_visibility_and_candidate_allowlist(self):
        with self.assertRaises(ValueError):
            public_inputs("../seek")
        self.assertFalse(trusted_patch("seek", draft("streak")))
        self.assertFalse(trusted_patch("seek", draft("seek") + "\n"))
        with self.assertRaises(ValueError):
            check_review("seek", draft("seek") + "\n", [])
        adapter = ScriptedAdapter("seek", 0)
        inputs = dict(public=public_inputs("seek"), prompt="Example", draft=draft("seek"))
        for fields in (dict(route="S"), dict(feedback=[]), dict(draft="pass"), dict(public={})):
            with self.assertRaises(ValueError):
                adapter.perform("review", {**inputs, **fields}, 3)
        with self.assertRaises(TimeoutError):
            adapter.perform("review", inputs, 0)

    def test_preserve_order_without_exposing_diagnostics(self):
        first, other = demo.CASES["seek"]["findings"]
        last = dict(first, claim="Later matches are skipped.", args=[[0, 0], 0], expected=1)
        raw = [last, other, first]
        result = check_review("seek", draft("seek"), raw)
        self.assertEqual(result, [last, first])
        result[0]["args"][0].clear()
        self.assertEqual(raw[0]["args"][0], [0, 0])
        self.assertEqual(check_review("seek", draft("seek"), []), [])

    @patch("demo.route", side_effect=AssertionError("malformed batch reached the checker"))
    def test_validate_entire_batch_before_routing(self, route):
        good = demo.CASES["seek"]["findings"][0]
        second = dict(good, claim="Second finding.")
        for bad in (None, [], "text", good, dict(second, extra=0), dict(second, claim=" "),
                    dict(second, claim="a" * 501), dict(second, args=[[0] * 9000, 2]),
                    dict(second, args=[[2, 1], 1]), dict(second, args=[[-1], 1]),
                    dict(second, args=[[], False]), dict(second, args=[[], float("inf")]),
                    dict(second, expected=True)):
            with self.assertRaises(ValueError):
                check_review("seek", draft("seek"), [good, bad])
        for review in (None, "[]", {}, [good] * 4):
            with self.assertRaises(ValueError):
                check_review("seek", draft("seek"), review)

    def test_other_fixture_domains(self):
        for fixture, bad_args in (
            ("inventory", [[{}, [["a", 0]]], [{"a": -1}, []], [{"a": True}, []], [{}, [["a"]]]]),
            ("streak", [[["2025-01-01"], 0], [["bad"], 0], [[], 841], [[], -721], [[], True]]),
        ):
            for args in bad_args:
                with self.assertRaises(ValueError):
                    check_review(fixture, draft(fixture), [dict(demo.CASES[fixture]["findings"][0], args=args)])
