"""Synthetic dispatch repair task. Only TITLE, BRIEF, BASE and VISIBLE are public."""

from itertools import product


TITLE = "Dispatch bundled jobs across shared depots"

BRIEF = """Repair core.py, rules.py and solution.py. The entry point solution.solve(case)
must return the exact global optimum and describe alternatives. Inputs are valid
JSON objects with exactly these fields. Every number is an integer (no booleans).
All bounds are inclusive and all indices are zero-based.

* setup is a list of 1..5 depot opening fees in 0..20.
* slots lists the depot index for each of m=1..5 slots. Depots may repeat.
* jobs lists 1..5 rows [tier, bundle, bids] in job order. tier is 0..2 and
  bundle is 0..5. bids lists 0..m triples [slot, cost, risk] in arbitrary order,
  with distinct slot indices per job and cost and risk each in 0..20.
* exclude lists distinct unordered pairs of different slot indices, each written
  as a two-element list in either orientation.
* budget is in 0..200.

Skip each job or assign one of its bids. A slot can serve at most one job.
No two used slots may be an excluded pair. Jobs sharing a positive bundle
must be assigned together or skipped together, even across tiers. Bundle 0
imposes no link. Charge each chosen bid's cost and each used depot's opening
fee once. Total spend must not exceed budget. Skipping all jobs is feasible.

Rank complete plans by these criteria in order, moving on only for exact ties.
1. Maximize lexicographically the counts of assigned jobs at tiers [2, 1, 0].
2. Each assigned job's adjusted risk is its bid risk plus the number of OTHER
   assigned jobs using the same depot. Minimize lexicographically the list of
   all adjusted risks sorted descending, ignoring skipped jobs.
3. Minimize spend.

Return exactly {"counts": the three counts, "risks": the sorted adjusted risks,
"spend": total spend, "ways": number of distinct plans tied through step 3,
"pick": lexicographically smallest tied plan, "masks": one integer per job}.
A plan is a list in input job order of chosen slot indices, using m for a skip.
For job i, masks[i] is the bitwise OR of (1 << plan[i]) across ALL tied plans.
A skip therefore contributes bit m. All output numbers are integers."""


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid integer")


def _rows(value, low, high):
    if type(value) is not list or not low <= len(value) <= high:
        raise ValueError("invalid list")
    return value


def validate(case):
    if type(case) is not dict or set(case) != {"setup", "slots", "jobs", "exclude", "budget"}:
        raise ValueError("invalid fields")
    _integer(case["budget"], 0, 200)
    fees = _rows(case["setup"], 1, 5)
    for fee in fees:
        _integer(fee, 0, 20)
    slots = _rows(case["slots"], 1, 5)
    m = len(slots)
    for depot in slots:
        _integer(depot, 0, len(fees) - 1)
    for job in _rows(case["jobs"], 1, 5):
        tier, bundle, bids = _rows(job, 3, 3)
        _integer(tier, 0, 2)
        _integer(bundle, 0, 5)
        seen = set()
        for bid in _rows(bids, 0, m):
            slot, cost, risk = _rows(bid, 3, 3)
            _integer(slot, 0, m - 1)
            _integer(cost, 0, 20)
            _integer(risk, 0, 20)
            if slot in seen:
                raise ValueError("duplicate bid slot")
            seen.add(slot)
    pairs = set()
    for pair in _rows(case["exclude"], 0, m * (m - 1) // 2):
        a, b = _rows(pair, 2, 2)
        _integer(a, 0, m - 1)
        _integer(b, 0, m - 1)
        key = frozenset((a, b))
        if a == b or key in pairs:
            raise ValueError("invalid exclusion")
        pairs.add(key)


def oracle(case):
    """Score full Cartesian products directly, without incremental search state."""
    validate(case)
    jobs, slots = case["jobs"], case["slots"]
    groups = [[i for i, job in enumerate(jobs) if job[1] == b] for b in range(1, 6)]
    optimum = None
    winners = []
    for row in product(*([None, *job[2]] for job in jobs)):
        assigned = {i for i, bid in enumerate(row) if bid is not None}
        used = {row[i][0] for i in assigned}
        if len(used) != len(assigned) or any(a in used and b in used for a, b in case["exclude"]):
            continue
        if any(0 < len(assigned.intersection(group)) < len(group) for group in groups):
            continue
        depots = [slots[s] for s in used]
        cost = sum(row[i][1] for i in assigned) + sum(case["setup"][d] for d in set(depots))
        if cost > case["budget"]:
            continue
        counts = [sum(jobs[i][0] == t for i in assigned) for t in (2, 1, 0)]
        risks = [row[i][2] + depots.count(slots[row[i][0]]) - 1 for i in assigned]
        key = (counts, sorted((-r for r in risks)), -cost)
        if optimum is None or key > optimum:
            optimum, winners = key, []
        if key == optimum:
            winners.append([len(slots) if bid is None else bid[0] for bid in row])
    return dict(counts=optimum[0], risks=[-r for r in optimum[1]], spend=-optimum[2],
                ways=len(winners), pick=min(winners),
                masks=[sum(1 << slot for slot in set(column)) for column in zip(*winners)])


def draw(rng):
    n, m = rng.randint(2, 5), rng.randint(2, 5)
    depots = rng.randint(1, m)
    width = rng.choice((0, 1, 5, 20))
    setup = [rng.randint(0, width) for _ in range(depots)]
    slots = [rng.randrange(depots) for _ in range(m)]
    jobs = []
    for _ in range(n):
        size = rng.randint(0 if rng.randrange(5) == 0 else 1, m)
        bids = [[s, rng.randint(0, width), rng.randint(0, width)] for s in rng.sample(range(m), size)]
        jobs.append([rng.randrange(3), rng.choice((0, 0, 0, 1, 1, 2, 5)), bids])
    exclude = [rng.sample([a, b], 2) for a in range(m) for b in range(a) if rng.randrange(6) == 0]
    return dict(setup=setup, slots=slots, jobs=jobs, exclude=exclude,
                budget=rng.randint(0, (n + depots) * width))


def _case(setup, slots, jobs, budget, exclude=None):
    return dict(setup=setup, slots=slots, jobs=jobs, budget=budget, exclude=exclude or [])


def _answer(counts, risks, spend, ways, pick, masks):
    return dict(counts=counts, risks=risks, spend=spend, ways=ways, pick=pick, masks=masks)


VISIBLE = [
    (_case([2, 1], [1, 0], [[1, 0, [[0, 1, 3]]], [2, 0, [[1, 2, 1]]]], 6),
     _answer([1, 1, 0], [3, 1], 6, 1, [0, 1], [1, 2])),
    (_case([4], [0], [[0, 0, [[0, 0, 0]]]], 3),
     _answer([0, 0, 0], [], 0, 1, [1], [2])),
    (_case([1, 1], [0, 1], [[2, 3, [[0, 2, 4], [1, 2, 4]]]], 5),
     _answer([1, 0, 0], [4], 3, 2, [0], [3])),
]


REGRESSION = [
    # Move the first job so that the second can use its only bid.
    (_case([2, 1], [0, 1], [[2, 0, [[0, 0, 0], [1, 3, 2]]], [1, 0, [[0, 1, 4]]]], 7),
     _answer([1, 1, 0], [4, 2], 7, 1, [1, 0], [2, 1])),
    # The pair of excluded slots breaks the entire bundle.
    (_case([0], [0, 0], [[2, 4, [[0, 0, 1]]], [1, 0, [[0, 0, 2]]], [0, 4, [[1, 0, 1]]]],
           0, [[1, 0]]),
     _answer([0, 1, 0], [2], 0, 1, [2, 0, 2], [4, 1, 4])),
    # Any two jobs share the opening fee and fill the budget.
    (_case([5], [0, 0, 0], [[0, 0, [[0, 1, 0]]], [0, 0, [[1, 1, 0]]], [0, 0, [[2, 1, 0]]]], 7),
     _answer([0, 0, 2], [1, 1], 7, 3, [0, 1, 3], [9, 10, 12])),
    # The second-worst risk decides between the two perfect matchings.
    (_case([0, 0, 0], [0, 1, 2], [[1, 0, [[0, 0, 7], [1, 2, 7]]],
          [1, 0, [[1, 0, 6], [2, 2, 5]]], [1, 0, [[2, 0, 0], [0, 2, 5]]]], 10),
     _answer([0, 3, 0], [7, 5, 5], 6, 1, [1, 2, 0], [2, 4, 1])),
    # Opening the second depot lowers the first job's risk.
    (_case([1, 3], [0, 0, 1], [[1, 0, [[0, 0, 5]]], [0, 0, [[1, 0, 0], [2, 0, 3]]]], 4),
     _answer([0, 1, 1], [5, 3], 4, 1, [0, 2], [1, 4])),
    # One tier-2 assignment displaces both lower tiers.
    (_case([0], [0, 0, 0], [[0, 0, [[0, 0, 0]]], [1, 0, [[1, 0, 0]]], [2, 0, [[2, 0, 8]]]],
           0, [[2, 1], [0, 2]]),
     _answer([1, 0, 0], [8], 0, 1, [3, 3, 2], [8, 8, 4])),
    # The third slot is absent from all minimum-spend matchings.
    (_case([0, 0, 1], [0, 1, 2], [[2, 0, [[2, 0, 1], [1, 0, 1], [0, 0, 1]]],
          [2, 0, [[0, 0, 0], [1, 0, 0]]]], 1),
     _answer([2, 0, 0], [1, 0], 0, 2, [0, 1], [3, 3])),
    # The nonadjacent bundle and two independent jobs tie. Job 1 has no bid.
    (_case([20], [0, 0, 0, 0, 0], [[1, 2, [[4, 20, 20]]], [2, 0, []], [0, 0, [[2, 20, 0]]],
          [1, 0, [[3, 20, 20]]], [0, 2, [[1, 20, 0]]]], 100, [[4, 3], [1, 2]]),
     _answer([0, 1, 1], [21, 1], 60, 2, [4, 5, 5, 5, 1], [48, 32, 36, 40, 34])),
]


REFERENCE = {
    "core.py": '''def plans(case):
    jobs = case["jobs"]
    slots = case["slots"]
    m = len(slots)
    block = [1 << s for s in range(m)]
    for a, b in case["exclude"]:
        block[a] |= 1 << b
        block[b] |= 1 << a

    def extend(path, blocked, opened, bundles, spent):
        if len(path) == len(jobs):
            yield path, spent
            return
        tier, group, bids = jobs[len(path)]
        key = group
        state = bundles.get(key)
        if state is not True:
            links = {**bundles, key: False} if group else bundles
            yield from extend(path + [(m, 0)], blocked, opened, links, spent)
        if state is False:
            return
        links = {**bundles, key: True} if group else bundles
        for s, price, risk in bids:
            if blocked & (1 << s):
                continue
            d = slots[s]
            fee = 0 if d in opened else case["setup"][d]
            total = spent + price + fee
            if total <= case["budget"]:
                yield from extend(path + [(s, risk)], blocked | block[s],
                                  opened | {d}, links, total)

    yield from extend([], 0, set(), {}, 0)
''',
    "rules.py": '''def score(case, path, spent):
    slots = case["slots"]
    counts = [0, 0, 0]
    loads = [0] * len(case["setup"])
    active = []
    for (tier, group, bids), (s, risk) in zip(case["jobs"], path):
        if s < len(slots):
            counts[2 - tier] += 1
            loads[slots[s]] += 1
            active.append((slots[s], risk))
    risks = sorted((risk + loads[d] - 1 for d, risk in active), reverse=True)
    rank = ([-c for c in counts], risks, spent)
    return rank, counts, risks
''',
    "solution.py": '''from core import plans
from rules import score


def solve(case):
    best = result = None
    for path, spent in plans(case):
        rank, counts, risks = score(case, path, spent)
        if best is not None and rank > best:
            continue
        pick = [s for s, risk in path]
        if best is None or rank < best:
            best = rank
            result = dict(counts=counts, risks=risks, spend=spent,
                          ways=0, pick=pick, masks=[0] * len(pick))
        result["ways"] += 1
        result["pick"] = min(result["pick"], pick)
        for i, s in enumerate(pick):
            result["masks"][i] |= 1 << s
    return result
''',
}


def _changed(filename, before, after):
    source = REFERENCE[filename]
    if source.count(before) != 1:
        raise ValueError("ambiguous mutation")
    return source.replace(before, after)


_FAULTS = {
    "tier_scoped_bundle": ("core.py", "key = group", "key = tier, group"),
    "directed_exclusion": ("core.py", "        block[b] |= 1 << a\n", ""),
    "per_slot_fee": ("core.py", '0 if d in opened else case["setup"][d]', 'case["setup"][d]'),
    "risk_sum_after_max": ("rules.py", ", risks, spent)", ", max(risks, default=0), sum(risks), spent)"),
    "ignore_congestion": ("rules.py", "risk + loads[d] - 1", "risk"),
    "first_tied_plan": ("solution.py", 'min(result["pick"], pick)', 'result["pick"]'),
    "omit_optional_skips": ("solution.py", '    return result',
        '''    skip = 1 << len(case["slots"])
    result["masks"] = [x & ~skip if x != skip else x for x in result["masks"]]
    return result'''),
}


MUTANTS = {
    name: {**REFERENCE, filename: _changed(filename, before, after)}
    for name, (filename, before, after) in _FAULTS.items()
}


BASE = {
    "core.py": MUTANTS["tier_scoped_bundle"]["core.py"].replace(
        '0 if d in opened else case["setup"][d]', 'case["setup"][d]'),
    "rules.py": MUTANTS["risk_sum_after_max"]["rules.py"],
    "solution.py": MUTANTS["omit_optional_skips"]["solution.py"],
}
