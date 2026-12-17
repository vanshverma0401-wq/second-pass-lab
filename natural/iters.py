"""Paired iterator tasks. Only the isolated guest imports the upstream modules."""

REPO = "more-itertools/more-itertools"
_FILES = {
    "pkg/__init__.py": "more_itertools/__init__.py",
    "pkg/more.py": "more_itertools/more.py",
    "pkg/recipes.py": "more_itertools/recipes.py",
}

CASES = [
    dict(
        name="residue-groups",
        commit="2b8d5cddce4ea01f88a973551cd50479cf5fa45f",
        files=_FILES.copy(),
        adapter="""from pkg import bucket

def solve(case):
    values, modulus, queries = case
    groups = bucket(values, lambda x: x % modulus)
    hits = [key in groups for key in queries]
    return [hits, [[key, list(groups[key])] for key in sorted(groups)]]
""",
        brief=(
            "Input is [values, modulus, queries]. Values is a list of up to 60 integers "
            "from -100 to 100. Modulus is an integer from 1 to 20. Queries is a list "
            "of up to 20 integers from 0 to modulus minus one. Group each value by "
            "its nonnegative remainder modulo modulus. Return [hits, groups]. Hits is "
            "a list of booleans indicating whether each queried remainder occurs, in "
            "query order. Groups contains one [remainder, members] pair for each distinct "
            "remainder in values, sorted by remainder. Preserve order and multiplicities "
            "within each list of members."
        ),
        visible=[
            [[[4, -1, 7, 3], 3, [1, 2, 1]], [[True, True, True], [[0, [3]], [1, [4, 7]], [2, [-1]]]]],
            [[[], 2, []], [[], []]],
        ],
        hidden=[
            [[[7, 11, 4], 4, [2, 3, 2]], [[False, True, False], [[0, [4]], [3, [7, 11]]]]],
            [[[], 5, [0, 4]], [[False, False], []]],
        ],
        evidence="tests/test_more.py BucketTests.test_in_does_not_add_key and test_keys_are_only_those_seen",
        focus=["bucket"],
    ),
    dict(
        name="stream-commands",
        commit="6b1907de293a655fb77881bf81948f95fd15bd7c",
        files=_FILES.copy(),
        adapter="""from pkg import seekable

def solve(case):
    data, capacity, commands = case
    stream = seekable(data, maxlen=capacity)
    answers = []
    for command in commands:
        if command == 'read':
            answers.append(next(stream, None))
        elif command == 'peek':
            answers.append(stream.peek(None))
        else:
            answers.append(bool(stream))
    return [answers, list(stream)]
""",
        brief=(
            "Input is [data, capacity, commands]. Data contains up to 50 integers "
            "from -100 to 100. Capacity is a history buffer size from 0 to 50 "
            "(integer) for the stream. Commands is a list of up to 30 strings. "
            "'read' removes and returns the first remaining element, 'peek' returns "
            "it without removing it, and 'has' returns a boolean indicating whether "
            "any items remain, without removing any. Both read and peek return null "
            "on exhaustion. Return [answers, remaining] with the replies in command "
            "order and the remaining data in original order."
        ),
        visible=[
            [[[0, 5, 9], 2, ["has", "peek", "read", "peek"]], [[True, 0, 0, 5], [5, 9]]],
            [[[3], 1, ["read", "has", "read"]], [[3, False, None], []]],
        ],
        hidden=[
            [[[1, 2, 3], 0, ["peek", "peek", "read"]], [[1, 1, 1], [2, 3]]],
            [[[0], 0, ["has", "has"]], [[True, True], [0]]],
        ],
        evidence="tests/test_more.py SeekableTest.test_maxlen_zero_peek_does_not_drop_items and test_maxlen_zero_bool_does_not_drop_items",
        focus=["seekable", "SequenceView", "consume"],
    ),
    dict(
        name="selection-rank",
        commit="1b74b56d03bbe0d7496b8431aabe41598850ec0d",
        files=_FILES.copy(),
        adapter="""from pkg import combination_index, combination_with_replacement_index

def solve(case):
    pool, chosen, reuse = case
    rank = combination_with_replacement_index if reuse else combination_index
    try:
        return rank(chosen, pool)
    except ValueError:
        return None
""",
        brief=(
            "Input is [pool, chosen, reuse]. Pool and chosen are lists of length 0 "
            "through 10 whose entries are null or integers from 0 to 20. Reuse is "
            "a boolean. Enumerate all tuples of pool indices of length len(chosen) "
            "in lexicographic order. Indices must be strictly increasing when reuse "
            "is false and nondecreasing when true. Map each tuple to its pool values. "
            "Return the zero-based integer rank of the first tuple matching chosen "
            "or null if there is none. Count all index tuples, even when their values "
            "coincide. The empty tuple has rank zero."
        ),
        visible=[
            [[[8, 3, 5], [3, 5], True], 4],
            [[[2, 7, 7], [7, 7], False], 2],
        ],
        hidden=[
            [[[2, None, 1], [None, None], True], 3],
            [[[5, 7, 9], [5, None], True], None],
            [[[4, None, 2], [None, 2], True], 4],
        ],
        evidence="tests/test_more.py CombinationWithReplacementIndexTests.test_multiplicity and test_null. Commit 1b74b56 defines rank by the first matching tuple and removes ambiguity between None values and exhaustion.",
        focus=["combination_index", "combination_with_replacement_index", "last"],
    ),
    dict(
        name="progression-slice",
        commit="a51da8244b6f9ec59ec05f81f1555f943d9506b2",
        files=_FILES.copy(),
        adapter="""from pkg import numeric_range

def solve(case):
    progression, selection = case
    return list(numeric_range(*progression)[slice(*selection)])
""",
        brief=(
            "Input is [[start, stop, step], [left, right, stride]]. Each argument "
            "is an integer from -100 to 100, except that left, right and stride can "
            "also be null. Step and any specified stride must be nonzero. Build the "
            "integer progression starting at start and adding step while strictly "
            "below stop for positive step or strictly above stop for negative step. "
            "Return the list of integers selected by the Python list slice "
            "[left:right:stride] of this progression. Null means an omitted slice "
            "argument. Use Python's negative indexing and clipping rules."
        ),
        visible=[
            [[[3, 14, 2], [1, -1, 2]], [5, 9]],
            [[[10, 1, -3], [None, None, None]], [10, 7, 4]],
        ],
        hidden=[
            [[[0, 10, 3], [None, None, -1]], [9, 6, 3, 0]],
            [[[8, -1, -2], [99, None, -2]], [0, 4, 8]],
        ],
        evidence="tests/test_more.py NumericRangeTests.test_get_item_by_slice and commit a51da82 on slicing with a negative step",
        focus=["numeric_range"],
    ),
]
