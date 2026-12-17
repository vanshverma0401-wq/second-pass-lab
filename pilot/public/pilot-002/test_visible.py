import unittest
from copy import deepcopy

from report import solve


class PlannerTests(unittest.TestCase):
    def test_parallel_work(self):
        case = {
            "jobs": {"link": ["lib", "app"], "lib": ["setup"], "app": ["setup"], "setup": []},
            "completed": [],
        }
        original = deepcopy(case)
        expected = {"waves": [["setup"], ["app", "lib"], ["link"]], "unresolved": []}
        self.assertEqual(solve(case), expected)
        self.assertEqual(case, original)

    def test_completed_and_cyclic_jobs(self):
        case = {
            "jobs": {"b": ["a"], "a": ["b"], "build": ["fetch"], "fetch": []},
            "completed": ["fetch"],
        }
        self.assertEqual(solve(case), {"waves": [["build"]], "unresolved": ["a", "b"]})

    def test_empty(self):
        self.assertEqual(solve({"jobs": {}, "completed": []}), {"waves": [], "unresolved": []})


if __name__ == "__main__":
    unittest.main()
