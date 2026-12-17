"""Offline checks for the four development tasks and their admission record."""
import importlib.util
import json
from pathlib import Path
from random import Random
import unittest
from unittest.mock import patch

from hard import suites
from pilot.packages import encode, sha
import pilot_wasi as wasi


DOCS = Path(__file__).resolve().parents[1] / "docs" / "hard"
TASKS = {"calendarflow", "matching", "parcel", "transit"}
PREDICTIONS_SHA256 = "78bde11adf2809e3048979fd425357f83f5843868a9731b28fab33d080a94945"
AVAILABLE = (importlib.util.find_spec("wasmtime") is not None
             and wasi.ARCHIVE.is_file() and (wasi.HOME / "python.wasm").is_file()
             and (wasi.HOME / "lib").is_dir())


class HardTasks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((DOCS / "admission.json").read_bytes())
        cls.predictions = json.loads((DOCS / "predictions.json").read_bytes())

    def test_admitted_runner_and_plan(self):
        report = self.record
        self.assertCountEqual(suites.TASKS, TASKS)
        self.assertEqual(set(report["tasks"]), TASKS)
        self.assertEqual(report["batch"], suites.BATCH)
        self.assertEqual(report["seeds"], list(suites.SEEDS))
        self.assertEqual(report["draws_per_seed_after_deduplication"], suites.TARGET)
        self.assertEqual(report["wasmtime"], wasi.RUNTIME)
        self.assertEqual(report["runtime_sha256"], wasi.WASM_SHA)
        self.assertEqual(report["guest_code_sha256"], sha(Path(wasi.__file__).read_bytes()))
        self.assertEqual(report["suites_sha256"], sha(Path(suites.__file__).read_bytes()))
        self.assertEqual(len(report["probes"]), 13)
        self.assertTrue(all(v is True for v in report["probes"].values()))

    def test_contracts_public_inputs_and_full_task_sources(self):
        contracts = json.loads((DOCS / "contracts.json").read_bytes())
        self.assertEqual(set(contracts), TASKS)
        for task in suites.TASKS:
            with self.subTest(task=task):
                m = suites.spec(task)
                record = self.record["tasks"][task]
                self.assertEqual(contracts[task], {"TITLE": m.TITLE, "BRIEF": m.BRIEF})
                # The admitted source includes the complete reference, oracle and mutants.
                self.assertEqual(record["module_sha256"], sha(Path(m.__file__).read_bytes()))
                bundle = suites.public_bundle(task)
                self.assertEqual(set(bundle), {"brief.md", "examples", "core.py", "rules.py", "solution.py"})
                self.assertEqual(bundle["examples"], m.VISIBLE)
                self.assertEqual({k: bundle[k] for k in suites.FILES}, m.BASE)
                self.assertEqual(record["public_sha256"], sha(encode(bundle)))
                self.assertEqual(record["visible"], {"base": 3})
                self.assertEqual(record["reference_mismatches"], 0)
                self.assertGreaterEqual(len(m.MUTANTS), 3)
                self.assertEqual(set(record["curated_misses"]), {"base", *m.MUTANTS})
                for misses in record["curated_misses"].values():
                    self.assertTrue(1 <= misses <= 8)
                programs = [m.REFERENCE, m.BASE, *m.MUTANTS.values()]
                self.assertEqual(len({encode(p) for p in programs}), len(programs))
                for program in programs:
                    self.assertEqual(suites.validate_patch(task, program), program)

    def test_disjoint_banks_and_hand_predictions(self):
        self.assertEqual(sha((DOCS / "predictions.json").read_bytes()), PREDICTIONS_SHA256)
        self.assertEqual(set(self.predictions), TASKS)
        for task in suites.TASKS:
            with self.subTest(task=task):
                record = self.record["tasks"][task]
                bank = suites.bank(task)
                private = len(suites.SEEDS) * suites.TARGET
                self.assertEqual({k: len(v) for k, v in bank.items()},
                                 {"visible": 3, "regression": 8, "private": private})
                self.assertEqual(record["inputs"], 8 + private)
                self.assertEqual(record["bank_sha256"], sha(encode(bank)))
                self.assertEqual(suites.bank_hash(task), record["bank_sha256"])
                self.assertEqual(len(self.predictions[task]), 2)
                seen = set()
                for group, rows in {**bank, "predictions": self.predictions[task]}.items():
                    for case, expected in rows:
                        key = encode(case)
                        self.assertNotIn(key, seen)
                        seen.add(key)
                        if group != "private":  # bank() already computes every private answer
                            actual = suites.oracle(task, case)
                            self.assertEqual(encode(actual), encode(expected))
                            self.assertEqual(encode(case), key)

    def test_reject_invalid_inputs(self):
        changes = {
            "calendarflow": [
                {"until": 31}, {"capacity": [True, 2, 2]}, {"events": [[1, "cancel", "a"]]},
                {"events": [[0, "book", "X", 1, 1, 1, [[1, 0, 0], [1, 0, 0]]]]},
                {"events": [[0, "book", "X", 1, 1, 1, [[0, 0, 0]]]]},
            ],
            "matching": [
                {"budget": 201}, {"slots": [False, 0, 1]}, {"exclude": [[1, 2], [2, 1]]},
                {"jobs": [[1, 0, [[1, 0, 0], [1, 1, 0]]]]}, {"jobs": [[1, 0, [[3, 0, 0]]]]},
            ],
            "parcel": [
                {"events": [[1, False, 0, "send", 1, 1]]}, {"events": [[1, 0, 0, "back", 1, 100]]},
                {"events": [[1, 0, 0, "void", 1, 0]]}, {"events": [[1, 0, 0, "lot", 1, 5001]]},
                {"events": [[1, 0, 0, "send", 1, 1.0]]},
            ],
            "transit": [
                {"change": [0, 0, False, 0, 0]}, {"start": 4}, {"ready": 8},
                {"legs": [[0, 1, 3, 3, 0, 0]]}, {"legs": [[0, 1, 0, 1, 4, 0]]},
            ],
        }
        for task in suites.TASKS:
            good = self.predictions[task][0][0]
            for invalid in [None, [], {}, {**good, "extra": 0}, *({**good, **d} for d in changes[task])]:
                with self.subTest(task=task, case=invalid), self.assertRaises(ValueError):
                    suites.oracle(task, invalid)

    def test_transit_generator_boundary(self):
        transit = suites.spec("transit")
        transit.validate(transit.draw(Random(43496)))

    def test_reject_drift_and_bad_patches_before_guest_execution(self):
        with patch.object(wasi, "_execute") as execute:
            for task in suites.TASKS:
                with self.subTest(task=task):
                    ref = suites.spec(task).REFERENCE
                    with patch.object(suites, "bank_hash", return_value="changed"):
                        with self.assertRaisesRegex(ValueError, "bank drift"):
                            suites.score(task, ref)
                    for invalid in [{}, {**ref, "tests.py": ""}, {**ref, "core.py": "\0"},
                                    {**ref, "core.py": "x" * 65537}, {**ref, "rules.py": []}]:
                        with self.assertRaises(ValueError):
                            suites.evaluate(task, invalid, [{}])
                    for cases in [[], [{}] * (suites.BATCH + 1)]:
                        with self.assertRaises(ValueError):
                            suites.evaluate(task, ref, cases)
            execute.assert_not_called()

    @unittest.skipUnless(AVAILABLE, "requires local Wasmtime and the pinned WASI guest")
    def test_guest_reference_on_blind_predictions_and_curated_cases(self):
        for task in suites.TASKS:
            with self.subTest(task=task):
                m = suites.spec(task)
                rows = self.predictions[task] + m.VISIBLE + m.REGRESSION
                rows = rows + rows[::-1]
                actual = suites.evaluate(task, m.REFERENCE, [case for case, _ in rows])
                self.assertEqual(encode(actual), encode([answer for _, answer in rows]))
