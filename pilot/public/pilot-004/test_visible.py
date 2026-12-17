import unittest
from copy import deepcopy

from summary import solve


class SummaryTests(unittest.TestCase):
    def test_grouped_kilograms(self):
        case = {
            "sets": [
                {"workout": "B", "exercise": "row", "weight": "25", "unit": "kg", "reps": 4},
                {"workout": "A", "exercise": "row", "weight": "10", "unit": "lb", "reps": 2},
                {"workout": "A", "exercise": "row", "weight": "5.5", "unit": "kg", "reps": 2},
            ],
            "display": "kg",
        }
        original = deepcopy(case)
        expected = [
            {"workout": "A", "exercise": "row", "total": "20.07"},
            {"workout": "B", "exercise": "row", "total": "100.00"},
        ]
        self.assertEqual(solve(case), expected)
        self.assertEqual(case, original)

    def test_pounds(self):
        case = {
            "sets": [
                {"workout": "C", "exercise": "press", "weight": "10", "unit": "kg", "reps": 3},
            ],
            "display": "lb",
        }
        self.assertEqual(solve(case), [{"workout": "C", "exercise": "press", "total": "66.14"}])

    def test_empty(self):
        self.assertEqual(solve({"sets": [], "display": "kg"}), [])


if __name__ == "__main__":
    unittest.main()
