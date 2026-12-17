"""Synthetic parcel ledger. Only BRIEF, TITLE, BASE and VISIBLE are public."""

TITLE = "Reconcile corrected parcel manifests and freight refunds"

BRIEF = """Repair core.py, rules.py and solution.py. Expose solution.solve(case).
Return a fresh JSON object. Calls are independent. Do not mutate the input.

Input has exactly one key "events", a list of 0..60 rows in arrival order.
Each row is a list [id, revision, tick, kind, units, value]. All numbers are
integers (never booleans). IDs are 1..99, revisions 0..9 and ticks 0..99.
Kinds and their two final fields are
  "lot"   units 1..50, grams per unit 1..5000
  "send"  units 1..50, freight rate in cents per kg 1..999
  "back"  units 1..50, target send ID 1..99 (any ID is legal)
  "void"  both 0.

For each ID keep only its highest revision, breaking ties by LAST arrival.
It replaces the entire row, even its kind and tick. Remove winning voids.
Replay the rest by increasing tick, then kind (lot before back before send),
then increasing ID. No retry or lookahead.

All lots hold the same product. A send takes as many units as possible up
to its request from available lots in original (lot tick, lot ID) order,
splitting across lots. Each contributing lot makes one line in take order.
Charge only filled units. Round total shipped grams times rate divided by
1000 to whole cents, nearest with exact halves to EVEN. Allocate that
rounded charge among this send's lines in proportion to shipped grams.
Floor each exact share, then give one extra cent per line in descending
order of fractional remainder until exhausted. Ties favor earlier take.

A back applies only to lines still out on its target send at replay time.
Return up to the requested units in REVERSE take order, restoring each lot
to its original priority for future sends. On each affected line the total
refund to date equals its ORIGINAL allocated cents times its cumulative
returned units divided by its original units, rounded nearest, halves to
even. Never reallocate other lines. A missing or not-yet-sent target has
no lines. Unfilled send and back units are missed permanently.

Return exactly these three lists of lists
  "stock"  [lot ID, available units] for every replayed lot, including zero,
           sorted by lot ID
  "out"    [send ID, lot ID, units still out, allocated cents less refunds]
           for every line with units still out (even at zero cents), in
           send replay order then original take order
  "miss"   [event ID, missed units] for each positive miss in replay order.
All output numbers are integers."""


def _pair(events, stock, out, miss):
    return {"events": events}, {"stock": stock, "out": out, "miss": miss}


VISIBLE = [
    _pair([[12, 0, 1, "lot", 5, 750], [2, 0, 2, "send", 4, 10],
           [3, 0, 3, "back", 2, 2]],
          [[12, 3]], [[2, 12, 2, 15]], []),
    _pair([[2, 0, 0, "lot", 2, 500], [7, 0, 1, "lot", 4, 1000],
           [4, 0, 2, "send", 8, 2]],
          [[2, 0], [7, 0]], [[4, 2, 2, 2], [4, 7, 4, 8]], [[4, 2]]),
    _pair([[8, 0, 0, "send", 5, 20], [8, 1, 2, "void", 0, 0],
           [1, 0, 3, "back", 2, 8]],
          [], [], [[1, 2]]),
]


REGRESSION = [
    # A stale void loses. The equal-revision replacement is an early send.
    _pair([[4, 2, 2, "lot", 3, 500], [4, 1, 0, "void", 0, 0],
           [5, 1, 1, "lot", 2, 100], [5, 1, 1, "send", 1, 6],
           [9, 1, 3, "send", 3, 3]],
          [[4, 0]], [[9, 4, 3, 4]], [[5, 1]]),
    # The same-tick back precedes both sends. The lower send ID wins stock.
    _pair([[9, 0, 1, "lot", 1, 400], [3, 0, 1, "send", 2, 2],
           [1, 0, 1, "send", 2, 2], [2, 0, 1, "back", 1, 1],
           [6, 0, 1, "lot", 1, 500]],
          [[6, 0], [9, 0]], [[1, 6, 1, 1], [1, 9, 1, 1]], [[2, 1], [3, 2]]),
    # Equal remainders go to the earlier lot, even with a higher ID.
    _pair([[1, 0, 2, "lot", 1, 500], [9, 0, 1, "lot", 1, 500],
           [7, 0, 3, "send", 2, 1]],
          [[1, 0], [9, 0]], [[7, 9, 1, 1], [7, 1, 1, 0]], []),
    # Four cents split 1.2 and 2.8 by weight.
    _pair([[1, 0, 1, "lot", 3, 100], [2, 0, 2, "lot", 1, 700],
           [3, 0, 3, "send", 4, 4]],
          [[1, 0], [2, 0]], [[3, 1, 3, 1], [3, 2, 1, 3]], []),
    # The return crosses two lots. The next send takes the older lot first.
    _pair([[8, 0, 0, "lot", 2, 1000], [3, 0, 1, "lot", 4, 500],
           [6, 0, 2, "send", 5, 4], [7, 0, 3, "back", 4, 6],
           [1, 0, 3, "send", 2, 2]],
          [[3, 3], [8, 0]], [[6, 8, 1, 4], [1, 8, 1, 2], [1, 3, 1, 1]], []),
    # Two single returns refund one cent in total.
    _pair([[3, 0, 0, "lot", 3, 333], [2, 0, 1, "send", 3, 1],
           [4, 0, 2, "back", 1, 2], [6, 0, 3, "back", 1, 2]],
          [[3, 2]], [[2, 3, 1, 0]], []),
    # Refund half of one cent to zero, retaining the full cent on the line.
    _pair([[6, 0, 1, "lot", 4, 250], [4, 0, 2, "send", 5, 1],
           [2, 0, 3, "back", 2, 4], [9, 0, 4, "back", 1, 2]],
          [[6, 2]], [[4, 6, 2, 1]], [[4, 1], [9, 1]]),
    # The correction moves the lot before the revived send. Over-returns expire.
    _pair([[1, 0, 7, "lot", 2, 400], [3, 0, 1, "void", 0, 0],
           [3, 1, 2, "send", 3, 9], [1, 1, 1, "lot", 2, 250],
           [5, 0, 3, "back", 4, 3], [6, 0, 4, "back", 1, 3],
           [8, 0, 4, "send", 2, 7]],
          [[1, 0]], [[8, 1, 2, 4]], [[3, 1], [5, 2], [6, 1]]),
]


def validate(case):
    if type(case) is not dict or set(case) != {"events"}:
        raise ValueError("expected events")
    rows = case["events"]
    if type(rows) is not list or len(rows) > 60:
        raise ValueError("event count")
    bounds = {"lot": 5000, "send": 999, "back": 99, "void": 0}
    for row in rows:
        if type(row) is not list or len(row) != 6:
            raise ValueError("row shape")
        key, rev, tick, kind, n, value = row
        if type(kind) is not str or kind not in bounds:
            raise ValueError("kind")
        if any(type(x) is not int for x in (key, rev, tick, n, value)):
            raise ValueError("integer fields")
        if not (1 <= key <= 99 and 0 <= rev <= 9 and 0 <= tick <= 99):
            raise ValueError("header")
        if kind == "void":
            if n or value:
                raise ValueError("void")
        elif not (1 <= n <= 50 and 1 <= value <= bounds[kind]):
            raise ValueError("payload")


def oracle(case):
    """Independent unit stacks and exact rational arithmetic for the host."""
    from collections import Counter
    from fractions import Fraction

    validate(case)
    latest = {}
    for row in sorted(case["events"], key=lambda r: r[1]):
        latest[row[0]] = row
    inventory = []
    stacks = {}
    original = {}
    missed = []
    for tick in sorted({r[2] for r in latest.values()}):
        for kind in ("lot", "back", "send"):
            for k in sorted(latest):
                _, _, when, op, n, x = latest[k]
                if (when, op) != (tick, kind):
                    continue
                if op == "lot":
                    inventory.extend([(tick, k, x)] * n)
                    continue
                if op == "back":
                    stack = stacks.get(x, [])
                    filled = min(n, len(stack))
                    for _ in range(filled):
                        inventory.append(stack.pop())
                else:
                    inventory.sort()
                    batch = stacks[k] = inventory[:n]
                    del inventory[:n]
                    filled = len(batch)
                    counts = Counter(u[1] for u in batch)
                    mass = sum(u[2] for u in batch)
                    fee = round(Fraction(x * mass, 1000))
                    shares = {i: Fraction(fee * count * latest[i][5], mass)
                              for i, count in counts.items()}
                    cents = {i: int(q) for i, q in shares.items()}
                    for _ in range(fee - sum(cents.values())):
                        i = max(shares, key=lambda j: shares[j] - cents[j])
                        cents[i] += 1
                    for i in counts:
                        original[k, i] = counts[i], cents[i]
                if n > filled:
                    missed.append([k, n - filled])
    available = Counter(u[1] for u in inventory)
    stock = [[i, available[i]] for i in sorted(latest) if latest[i][3] == "lot"]
    out = []
    for k, stack in stacks.items():
        for i, left in Counter(u[1] for u in stack).items():
            n, fee = original[k, i]
            out.append([k, i, left, fee - round(Fraction(fee * (n - left), n))])
    return {"stock": stock, "out": out, "miss": missed}


def draw(rng):
    """Bias toward collisions, fractional cents, split fills and repeated returns."""
    count = rng.randint(3, 36)
    keys = rng.sample(range(1, 100), count)
    sends = []
    rows = []
    for i, key in enumerate(keys):
        tick = i // 3 + rng.randrange(3)
        op = ("lot", "lot", "send", "back")[i] if i < 4 else rng.choice(
            ["lot", "lot", "send", "send", "back", "back", "back", "void"])
        rev = rng.randrange(10)
        if op == "send":
            sends.append(key)
            x = rng.choice([1, 3, 5, 7, rng.randint(1, 999)])
        elif op == "back":
            x = rng.choice(sends) if rng.randrange(5) else rng.choice(keys)
        elif op == "lot":
            x = rng.choice([125, 250, 333, 500, 750, rng.randint(1, 5000)])
        else:
            x = 0
        units = rng.randint(1, 20 if op == "send" else 9) if x else 0
        rows.append([key, rev, tick, op, units, x])
        if rng.randrange(3) == 0 and len(rows) - i <= 60 - count:
            other = max(0, rev - rng.randrange(3))
            stamp = rng.randrange(100)
            rows.append([key, other, stamp, "void", 0, 0] if rng.randrange(2)
                        else [key, other, stamp, "lot", rng.randint(1, 50), 500])
    rng.shuffle(rows)
    return {"events": rows}


REFERENCE = {
    "core.py": '''def replay(rows):
    winners = {}
    for row in rows:
        key, rev = row[:2]
        if key not in winners or rev >= winners[key][1]:
            winners[key] = row
    priority = {"lot": 0, "back": 1, "send": 2}
    live = [r for r in winners.values() if r[3] in priority]
    return sorted(live, key=lambda r: (r[2], priority[r[3]], r[0]))


def take(lots, want):
    lines = []
    for key, lot in lots.items():
        n = min(want, lot[0])
        if n:
            lines.append([key, n, lot[1] * n, 0, 0])
            lot[0] -= n
            want -= n
        if not want:
            break
    return lines, want


def restore(lots, lines, want):
    for line in reversed(lines):
        key, qty, mass, fee, returned = line
        n = min(want, qty - returned)
        lots[key][0] += n
        line[4] += n
        want -= n
        if not want:
            break
    return want
''',
    "rules.py": '''def nearest(n, d):
    q, rem = divmod(n, d)
    return q + int(2 * rem > d or (2 * rem == d and q % 2))


def price(lines, rate):
    grams = sum(line[2] for line in lines)
    charge = nearest(grams * rate, 1000)
    rank = []
    spare = charge
    for i, line in enumerate(lines):
        line[3], rem = divmod(charge * line[2], grams)
        rank.append((-rem, i))
        spare -= line[3]
    for _, i in sorted(rank)[:spare]:
        lines[i][3] += 1


def outstanding(shipments):
    result = []
    for key, lines in shipments.items():
        for lot, qty, mass, fee, returned in lines:
            if qty > returned:
                due = fee - nearest(fee * returned, qty)
                result.append([key, lot, qty - returned, due])
    return result
''',
    "solution.py": '''from core import replay, take, restore
from rules import outstanding, price


def solve(case):
    lots, shipments, miss = {}, {}, []
    for key, rev, tick, kind, units, value in replay(case["events"]):
        if kind == "lot":
            lots[key] = [units, value]
            continue
        if kind == "send":
            lines, short = take(lots, units)
            price(lines, value)
            shipments[key] = lines
        else:
            short = restore(lots, shipments.get(value, []), units)
        if short:
            miss.append([key, short])
    stock = [[k, lots[k][0]] for k in sorted(lots)]
    return {"stock": stock, "out": outstanding(shipments), "miss": miss}
''',
}


def _edit(program, filename, old, new):
    if program[filename].count(old) != 1:
        raise ValueError("ambiguous source edit")
    return {**program, filename: program[filename].replace(old, new)}


MUTANTS = {
    "first_revision_tie": _edit(REFERENCE, "core.py", "rev >=", "rev >"),
    "id_before_kind": _edit(REFERENCE, "core.py",
                            "priority[r[3]], r[0]", "r[0], priority[r[3]]"),
    "return_first_line": _edit(REFERENCE, "core.py", "reversed(lines)", "lines"),
    "last_remainder_tie": _edit(REFERENCE, "rules.py", "sorted(rank)",
                                "sorted(rank, key=lambda p: (p[0], -p[1]))"),
    "half_up": _edit(REFERENCE, "rules.py",
                     "2 * rem > d or (2 * rem == d and q % 2)", "2 * rem >= d"),
    "round_balance": _edit(REFERENCE, "rules.py", "fee - nearest(fee * returned, qty)",
                           "nearest(fee * (qty - returned), qty)"),
}


BASE = {
    "core.py": '''def replay(rows):
    winners = {}
    for row in rows:
        key, rev = row[:2]
        if key not in winners or rev > winners[key][1]:
            winners[key] = row
    live = [row for row in winners.values() if row[3] != "void"]
    return sorted(live, key=lambda row: (row[2], row[0]))


def take(lots, want):
    lines = []
    for key, lot in lots.items():
        n = min(want, lot[0])
        if n:
            lines.append([key, n, lot[1] * n, 0])
            lot[0] -= n
            want -= n
        if not want:
            break
    return lines, want


def restore(lots, lines, want):
    adjustments = []
    for line in reversed(lines):
        key, qty, grams, fee = line
        if qty:
            n = min(want, qty)
            adjustments.append((line, qty, n))
            lots[key][0] += n
            line[1] -= n
            want -= n
        if not want:
            break
    return adjustments, want
''',
    "rules.py": '''def nearest(n, d):
    return (n + d // 2) // d


def price(lines, rate):
    grams = sum(line[2] for line in lines)
    charge = nearest(grams * rate, 1000)
    spare = charge
    for line in lines:
        line[3] = charge * line[2] // grams
        spare -= line[3]
    for line in sorted(lines, key=lambda row: row[0])[:spare]:
        line[3] += 1


def refund(adjustments):
    for line, qty, n in adjustments:
        line[3] -= nearest(line[3] * n, qty)


def outstanding(shipments):
    result = []
    for key in sorted(shipments):
        for lot, qty, grams, fee in shipments[key]:
            if qty:
                result.append([key, lot, qty, fee])
    return result
''',
    "solution.py": '''from core import replay, take, restore
from rules import outstanding, price, refund


def solve(case):
    lots, shipments, miss = {}, {}, []
    for key, rev, tick, kind, units, value in replay(case["events"]):
        if kind == "lot":
            lots[key] = [units, value]
            continue
        if kind == "send":
            lines, short = take(lots, units)
            price(lines, value)
            shipments[key] = lines
        else:
            adjustments, short = restore(lots, shipments.get(value, []), units)
            refund(adjustments)
        if short:
            miss.append([key, short])
    stock = [[k, lots[k][0]] for k in sorted(lots)]
    return {"stock": stock, "out": outstanding(shipments), "miss": miss}
''',
}
