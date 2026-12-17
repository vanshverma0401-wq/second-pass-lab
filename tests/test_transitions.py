"""Separate scorecard pass changes from observed test regressions and repairs."""
import unittest

import analyze
import schedule


def paired_summary(*transitions):
    """Only Codex's XF arm changes from its draft in these synthetic scorecards."""
    plan = schedule.build_schedule(len(transitions))
    pairs = dict(zip(plan["task_order"], transitions))
    rows = analyze.blank(plan)
    for row in rows:
        before, after = pairs[row["task_id"]]
        row["draft_sha256"] = "a" * 64
        if row["arm"] not in ("D", "R"):
            row["review_sha256"] = "b" * 64
        changed = row["writer"] == "codex" and row["arm"] == "XF"
        row["outcome"] = after if changed else before
    return analyze.summarize(plan, rows)


class Transitions(unittest.TestCase):
    def test_operational_losses_are_not_test_regressions(self):
        result = paired_summary(("pass", "fail"), ("pass", "timeout"),
                                ("pass", "blocked"), ("pass", "invalid"), ("pass", "pass"))
        writer = result["by_writer"]["codex"]
        arm = writer["arms"]["XF"]
        self.assertEqual(arm["losses"], 1)
        self.assertEqual(arm["pass_to_nonpass"], 4)
        self.assertEqual(arm["operational_failures"], 3)
        self.assertEqual(arm["status"], {key: 1 for key in analyze.VALID})
        self.assertEqual(arm["regression_denominator"], 5)
        self.assertEqual(arm["regression_rate"], 0.2)
        self.assertEqual(arm["repair_denominator"], 0)
        self.assertIsNone(arm["repair_rate"])
        self.assertEqual(writer["X_only"], 4)
        self.assertEqual(result["primary_XF_minus_X_pp"], -40)

    def test_only_test_failing_drafts_can_be_repaired(self):
        result = paired_summary(("fail", "pass"), ("fail", "blocked"), ("fail", "fail"),
                                ("fail", "timeout"), ("invalid", "pass"), ("timeout", "pass"))
        arm = result["by_writer"]["codex"]["arms"]["XF"]
        self.assertEqual(arm["repairs"], 1)
        self.assertEqual(arm["nonpass_to_pass"], 3)
        self.assertEqual(arm["repair_denominator"], 4)
        self.assertEqual(arm["repair_rate"], 0.25)
        self.assertEqual(arm["regression_denominator"], 0)
        self.assertIsNone(arm["regression_rate"])
        self.assertEqual(result["primary_XF_minus_X_pp"], 25)

    def test_draft_is_baseline_and_zero_rates_are_defined(self):
        result = paired_summary(("pass", "fail"), ("fail", "pass"))
        arms = result["by_writer"]["claude"]["arms"]
        for name in ("repair", "regression"):
            self.assertIsNone(arms["D"][name + "_rate"])
            self.assertEqual(arms["D"][name + "_denominator"], 0)
            for route in ("R", "S", "SF", "X", "XF"):
                self.assertEqual(arms[route][name + "_rate"], 0)
                self.assertEqual(arms[route][name + "_denominator"], 1)
