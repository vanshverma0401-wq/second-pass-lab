import unittest
from copy import deepcopy

from export import solve


def event(name, revision, tick, payload, deleted=False):
    return {"id": name, "revision": revision, "tick": tick, "payload": payload, "deleted": deleted}


class ExportTests(unittest.TestCase):
    def test_merge_edits_and_deletions(self):
        case = {
            "sources": [
                [event("B", 1, 7, "tent"), event("A", 2, 4, "map")],
                [event("A", 1, 5, "draft"), event("B", 2, 8, "", True), event("C", 0, 2, "rope")],
            ],
            "start": 0,
            "end": 10,
        }
        original = deepcopy(case)
        self.assertEqual(solve(case), [event("C", 0, 2, "rope"), event("A", 2, 4, "map")])
        self.assertEqual(case, original)

    def test_range_and_redelivery(self):
        case = {
            "sources": [
                [event("x", 1, -3, "a"), event("y", 1, 0, "b")],
                [event("x", 1, -3, "a"), event("z", 1, -4, "c")],
            ],
            "start": -3,
            "end": 0,
        }
        self.assertEqual(solve(case), [event("x", 1, -3, "a")])

    def test_empty(self):
        self.assertEqual(solve({"sources": [], "start": 0, "end": 0}), [])


if __name__ == "__main__":
    unittest.main()
