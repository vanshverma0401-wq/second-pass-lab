"""Public historical utility fixes. The guest receives the complete original module."""

REPO = "mahmoud/boltons"

CASES = [
    {
        "name": "ordered-window",
        "commit": "609cabe932a1ea1423b24568644945abb1b8bb84",
        "files": {"lib.py": "boltons/setutils.py"},
        "focus": ["IndexedSet"],
        "adapter": """from lib import IndexedSet

def solve(case):
    items = IndexedSet(case["values"])
    items.discard(case["exclude"])
    return list(items[case["start"]:case["stop"]:case["step"]])
""",
        "brief": (
            'Input is a JSON object with values (an array of 0 to 40 integers), exclude '
            '(an integer), start and stop (integer bounds from -40 to 40 or null), and '
            'step (an integer from 1 to 5). Values and exclude are in [-1000, 1000]. '
            'Keep the first occurrence of each value in input order and remove the excluded '
            'value if present. Return an integer array equal to the Python list slice '
            '[start:stop:step] of the remaining sequence. Bounds are zero-based, the stop '
            'is exclusive, negative bounds count from the end, null means an omitted bound, '
            'and bounds outside the sequence are clipped.'
        ),
        "visible": [
            [{"values": [7, 2, 7, 3, 8, 4], "exclude": 9, "start": 1, "stop": 5, "step": 2}, [2, 8]],
            [{"values": [4, 9, 1, 8], "exclude": 1, "start": None, "stop": None, "step": 1}, [4, 9, 8]],
        ],
        "hidden": [
            [{"values": [9, 2, 6, 1, 0, 7, 5, 4, 3], "exclude": 6, "start": 1, "stop": 4, "step": 1}, [2, 1, 0]],
            [{"values": [11, 22, 33, 44, 55, 66, 77, 88], "exclude": 11, "start": -3, "stop": None, "step": 1}, [66, 77, 88]],
        ],
        "evidence": "tests/test_setutils.py::test_iset_slice_after_removal and test_iset_slice_agreement",
    },
    {
        "name": "progression",
        "commit": "3e9983db7b59578add73c01cd31fa7ecd8da2e04",
        "files": {"lib.py": "boltons/iterutils.py"},
        "focus": ["xfrange", "frange"],
        "adapter": """from itertools import islice
from lib import xfrange

def solve(case):
    seq = xfrange(case["start"], case["stop"], case["step"])
    return list(islice(seq, 80))
""",
        "brief": (
            'Input is a JSON object with numeric fields start, stop and step. Each is a '
            'multiple of 0.25 in [-10, 10]. Step is nonzero and points toward stop when '
            'the endpoints differ. Return an array of floats starting at start and adding '
            'step repeatedly. Include only values strictly below stop for positive steps '
            'or strictly above stop for negative steps. Equal endpoints give an empty array. '
            'There are at most 80 terms.'
        ),
        "visible": [
            [{"start": -2, "stop": 0.5, "step": 0.75}, [-2.0, -1.25, -0.5, 0.25]],
            [{"start": 3, "stop": 3, "step": 2}, []],
        ],
        "hidden": [
            [{"start": 2.5, "stop": -1, "step": -1}, [2.5, 1.5, 0.5, -0.5]],
            [{"start": 0, "stop": -1, "step": -0.25}, [0.0, -0.25, -0.5, -0.75]],
        ],
        "evidence": "tests/test_iterutils.py::test_xfrange_descending and test_xfrange_matches_frange",
    },
    {
        "name": "snapshot-match",
        "commit": "c463d1633a075c398d6ffad7d8653064a615b696",
        "files": {"lib.py": "boltons/dictutils.py"},
        "focus": ["OrderedMultiDict"],
        "adapter": """from lib import OrderedMultiDict

def solve(case):
    return OrderedMultiDict(case["entries"]) == case["snapshot"]
""",
        "brief": (
            'Input is a JSON object with entries (an array of 0 to 25 [key, value] pairs) '
            'and snapshot (an object with 0 to 25 key-value pairs). Keys are strings of 1 '
            'to 12 lowercase ASCII letters and values are integers in [-100, 100]. '
            'Process entries in order, retaining the most recent value per key. Return '
            'a boolean indicating whether the resulting mapping equals snapshot. Mapping '
            'equality requires identical key sets and identical integer values for each '
            'key, regardless of key order.'
        ),
        "visible": [
            [{"entries": [["a", 4], ["b", -3], ["a", 1]], "snapshot": {"b": -3, "a": 1}}, True],
            [{"entries": [["x", 2]], "snapshot": {"y": 2}}, False],
        ],
        "hidden": [
            [{"entries": [["key", 0]], "snapshot": {"key": -1}}, False],
            [{"entries": [["k", 6], ["k", 7], ["m", 8]], "snapshot": {"k": 6, "m": 8}}, False],
        ],
        "evidence": "tests/test_dictutils.py::test_eq_with_dict and the OrderedMultiDict class docstring on most recent values",
    },
    {
        "name": "ordered-merge",
        "commit": "a180020c760b532e8889f161d97d05647adfee8c",
        "files": {"lib.py": "boltons/setutils.py"},
        "focus": ["IndexedSet"],
        "adapter": """from lib import IndexedSet

def solve(case):
    items = IndexedSet(case["initial"])
    items.update(*case["batches"])
    return list(items)
""",
        "brief": (
            'Input is a JSON object with initial (an array of integers) and batches '
            '(an array of 0 to 8 arrays of integers). Each integer array has 0 to 20 '
            'elements in [-100, 100]. Read initial followed by the batches in the given '
            'order, scanning each array from left to right. Return one array containing '
            'each distinct integer exactly once in order of first occurrence.'
        ),
        "visible": [
            [{"initial": [5, 5, 1], "batches": [[3, 5, 7, 7]]}, [5, 1, 3, 7]],
            [{"initial": [0, -5, 0], "batches": []}, [0, -5]],
        ],
        "hidden": [
            [{"initial": [9], "batches": [[3, 9], [1, 3]]}, [9, 3, 1]],
            [{"initial": [], "batches": [[], [2, -1], [2, 0]]}, [2, -1, 0]],
        ],
        "evidence": "tests/test_setutils.py::test_indexed_set_update_multiple_iterables",
    },
]
