"""Trusted-side tests only. No participants, authored solutions or fixtures."""

import json
from itertools import combinations
import unittest

from pilot.checks import cases, examples, oracle, validate


EVENTS, JOBS, CREDITS, WEIGHTS = ("pilot-001", "pilot-002", "pilot-003", "pilot-004")
BANKS = {
    EVENTS: examples.event_history,
    JOBS: examples.readiness,
    CREDITS: examples.credits,
    WEIGHTS: examples.workouts,
}


def canonical(data):
    # JSON equality distinguishes true, 1, and 1.0, unlike Python equality.
    return json.dumps(data, sort_keys=True, allow_nan=False, separators=(",", ":"))


class PrivateChecks(unittest.TestCase):
    def test_hand_worked(self):
        for task, bank in BANKS.items():
            inputs = cases(task, 33, 0)
            self.assertEqual(len(inputs), 8)
            for index, (case, expected) in enumerate(bank()):
                with self.subTest(task=task, index=index):
                    self.assertEqual(canonical(inputs[index]), canonical(case))
                    self.assertEqual(canonical(oracle(task, case)), canonical(expected))

    def test_generation_and_purity(self):
        for task in BANKS:
            with self.subTest(task=task):
                batch = cases(task, 97, 100)
                self.assertEqual(len(batch), 108)
                self.assertEqual(batch, cases(task, 97, 100))
                self.assertEqual(batch[:28], cases(task, 97, 20))
                other = cases(task, -97, 100)
                self.assertEqual(batch[:8], other[:8])
                self.assertTrue(batch[8:] != other[8:])
                for case in batch:
                    before = canonical(case)
                    self.assertIsNone(validate(task, case))
                    result = canonical(oracle(task, case))
                    self.assertEqual(canonical(case), before)
                    self.assertEqual(result, canonical(oracle(task, json.loads(before))))
                batch[0].clear()
                self.assertTrue(cases(task, 97, 0)[0])

    def test_invalid_inputs(self):
        event = dict(id="a", revision=1, tick=0, payload="", deleted=False)
        grant = dict(id="a", issue=-1, expiry=1, units=1)
        row = dict(workout="x", exercise="y", weight="1", unit="lb", reps=1)
        invalid = [
            (EVENTS, dict(sources=[], start=True, end=10)),
            (EVENTS, dict(sources=[], start=2, end=1)),
            (EVENTS, dict(sources=[[event, dict(event, tick=1)]], start=0, end=2)),
            (EVENTS, dict(sources=[[dict(event, deleted=1)]], start=0, end=2)),
            (EVENTS, dict(sources=[[dict(event, payload="\x7f")]], start=0, end=2)),
            (EVENTS, dict(sources=[[event] * 15, [event] * 16], start=0, end=2)),
            (JOBS, dict(jobs={"ü": []}, completed=[])),
            (JOBS, dict(jobs={"a": ["missing"]}, completed=[])),
            (JOBS, dict(jobs={"a": ["a"] * 13}, completed=[])),
            (JOBS, dict(jobs={"a": []}, completed=["a", "a"])),
            (CREDITS, dict(grants=[grant], requests=[dict(id="a", tick=0, units=1)], T=0)),
            (CREDITS, dict(grants=[dict(grant, issue=1)], requests=[], T=0)),
            (CREDITS, dict(grants=[dict(grant, units=31)], requests=[], T=0)),
            (CREDITS, dict(grants=[], requests=[], T=-101)),
            (WEIGHTS, dict(sets=[dict(row, reps=1.0)], display="kg")),
            (WEIGHTS, dict(sets=[row], display="lbs")),
        ]
        for weight in ["0", "00.00", "1.", ".1", "1e3", "1.000000000", "000001", "１"]:
            invalid.append((WEIGHTS, dict(sets=[dict(row, weight=weight)], display="kg")))
        for task in BANKS:
            invalid.extend([(task, None), (task, {}), (task, dict(cases(task, 0, 0)[0], extra=1))])
        for index, (task, case) in enumerate(invalid):
            with self.subTest(task=task, index=index):
                self.assertRaises(ValueError, validate, task, case)
                self.assertRaises(ValueError, oracle, task, case)
        self.assertRaises(ValueError, cases, "unknown", 0, 1)
        self.assertRaises(ValueError, cases, JOBS, 0, -1)
        self.assertRaises(ValueError, cases, JOBS, False, 1)

    def test_event_partition_and_permutation(self):
        for case in cases(EVENTS, 291, 100):
            rows = oracle(EVENTS, case)
            merged = [event for source in case["sources"] for event in source]
            self.assertEqual(rows, oracle(EVENTS, dict(case, sources=[merged[::-1]])))
            midpoint = (case["start"] + case["end"]) // 2
            left = oracle(EVENTS, dict(case, end=midpoint))
            right = oracle(EVENTS, dict(case, start=midpoint))
            self.assertEqual(rows, left + right)
            self.assertEqual(len(rows), len({event["id"] for event in rows}))

    def test_earliest_rounds_by_subset_search(self):
        # Compare bounded feasibility with exhaustive schedules, permitting
        # arbitrary nonempty subsets of currently runnable jobs at each step.
        for case in cases(JOBS, 321, 150):
            jobs = case["jobs"]
            complete = frozenset(case["completed"])
            states = {complete}
            reached = set(complete)
            waves = []
            while states:
                successors = set()
                for done in states:
                    ready = [job for job in jobs.keys() - done if set(jobs[job]) <= done]
                    for size in range(1, len(ready) + 1):
                        successors.update(done.union(subset) for subset in combinations(ready, size))
                new = set().union(*successors) - reached
                if not new:
                    break
                waves.append(sorted(new))
                reached.update(new)
                states = successors
            expected = dict(waves=waves, unresolved=sorted(jobs.keys() - reached))
            self.assertEqual(oracle(JOBS, case), expected)

    def test_credit_rejection_and_permutation(self):
        for case in cases(CREDITS, 553, 100):
            result = oracle(CREDITS, case)
            reversed_case = dict(case, grants=case["grants"][::-1], requests=case["requests"][::-1])
            self.assertEqual(result, oracle(CREDITS, reversed_case))
            accepted = [d for d in result["decisions"] if d["accepted"]]
            ids = {d["id"] for d in accepted}
            retained = [r for r in case["requests"] if r["id"] in ids]
            self.assertEqual(oracle(CREDITS, dict(case, requests=retained)),
                             dict(result, decisions=accepted))
            active = {g["id"]: g["units"] for g in case["grants"]
                      if g["issue"] <= case["T"] < g["expiry"]}
            for name, balance in result["balances"].items():
                self.assertTrue(0 < balance <= active[name])

    def test_workout_split_and_permutation(self):
        for case in cases(WEIGHTS, 997, 100):
            result = oracle(WEIGHTS, case)
            sets = case["sets"][::-1]
            for index, row in enumerate(sets):
                if len(sets) < 30 and row["reps"] > 1:
                    sets[index] = dict(row, reps=row["reps"] - 1)
                    sets.append(dict(row, reps=1))
                    break
            self.assertEqual(result, oracle(WEIGHTS, dict(case, sets=sets)))
            groups = sorted({(s["workout"], s["exercise"]) for s in case["sets"]})
            self.assertEqual(groups, [(r["workout"], r["exercise"]) for r in result])
            for row in result:
                self.assertRegex(row["total"], r"^(0|[1-9][0-9]*)\.[0-9]{2}$")


if __name__ == "__main__":
    unittest.main()
