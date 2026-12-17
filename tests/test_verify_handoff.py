"""Synthetic validation examples and replay of the completed development ledger."""
import unittest
import json
from pathlib import Path

from handoff import EDIT, REVIEW, WRITE, review_prompt
from run_store import digest
from verify_handoff import verify, verify_campaign


def session(job, tool, prompt, answer, draft=None):
    row = dict(job=job, tool=tool, input_sha256=digest(prompt.encode()),
               answer_sha256=digest(answer.encode()), answer=answer, elapsed_ms=20,
               extra_limit_cents=0)
    if draft:
        row["draft_sha256"] = draft["answer_sha256"]
    return row


class HandoffAudit(unittest.TestCase):
    def setUp(self):
        self.a = session("01-draft", "codex", WRITE, EDIT)
        self.b = session("03-draft", "claude", WRITE, EDIT.replace(":6", ":5"))
        self.ra = session("02-review", "claude", review_prompt(6), REVIEW, self.a)
        self.rb = session("04-review", "codex", review_prompt(5), '{"counterexample":null}', self.b)

    def test_directions_can_start_in_either_order(self):
        partial = verify([self.b])
        self.assertEqual(partial["completed"], 1)
        self.assertEqual(partial["paired_handoffs"], 0)
        self.assertEqual(partial["remaining"], ["01-draft","02-review","04-review"])
        result = verify([self.b, self.a, self.rb, self.ra])
        self.assertEqual(result["paired_handoffs"], 2)
        self.assertEqual(result["checked"]["03-draft"]["correct"], 10)
        self.assertEqual(result["checked"]["01-draft"]["incorrect_sizes"], [6])

    def test_mismatches_use_one_based_group_sizes(self):
        for n in range(1, 11):
            row = session("01-draft", "codex", WRITE, EDIT.replace(":6", ":" + str(n)))
            actual = verify([row])["checked"]["01-draft"]
            self.assertEqual(actual["incorrect_sizes"], list(range(min(5,n)+1,max(5,n)+1)))
            self.assertEqual(actual["correct"], 10-abs(n-5))

    def test_wrong_answers_and_substitutions_fail(self):
        for rows in ([self.b, self.b], [self.rb], [dict(self.a, tool="claude")],
                     [dict(self.a, extra_limit_cents=1)], [dict(self.b, answer=EDIT)],
                     [self.b, dict(self.rb, draft_sha256=self.a["answer_sha256"])],
                     [self.b, dict(self.rb, input_sha256=self.ra["input_sha256"])],
                     [self.b, session("04-review","codex",review_prompt(5),REVIEW,self.b)]):
            with self.assertRaises(ValueError):
                verify(rows)
        with self.assertRaises(TimeoutError):
            verify([dict(self.a, elapsed_ms=60_001)])


class CompletedHandoff(unittest.TestCase):
    def ledger(self):
        path = Path(__file__).resolve().parents[1] / "docs/evidence/v04-supervised.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_four_serial_sessions(self):
        result = verify_campaign(self.ledger())
        self.assertEqual((result["completed"], result["paired_handoffs"]), (4, 2))
        self.assertEqual(result["monitored_samples"], 9)
        self.assertIsNone(result["peak_observed_used_percent"])  # readings are withheld in the public ledger
        self.assertEqual(result["total_elapsed_ms"], 12596)

    def test_reject_missing_audit_overlap_and_quota_violation(self):
        for change in ("missing", "overlap", "credit", "threshold"):
            ledger = self.ledger()
            first, second = ledger["records"][:2]
            checks = second["codex_account_checks"]
            if change == "missing":
                checks.clear()
            elif change == "overlap":
                second["started_utc"] = first["started_utc"]
            elif change == "credit":
                checks[1]["passed"] = False
            else:
                checks[1] = dict(utcSeconds=checks[1]["utcSeconds"], used=38, remaining=62,
                                 creditsUnchanged=True, permitted=True)
            with self.assertRaises(ValueError):
                verify_campaign(ledger)

    def test_full_readings_are_still_checked(self):
        ledger = self.ledger()
        for record in ledger["records"]:
            for sample in record.get("codex_account_checks", []):
                del sample["passed"]
                sample.update(used=23, remaining=77, creditsUnchanged=True, permitted=True)
        self.assertEqual(verify_campaign(ledger)["peak_observed_used_percent"], 23)
