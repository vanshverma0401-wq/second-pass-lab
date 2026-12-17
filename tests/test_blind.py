import json
import unittest
from unittest.mock import patch

from blind import fixtures, review, live
from hard.suites import public_bundle
from pilot_live import fingerprint
from public_edition import frozen_hashes


class BlindedReview(unittest.TestCase):
    def test_design(self):
        catalog = fixtures.programs()
        self.assertEqual(len(catalog), 64)
        jobs = fixtures.agenda()["jobs"]
        self.assertEqual(len(jobs), 128)
        for i in range(0, 128, 16):
            block = jobs[i:i+16]
            expected = {(t, s, label) for t in fixtures.TASKS for s in fixtures.TOOLS
                        for label in ("control", "fault")}
            for job in block:
                r = catalog[job["sha256"]]
                self.assertEqual((i//16, i//64+1), (r["pair"], job["wave"]))
                expected.remove((r["task"], job["stack"], r["label"]))
            self.assertFalse(expected)

    def test_mask(self):
        for key, row in fixtures.programs().items():
            if row["program"] is None:  # withheld second-wave pair, fingerprint only
                self.assertEqual((row["wave"], row["fault"]), (2, None))
                continue
            message = review.prompt(row["task"], row["program"])
            data = json.loads(message.splitlines()[1])
            self.assertEqual(set(data), {"draft", "brief", "visible_input_output_pairs"})
            self.assertEqual(fingerprint(data["draft"]), key)
            self.assertEqual(len(data["visible_input_output_pairs"]), 3)
            for token in (key, row["fault"], "review-0", "7121507"):
                self.assertNotIn(token, message)

    def test_filter_and_validity(self):
        row = next(iter(fixtures.programs().values()))
        case, expected = public_bundle(row["task"])["examples"][0]
        claim = dict(claim="A value is wrong.", args=[case], expected=expected)
        score = lambda x: review.classify(row, row["program"], json.dumps(x))
        self.assertEqual(score([])["status"], "empty")
        for wrong in (None, [dict(claim, args=[{}])], [claim, claim]):
            self.assertEqual(score(wrong)["status"], "invalid")
        with patch("blind.review.evaluate", side_effect=[[expected]]*3):
            self.assertEqual(score([claim])["findings"][0]["verdict"], "passing")
        with patch("blind.review.evaluate", side_effect=[[{}], [{}], [expected]]):
            self.assertTrue(review.detected(score([claim])))
        with patch("blind.review.evaluate", side_effect=[[{}], [{}], [expected]]):
            obs = score([dict(claim, expected={})])["findings"][0]
            self.assertEqual((obs["verdict"], obs["exposes_fault"]), ("unsupported", True))
        with patch("blind.review.evaluate", side_effect=[[{}], [expected], [expected]]):
            with self.assertRaises(ValueError):
                score([claim])

    def test_signal(self):
        def pair(i, a, b, label="fault"):
            return [dict(pair=i, task="matching", label=label, stack=s,
                         status=v if v in ("empty", "invalid") else "flag",
                         findings=[] if v in ("empty", "invalid") else [
                            dict(verdict=v, exposes_fault=v=="reproduced")])
                    for s, v in zip(fixtures.TOOLS, (a,b))]
        one = pair(0, "reproduced", "empty")
        self.assertFalse(review.summarize(one)["signal"])
        self.assertTrue(review.summarize(one+pair(1, "empty", "reproduced"))["signal"])
        self.assertFalse(review.summarize(one+pair(1, "invalid", "reproduced"))["signal"])
        self.assertFalse(review.summarize(pair(1, "reproduced", "reproduced"))["signal"])
        for verdict in ("passing", "unsupported"):
            signal = review.summarize(pair(2, verdict, "empty", "control"))
            self.assertTrue(signal["signal"])
            self.assertEqual(signal["removed_claims"], 1)

    def test_admission(self):
        with frozen_hashes():  # the published sources stand in for the frozen originals
            config = live.snapshot()
        self.assertEqual(config["reserve_pct"], 45)
        self.assertEqual(config["extra_usd_cap"], 0)
        self.assertEqual(config["protocol"], "0.4")
        self.assertEqual(config["plan"], fixtures.agenda())
