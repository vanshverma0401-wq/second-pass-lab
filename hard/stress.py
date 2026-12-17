"""Post-hoc contract probes. Keep separate from admission and scored cases."""

from itertools import product
from random import Random


def _calendarflow(rng):
    # Competing protections, fallback eligibility and a release at an age boundary.
    for release, patience, finish, n in product((1, 2, 3, 6), (1, 2, 3, 12), (2, 3, 6, 30), (2, 5)):
        rows = [
            [0, "book", "ZZZZ", 3, 1, release, [[n - 1, 0, 1]]],
            [0, "book", "X", 3, 1, 3, [[0, 1, 0]]],
            [0, "book", "AB", 2, patience, 12, [[n, 1, 0], [0, 0, 1]]],
            [0, "book", "A", 2, 12, 4, [[n, 2, 0], [0, n, 1]]],
            [2, "book", "B", 1, 2, 1, [[1, 0, 0]]],
            [2, "book", "BA", 1, 1, 1, [[0, 1, 0]]],
            [2, "cancel", "D"], [2, "book", "D", 3, 1, 2, [[1, 0, 0]]],
            [2, "cancel", "D"], [0, "cancel", "B"],
        ]
        if finish == 30:
            for i in range(20):
                rows.append([3 + i, "book", "C" + chr(65 + i), i % 4, 1 + i % 12,
                             12, [[n, n, 1], [1, i % n, 0]]])
            rows.extend([[6, "cancel", "AB"], [20, "cancel", "CM"]])
        rng.shuffle(rows)
        yield dict(capacity=[n, n, 1], until=finish, events=rows)


def _matching(rng):
    # Eight full matrices. All remaining jobs have at most three bids.
    for i in range(128):
        dense = i < 8
        slots = ([0] * 5, list(range(5)), [0, 0, 1, 1, 2], [0, 1, 0, 1, 0])[i % 4]
        fee = (0, 20, 1, 3)[(i // 2) % 4]
        jobs = []
        for j in range(5):
            size = 5 if dense else (0 if i % 9 == 0 and j == 4 else 3)
            bids = [[s, 20 if dense else rng.choice((0, 0, 1, 20)),
                     0 if dense or i % 3 == 0 else rng.choice((0, 1, 1, 20))]
                    for s in rng.sample(range(5), size)]
            link = 5 if i % 3 == 1 and j in (0, 4) else 0
            jobs.append([j % 3 if i % 2 else 2, link, bids])
        pairs = [[4, 0], [1, 3], [2, 4]][:0 if dense else i % 4]
        budget = 200 if dense else (0, fee, fee + 1, 20, 39, 40, 41, 200)[(i // 4) % 8]
        yield dict(setup=[fee] * 5, slots=slots, jobs=jobs, exclude=pairs, budget=budget)


def _parcel(rng):
    # Equal lines share the original charge. Return, reissue, then return again.
    for mass, rate, qty, extra in product((125, 250, 500, 5000), (1, 3, 5, 999),
                                          (2, 3, 4, 25), (0, 1)):
        rows = [
            [99, 9, 0, "lot", qty, mass], [1, 0, 1, "lot", qty, mass],
            [5, 4, 1, "back", 1, 2], [2, 9, 1, "send", min(50, 2 * qty + extra), rate],
            [7, 1, 2, "back", 1, 2], [8, 1, 2, "send", 2, rate],
            [9, 0, 3, "back", qty - 1 + extra, 2], [6, 0, 3, "send", qty, rate],
            [10, 0, 4, "back", 1, 2], [11, 0, 4, "back", 50, 8],
            [12, 2, 5, "lot", 50, 5000], [12, 3, 0, "void", 0, 0],
        ]
        if qty == 25:
            for k in range(13, 59):
                rows.append([k, 0, 6 + k, "back", 1, 6] if k % 2
                            else [k, 0, 6 + k, "send", 1, rate])
        rng.shuffle(rows)
        # Equal revisions resolve by arrival even across kind changes.
        rows.insert(0, [99, 9, 99, "void", 0, 0])
        rows.append([2, 8, 0, "lot", 50, 5000])
        yield dict(events=rows)


def _transit(rng):
    # Duplicate rides, a return to the origin, a zero-fare pass and a capped shortcut.
    for ready, gap, switch, fee, wait in product((0, 9), (5, 6, 7, 8), (0, 1),
                                                (0, 1, 9, 12), (0, 3)):
        t = ready
        d = t + gap
        legs = [[0, 1, t, t + 1, 0, fee], [1, 2, t + 1, t + 2, switch, 1],
                [2, 3, d, d + 1, 0, 10], [3, 4, d + 1, d + 2, 0, 2]]
        legs += [leg.copy() for leg in legs]
        legs.extend([[1, 0, t + 1, t + 2, 0, 3], [0, 2, t + 2, d, 0, 12]])
        rng.shuffle(legs)
        yield dict(start=0, end=4, ready=t, limit=d + 2, change=[3, 0, wait, 3, 0], legs=legs)


def cases(task):
    """Return 128 fresh JSON inputs for one task without loading any run data."""
    builders = {"calendarflow": _calendarflow, "matching": _matching,
                "parcel": _parcel, "transit": _transit}
    return list(builders[task](Random(43496)))
