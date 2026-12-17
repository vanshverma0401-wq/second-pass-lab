"""Reconcile the redacted pilot release using public artifacts alone."""
from collections import Counter
import csv
import json
from pathlib import Path
import unittest

import analyze
from pilot.packages import encode, public_bundle, sha
from public_edition import frozen_sha

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/evidence"


def digest(value):
    return sha(encode(value))


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((DATA / "v05-analysis.json").read_bytes())
        cls.plan = json.loads((ROOT / "docs/pilot-plan.json").read_bytes())
        cls.ledger = json.loads((DATA / "v05-ledger.json").read_bytes())
        cls.index = {r["job_id"]: r for r in cls.ledger}
        with (DATA / "v05-scorecard.csv").open(newline="") as stream:
            cls.rows = list(csv.DictReader(stream))

    def test_counts_and_analysis(self):
        audit = self.report["audit"]
        self.assertEqual(analyze.summarize(self.plan, self.rows), self.report["paired"])
        outcomes = Counter(row["outcome"] for row in self.rows)
        self.assertEqual(outcomes, {"pass": 41, "fail": 1, "invalid": 1, "blocked": 5})
        self.assertEqual(outcomes, audit["outcomes"])
        self.assertEqual(len(self.rows), audit["candidate_records"])
        participants = [r for r in self.ledger if r["kind"] != "score"]
        self.assertEqual(Counter(r["state"] for r in participants), audit["participant_states"])
        calls = [r for r in participants if "command_start" in r]
        self.assertEqual(len(calls), audit["unique_sessions"])
        self.assertEqual(sum(r["observations"] for r in calls), audit["monitoring_samples"])
        self.assertEqual(sum(r["elapsed_ms"] for r in calls), audit["provider_elapsed_ms"])
        self.assertTrue(all(r["above_floor"] is True for r in calls))
        self.assertIs(audit["all_readings_above_floor"], True)
        for stack, tool in self.report["tools"].items():
            subset = [r for r in calls if r["stack"] == stack]
            self.assertEqual(len(subset), tool["turns"])
            self.assertEqual(sum(r["elapsed_ms"] for r in subset), tool["elapsed_ms"])
            tokens = Counter()
            for r in subset:
                tokens.update(r["usage"])
            self.assertEqual(dict(tokens), tool["tokens"])

    def test_public_fields_and_fingerprints(self):
        for name, expected in self.report["frozen"].items():
            self.assertEqual(frozen_sha((ROOT / name).read_bytes()), expected, name)  # public file, frozen hash
        self.assertEqual(sha((DATA / "v03-qualification.json").read_bytes()),
                         self.report["qualification_sha256"])
        allowed = set("""job_id position kind stack started finished state reason model version command_start
            command_end prompt_sha256 reply_sha256 candidate_sha256 filtered_sha256 delivered_sha256
            delivered_count decisions elapsed_ms cpu_ms usage billed_usd api_equivalent_usd receipt_sha256
            public_sha256 observations monitoring_sha256 above_floor claims forwarded suites""".split())
        self.assertEqual(len(self.index), 68)
        for pos, (r, job) in enumerate(zip(self.ledger, self.plan["jobs"], strict=True)):
            self.assertFalse(r.keys() - allowed)
            self.assertEqual(r["position"], pos)
            for field in ("job_id", "kind", "stack"):
                self.assertEqual(r[field], job[field])
            self.assertEqual(r["public_sha256"], digest(public_bundle(job["task_id"])))
            for k, v in r.items():
                if k.endswith("_sha256"):
                    self.assertRegex(v, r"^[0-9a-f]{64}$")
            self.assertIsNone(r["billed_usd"])
        for value in (self.report, self.ledger, self.rows):
            self.assertNotRegex(json.dumps(value), r'(/Users/|/private/|run-v05-live|session_id|thread_id|'
                                                   r'"(?:raw|gate|value|prompt|args|expected|claim|text|folder)":)')

    def test_score_links_and_replay_hashes(self):
        for task in self.plan["task_order"]:
            rows = [r for r in self.rows if r["task_id"] == task]
            details = self.index[task + "/score"]["suites"]
            unique = {}
            for row in rows:
                prefix, arm = task + "/" + row["writer"] + "/", row["arm"]
                draft = self.index[prefix + "D"]
                self.assertEqual(row["draft_sha256"], draft.get("candidate_sha256", draft["receipt_sha256"]))
                if arm[0] in "SX":
                    review = self.index[prefix + "review-" + arm[0]]
                    self.assertEqual(row["review_sha256"], review.get("reply_sha256", review["receipt_sha256"]))
                record, detail = self.index[prefix + arm], details[prefix + arm]
                self.assertEqual(row["outcome"], detail["outcome"])
                if record["state"] == "done":
                    self.assertEqual(unique.setdefault(record["candidate_sha256"], detail), detail)
                    self.assertEqual(detail["checked"], detail["totals"])
                    self.assertEqual(detail["outcome"] == "pass", not any(detail["mismatches"].values()))
                else:
                    self.assertEqual(detail, {"outcome": record["state"]})
            replay = self.report["replay"][task]
            self.assertEqual(replay["distinct"], len(unique))
            self.assertEqual(replay["checked"], sum(sum(d["checked"].values()) for d in unique.values()))
            self.assertEqual(replay["scoring_sha256"], digest(dict(rows=rows, details=details,
                                                                    distinct_patches=len(unique))))

    def test_feedback_pairs(self):
        pairs = []
        for r in self.ledger:
            if "claims" not in r:
                continue
            key = r["job_id"]
            prefix = key.replace("review-", "")
            raw, subset = self.index[prefix], self.index[prefix+"F"]
            self.assertEqual(r["claims"], raw["delivered_count"])
            self.assertEqual(r["forwarded"], r["decisions"].count("reproduced"))
            self.assertEqual(r["forwarded"], subset["delivered_count"])
            self.assertEqual(r["filtered_sha256"], subset["delivered_sha256"])
            pairs.append(dict(review=key, claims=r["claims"], forwarded=r["forwarded"],
                              feedback_changed=raw["delivered_sha256"] != subset["delivered_sha256"],
                              prompt_changed=raw["prompt_sha256"] != subset["prompt_sha256"],
                              patch_changed=raw["candidate_sha256"] != subset["candidate_sha256"]))
        self.assertEqual(pairs, self.report["feedback"])
