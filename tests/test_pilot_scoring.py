"""Exercise the pilot scorer with data-only guests, independent of Wasmtime."""
import json
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import pilot_scoring as scoring
from pilot.checks import oracle
from pilot.packages import encode, hashes, modules, public_bundle, sha

TASK = "pilot-002"
PATCH = dict.fromkeys(modules(TASK), "# inert\n")


def case(n):
    return {"jobs": {str(n): [], "a": [str(n)]}, "completed": []}


class BankTests(unittest.TestCase):
    def setUp(self):
        scoring._qualified.cache_clear()
        self.addCleanup(scoring._qualified.cache_clear)

    def test_report_is_pinned_before_any_work(self):
        self.assertEqual(sha(scoring.REPORT.read_bytes()), scoring.REPORT_SHA256)
        with patch.object(scoring, "REPORT_SHA256", "bad"), \
             patch.object(scoring.isolation, "evaluate") as trusted:
            with self.assertRaisesRegex(ValueError, "report"):
                scoring.bank(TASK)
            trusted.assert_not_called()

    def test_filtering_digests_order_and_cache(self):
        visible = [case(0)]
        sample = [case(i) for i in range(1, 11)]
        draws = sample[:8] + visible + sample[8:] + [sample[0]]
        public = public_bundle(TASK)
        wire = json.dumps(sample, separators=(",", ":")).encode()
        answers = [encode(oracle(TASK, item)) for item in sample]
        record = dict(inputs=10, public_overlap=1, duplicates=1, visible={"base": 1},
                      public=hashes(public), inputs_sha256=sha(wire),
                      expected_sha256=sha(b"\n".join(answers)))
        raw = encode(dict(tasks={TASK: record}, sources={}, seeds=[17], count_per_seed=4))
        with patch.object(scoring, "REPORT_SHA256", sha(raw)), \
             patch.object(scoring, "REPORT") as report, \
             patch.object(scoring.qualify, "manifest", return_value={}), \
             patch.object(scoring.qualify, "inputs", return_value=draws), \
             patch.object(scoring.isolation, "evaluate", return_value=(1, visible)) as trusted:
            report.read_bytes.return_value = raw
            shown, regression, private = scoring.bank(TASK)
            self.assertEqual((shown, regression, private), (visible, sample[:8], sample[8:]))
            regression[0]["jobs"].clear()
            self.assertEqual(scoring.bank(TASK)[1][0], sample[0])
            trusted.assert_called_once_with(TASK, {k: public[k] for k in modules(TASK)},
                                            collect_visible=True)
            scoring._qualified.cache_clear()
            with patch.object(scoring, "oracle", return_value={}):
                with self.assertRaisesRegex(ValueError, "case bank"):
                    scoring.bank(TASK)
            # A change in key insertion order leaves canonical answers intact.
            sample[0]["jobs"] = dict(reversed(list(sample[0]["jobs"].items())))
            with self.assertRaisesRegex(ValueError, "case bank"):
                scoring.bank(TASK)


class CandidateFailure(Exception):
    pass


class CandidateTimeout(CandidateFailure):
    pass


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.cases = [[case(0), case(1)], [case(2), case(3)], [case(i) for i in range(4, 517)]]
        suites = [(rows, [encode(oracle(TASK, x)) for x in rows]) for rows in self.cases]
        self.guest = Mock(side_effect=self.correct)
        provider = SimpleNamespace(evaluate=self.guest, CandidateFailure=CandidateFailure,
                                   CandidateTimeout=CandidateTimeout)
        for scope in (patch.object(scoring, "_qualified", return_value=suites),
                      patch.dict(sys.modules, pilot_wasi=provider)):
            scope.start()
            self.addCleanup(scope.stop)

    @staticmethod
    def correct(task, files, rows):
        return [oracle(task, x) for x in rows]

    def test_forward_reverse_same_guest_then_private_batches(self):
        result = scoring.score(TASK, PATCH)
        self.assertEqual(result["outcome"], "pass")
        self.assertEqual(result["checked"], result["totals"])
        self.assertEqual(result["totals"], dict(visible=4, regression=4, private=513))
        calls = [call.args[2] for call in self.guest.call_args_list]
        first, second, private = self.cases
        self.assertEqual(calls, [first + first[::-1], second + second[::-1],
                                 private[:512], private[512:]])

    def test_disagreements_do_not_stop_scoring(self):
        def incorrect(task, files, rows):
            outputs = self.correct(task, files, rows)
            outputs[-1] = None
            return outputs

        self.guest.side_effect = incorrect
        result = scoring.score(TASK, PATCH)
        self.assertEqual(result["outcome"], "fail")
        self.assertEqual(result["checked"], result["totals"])
        self.assertEqual(result["mismatches"], dict(visible=1, regression=1, private=2))
        self.assertFalse(any(result[name] for name in scoring.SUITES))

    def test_types_and_malformed_responses(self):
        self.assertFalse(scoring._matches([1], encode([True])))
        self.assertFalse(scoring._matches([float("nan")], encode([])))
        for response in ([], None, "tiny", [{}]*5):
            self.guest.side_effect = [response]
            result = scoring.score(TASK, PATCH)
            self.assertEqual(result["outcome"], "fail")
            self.assertEqual(result["failed_suite"], "visible")
            self.assertEqual(result["checked"]["visible"], 0)

    def test_partial_counts_and_infrastructure_failures(self):
        first = self.cases[0]
        passed = self.correct(TASK, PATCH, first + first[::-1])
        for error, outcome in ((CandidateFailure(), "fail"), (CandidateTimeout(), "timeout")):
            self.guest.side_effect = [passed, error]
            result = scoring.score(TASK, PATCH)
            self.assertEqual(result["outcome"], outcome)
            self.assertTrue(result["visible"])
            self.assertFalse(result["regression"])
            self.assertEqual(result["failed_suite"], "regression")
            self.assertEqual(result["checked"], dict(visible=4, regression=0, private=0))
            self.assertEqual(sum(result["mismatches"].values()), 0)
        self.guest.side_effect = OSError("infrastructure")
        with self.assertRaises(OSError):
            scoring.score(TASK, PATCH)
