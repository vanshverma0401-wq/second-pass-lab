import unittest
from copy import deepcopy

from statement import solve


class StatementTests(unittest.TestCase):
    def test_issue_and_expiry(self):
        case = {
            "grants": [
                {"id": "long", "issue": 2, "expiry": 9, "units": 4},
                {"id": "short", "issue": 0, "expiry": 5, "units": 3},
            ],
            "requests": [
                {"id": "later", "tick": 8, "units": 1},
                {"id": "draw", "tick": 2, "units": 5},
                {"id": "early", "tick": -1, "units": 2},
            ],
            "T": 5,
        }
        original = deepcopy(case)
        expected = {
            "decisions": [{"id": "early", "accepted": False}, {"id": "draw", "accepted": True}],
            "balances": {"long": 2},
        }
        self.assertEqual(solve(case), expected)
        self.assertEqual(case, original)

    def test_same_tick_requests(self):
        case = {
            "grants": [{"id": "g", "issue": 1, "expiry": 4, "units": 3}],
            "requests": [{"id": "b", "tick": 2, "units": 1}, {"id": "a", "tick": 2, "units": 3}],
            "T": 2,
        }
        expected = {
            "decisions": [{"id": "a", "accepted": True}, {"id": "b", "accepted": False}],
            "balances": {},
        }
        self.assertEqual(solve(case), expected)

    def test_empty(self):
        case = {"grants": [], "requests": [], "T": 0}
        self.assertEqual(solve(case), {"decisions": [], "balances": {}})


if __name__ == "__main__":
    unittest.main()
