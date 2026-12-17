"""Development exercise for a shared production studio. Keep scoring data private."""

TITLE = "Studio booking desk"

BRIEF = """Repair core.py, rules.py and solution.py. Implement solution.solve(case) as a
deterministic replay with no input mutation or state shared between calls.

The object has exactly three keys. "capacity" is a list of three integers 1..5
for the available cameras, lights and microphones. "until" is an integer 0..30.
"events" is a list of 0..32 rows in arbitrary order. Each row has one of two forms
    [t, "book", id, priority, patience, duration, options]
    [t, "cancel", id]
All times t are integers 0..until. An id is a string of 1..4 uppercase ASCII
letters. At most one book row exists per id. Cancel rows can repeat or refer to
unknown ids. Priority is an integer 0..3, patience and duration are integers
1..12. Options is an ordered list of one or two distinct bundles. Each bundle
is a list of three nonnegative integers in capacity order, at least one positive,
with each component at most its corresponding capacity. Bounds are inclusive.
Inputs are valid JSON values. Booleans are never integers.

Start empty. Process EVERY integer tick 0 through until inclusive in these phases.
1. Finish active bookings whose scheduled end is now, in ascending id order.
   Release each bundle and log [t, "end", id].
2. Expire waiting requests with submission time + patience equal to t, in
   ascending id order. Log [t, "expire", id]. Patience never affects active jobs.
3. Enqueue all books at t. Then apply cancels at t in original input order.
   Remove a waiting or active id, releasing any active bundle immediately, and log
   [t, "cancel", id]. Ignore absent ids without logging or affecting future books.
   Even an earlier row can cancel a same-tick book. Do not dispatch between rows.
4. Rank all waiting requests by descending priority + (age // 3), then earlier
   submission time, then earlier original row position. Age is t minus submission
   time. Scan once in rank order, starting with capacity less active usage.
   Use the first option that fits in all three remaining counts. The second option
   is eligible only at age >= 1. On success consume that bundle, remove the request
   from waiting and log [t, "start", id, zero_based_option_index, t + duration].
   It stays active until cancellation or that end time. Never switch active bundles.
   On failure the request stays waiting. If its age is at least 2, protect as much
   of its FIRST option as possible from later requests for this scan only. Subtract
   min(remaining, first option demand) separately for each resource, even if some
   demands cannot be met. Protections accumulate and reset before the next tick.

Return exactly {"log": rows, "active": ids, "waiting": ids, "free": counts}.
Rows are in execution order. After the final scan list active ids in ascending
lexicographic order and waiting ids in that tick's rank order. Free counts are
capacity less actual active usage in capacity order, ignoring all protections.
Do not run past until or clip logged end times."""


BASE = {
    "core.py": '''def timeline(events):
    by_time = {}
    for event in events:
        by_time.setdefault(event[0], []).append(event)
    return by_time


def close(t, waiting, active, log):
    for key in sorted(active):
        if active[key][0] <= t:
            del active[key]
            log.append([t, "end", key])
    for key in sorted(waiting):
        row = waiting[key]
        if row[0] + row[4] < t:
            del waiting[key]
            log.append([t, "expire", key])


def apply(t, rows, waiting, active, log):
    for row in rows:
        key = row[2]
        if row[1] == "book":
            waiting[key] = row
        elif key in active or key in waiting:
            active.pop(key, None)
            waiting.pop(key, None)
            log.append([t, "cancel", key])
''',
    "rules.py": '''def order(t, waiting):
    def rank(key):
        row = waiting[key]
        age = t - row[0]
        return (-row[3] - age // 3, row[0], key)
    return sorted(waiting, key=rank)


def available(capacity, active):
    free = capacity.copy()
    for end, bundle in active.values():
        for i, count in enumerate(bundle):
            free[i] -= count
    return free


def allocate(t, row, free):
    age = t - row[0]
    options = row[6]
    for index, bundle in enumerate(options):
        if all(a >= b for a, b in zip(free, bundle)):
            for i, count in enumerate(bundle):
                free[i] -= count
            return index
    if age >= 2:
        for i, count in enumerate(options[0]):
            if free[i] >= count:
                free[i] -= count
    return None
''',
    "solution.py": '''from core import timeline, close, apply
from rules import order, available, allocate


def solve(case):
    events = timeline(case["events"])
    waiting, active, log = {}, {}, []
    for t in range(case["until"] + 1):
        close(t, waiting, active, log)
        apply(t, events.get(t, []), waiting, active, log)
        free = available(case["capacity"], active)
        for key in order(t, waiting):
            row = waiting[key]
            index = allocate(t, row, free)
            if index is not None:
                end = t + row[5]
                active[key] = (end, row[6][index])
                del waiting[key]
                log.append([t, "start", key, index, end])
    return {"log": log, "active": sorted(active),
            "waiting": order(t, waiting), "free": free}
''',
}


REFERENCE = {
    "core.py": '''def advance(t, rows, queue, active, log):
    for key in sorted(active):
        if active[key][0] == t:
            del active[key]
            log.append([t, "end", key])
    for key in sorted(queue):
        row = queue[key]
        if row[0] + row[4] == t:
            del queue[key]
            log.append([t, "expire", key])
    for row in rows:
        if row[1] == "book":
            queue[row[2]] = row
    for row in rows:
        key = row[2]
        if row[1] == "cancel" and (key in queue or key in active):
            active.pop(key, None)
            queue.pop(key, None)
            log.append([t, "cancel", key])


def actual(capacity, active):
    return [n - sum(bundle[i] for _, bundle in active.values())
            for i, n in enumerate(capacity)]
''',
    "rules.py": '''def ranked(queue, t):
    def rank(row):
        age = t - row[0]
        return (-row[3] - age // 3, row[0])
    return sorted(queue.values(), key=rank)


def dispatch(t, queue, active, log, free):
    pending = []
    for start, _, key, priority, patience, duration, options in ranked(queue, t):
        age = t - start
        for index, bundle in enumerate(options):
            if index == 1 and age < 1:
                break
            left = [a - b for a, b in zip(free, bundle)]
            if min(left) >= 0:
                free = left
                del queue[key]
                active[key] = (t + duration, bundle)
                log.append([t, "start", key, index, t + duration])
                break
        if key in queue:
            pending.append(key)
            if age >= 2:
                free = [max(0, a - b) for a, b in zip(free, options[0])]
    return pending
''',
    "solution.py": '''from core import advance, actual
from rules import dispatch


def solve(case):
    timeline = [[] for _ in range(case["until"] + 1)]
    for row in case["events"]:
        timeline[row[0]].append(row)
    queue, active, log = {}, {}, []
    for t, rows in enumerate(timeline):
        advance(t, rows, queue, active, log)
        free = actual(case["capacity"], active)
        waiting = dispatch(t, queue, active, log, free)
    return {"log": log, "active": sorted(active), "waiting": waiting,
            "free": actual(case["capacity"], active)}
''',
}


def _fault(filename, before, after):
    source = REFERENCE[filename]
    if source.count(before) != 1:
        raise ValueError("fault requires one substitution")
    return {**REFERENCE, filename: source.replace(before, after)}


MUTANTS = {
    "late_expiry": _fault("core.py", "row[4] == t", "row[4] < t"),
    "id_tiebreak": _fault("rules.py", "age // 3, row[0])", "age // 3, row[0], row[2])"),
    "stale_priority": _fault("rules.py", "age // 3", "age // 4"),
    "immediate_fallback": _fault("rules.py", "age < 1", "age < 0"),
    "skip_partial_hold": _fault("rules.py", "max(0, a - b)", "(a - b if a >= b else a)"),
    "protect_last": _fault("rules.py", "zip(free, options[0])", "zip(free, options[-1])"),
}


def validate(case):
    def integer(value, low, high):
        return type(value) is int and low <= value <= high

    def array(value, low, high):
        return type(value) is list and low <= len(value) <= high

    if (type(case) is not dict or any(type(k) is not str for k in case)
            or set(case) != {"capacity", "until", "events"}):
        raise ValueError("case fields")
    cap, until, events = case["capacity"], case["until"], case["events"]
    if not array(cap, 3, 3) or not all(integer(n, 1, 5) for n in cap):
        raise ValueError("capacity")
    if not integer(until, 0, 30) or not array(events, 0, 32):
        raise ValueError("horizon or event count")
    seen = set()
    for row in events:
        if (not array(row, 3, 7) or not integer(row[0], 0, until)
                or type(row[1]) is not str or type(row[2]) is not str
                or not 1 <= len(row[2]) <= 4 or not all("A" <= c <= "Z" for c in row[2])):
            raise ValueError("event header")
        if row[1] == "cancel" and len(row) == 3:
            continue
        if row[1] != "book" or len(row) != 7 or row[2] in seen:
            raise ValueError("event kind, length or duplicate book")
        seen.add(row[2])
        if not (integer(row[3], 0, 3) and integer(row[4], 1, 12) and integer(row[5], 1, 12)):
            raise ValueError("priority, patience or duration")
        options = row[6]
        if not array(options, 1, 2):
            raise ValueError("option count")
        for bundle in options:
            if (not array(bundle, 3, 3) or not all(integer(n, 0, c) for n, c in zip(bundle, cap))
                    or not any(bundle)):
                raise ValueError("bundle")
        if len(options) == 2 and options[0] == options[1]:
            raise ValueError("duplicate option")


def oracle(case):
    """Maintain a resource ledger and independent due-time schedules by book row."""
    validate(case)
    free = list(case["capacity"])
    jobs = {}
    cancels = []
    for index, row in enumerate(case["events"]):
        if row[1] == "book":
            jobs[row[2]] = (index, row)
        else:
            cancels.append(row)
    ends, uses, pending = {}, {}, set()
    log = []

    def release(key):
        for i, n in enumerate(uses.pop(key)):
            free[i] += n
        del ends[key]

    for tick in range(case["until"] + 1):
        for key in sorted(jobs):
            if ends.get(key) == tick:
                release(key)
                log.append([tick, "end", key])
        for key in sorted(jobs):
            _, row = jobs[key]
            if key in pending and tick >= row[0] + row[4]:
                pending.remove(key)
                log.append([tick, "expire", key])
            if row[0] == tick:
                pending.add(key)
        for t, _, key in cancels:
            if t != tick:
                continue
            if key in uses:
                release(key)
            elif key in pending:
                pending.remove(key)
            else:
                continue
            log.append([tick, "cancel", key])

        def rank(key):
            index, row = jobs[key]
            return (row[3] + (tick - row[0]) // 3, -row[0], -index)

        held = [0, 0, 0]
        waiting = []
        while pending:
            key = max(pending, key=rank)
            pending.remove(key)
            _, row = jobs[key]
            age = tick - row[0]
            for j in range(min(age + 1, len(row[6]))):
                bundle = row[6][j]
                if any(held[i] + bundle[i] > free[i] for i in range(3)):
                    continue
                uses[key] = bundle
                ends[key] = tick + row[5]
                for i in range(3):
                    free[i] -= bundle[i]
                log.append([tick, "start", key, j, ends[key]])
                break
            else:
                waiting.append(key)
                if age > 1:
                    for i, need in enumerate(row[6][0]):
                        held[i] = min(free[i], held[i] + need)
        pending.update(waiting)
    return {"log": log, "active": sorted(uses), "waiting": waiting, "free": free}


def draw(rng):
    cap = [rng.randint(1, 5) for _ in range(3)]
    until = rng.choice([rng.randint(0, 30), rng.randint(2, 9)])
    book_count = rng.randint(1, 24)
    ids = rng.sample([chr(65 + n) for n in range(26)], book_count)
    events = []

    def bundle():
        result = [rng.randrange(c + 1) for c in cap]
        if not any(result):
            result[rng.randrange(3)] = 1
        return result

    for key in ids:
        options = [bundle()]
        if rng.randrange(3):
            second = bundle()
            if second != options[0]:
                options.append(second)
        events.append([rng.randint(0, until), "book", key, rng.randrange(4),
                       rng.randint(1, 12), rng.randint(1, 12), options])
    for _ in range(rng.randint(0, 8)):
        job = rng.choice(events[:book_count])
        events.append([rng.choice([job[0], rng.randint(0, until)]), "cancel",
                       job[2] if rng.randrange(5) else "NONE"])
    rng.shuffle(events)
    return {"capacity": cap, "until": until, "events": events}


def _pair(capacity, until, events, log, active, waiting, free):
    return ({"capacity": capacity, "until": until, "events": events},
            {"log": log, "active": active, "waiting": waiting, "free": free})


VISIBLE = [
    _pair([1, 1, 1], 0, [], [], [], [], [1, 1, 1]),
    _pair([2, 1, 1], 3, [
        [0, "book", "A", 2, 1, 5, [[2, 0, 1]]],
        [1, "book", "B", 1, 3, 1, [[1, 1, 0]]],
        [2, "cancel", "A"],
    ], [[0, "start", "A", 0, 5], [2, "cancel", "A"],
        [2, "start", "B", 0, 3], [3, "end", "B"]], [], [], [2, 1, 1]),
    _pair([2, 3, 1], 1, [
        [1, "book", "P", 0, 3, 3, [[1, 1, 1]]],
        [0, "book", "S", 2, 1, 4, [[1, 2, 0], [1, 0, 0]]],
        [1, "book", "K", 3, 2, 2, [[1, 0, 1]]],
    ], [[0, "start", "S", 0, 4], [1, "start", "K", 0, 3]],
          ["K", "S"], ["P"], [0, 1, 0]),
]


REGRESSION = [
    # A cancel can precede its book in row order, but not in replay time.
    _pair([1, 1, 1], 1, [
        [0, "cancel", "B"],
        [0, "cancel", "A"],
        [1, "book", "B", 1, 2, 3, [[1, 0, 0]]],
        [0, "cancel", "A"],
        [0, "book", "A", 3, 2, 4, [[1, 0, 0]]],
    ], [[0, "cancel", "A"], [1, "start", "B", 0, 4]], ["B"], [], [0, 1, 1]),
    # End, then expire, then cancel. Each terminal transition happens only once.
    _pair([2, 1, 1], 2, [
        [0, "book", "Z", 3, 1, 2, [[1, 0, 0]]],
        [0, "book", "A", 2, 1, 2, [[1, 1, 0]]],
        [0, "book", "Y", 1, 2, 1, [[1, 0, 1]]],
        [0, "book", "B", 0, 2, 1, [[1, 0, 0]]],
        [2, "cancel", "Y"],
        [2, "cancel", "A"],
        [2, "book", "C", 0, 2, 1, [[2, 0, 0]]],
    ], [[0, "start", "Z", 0, 2], [0, "start", "A", 0, 2],
        [2, "end", "A"], [2, "end", "Z"], [2, "expire", "B"],
        [2, "expire", "Y"], [2, "start", "C", 0, 3]], ["C"], [], [0, 1, 1]),
    # Arrival time breaks an aged tie before original row position.
    _pair([1, 1, 1], 3, [
        [1, "book", "B", 1, 5, 1, [[1, 0, 0]]],
        [1, "book", "A", 1, 5, 1, [[1, 0, 0]]],
        [0, "book", "X", 3, 2, 3, [[1, 0, 0]]],
        [0, "book", "Z", 0, 6, 2, [[1, 0, 0]]],
    ], [[0, "start", "X", 0, 3], [3, "end", "X"], [3, "start", "Z", 0, 5]],
          ["Z"], ["B", "A"], [0, 1, 1]),
    # A fallback starts on an idle tick and keeps that bundle when X ends.
    _pair([1, 2, 1], 2, [
        [0, "book", "X", 3, 3, 2, [[1, 0, 0]]],
        [0, "book", "F", 1, 2, 5, [[1, 0, 0], [0, 2, 1]]],
    ], [[0, "start", "X", 0, 2], [1, "start", "F", 1, 6], [2, "end", "X"]],
          ["F"], [], [1, 0, 0]),
    # Protect the one remaining camera and one light despite the shortfall.
    _pair([2, 2, 1], 2, [
        [0, "book", "X", 3, 3, 5, [[1, 0, 1]]],
        [0, "book", "B", 2, 6, 2, [[2, 1, 0], [0, 0, 1]]],
        [2, "book", "D", 1, 3, 2, [[1, 0, 0]]],
        [2, "book", "E", 1, 3, 2, [[0, 1, 0]]],
        [2, "book", "F", 1, 3, 2, [[0, 1, 0]]],
    ], [[0, "start", "X", 0, 5], [2, "start", "E", 0, 4]],
          ["E", "X"], ["B", "D", "F"], [1, 1, 0]),
    # Two holds accumulate at tick 2. Neither can persist into tick 3.
    _pair([1, 3, 2], 3, [
        [0, "book", "X", 3, 3, 5, [[1, 0, 0]]],
        [0, "book", "Z", 2, 6, 2, [[1, 1, 0], [1, 0, 0]]],
        [0, "book", "Y", 1, 6, 2, [[1, 2, 1]]],
        [2, "book", "D", 0, 3, 2, [[0, 1, 0]]],
        [2, "book", "E", 0, 3, 2, [[0, 0, 1]]],
        [3, "cancel", "Z"],
        [3, "cancel", "Y"],
    ], [[0, "start", "X", 0, 5], [2, "start", "E", 0, 4],
        [3, "cancel", "Z"], [3, "cancel", "Y"], [3, "start", "D", 0, 5]],
          ["D", "E", "X"], [], [0, 2, 1]),
    # Dispatch only after both active cancellations and the high priority arrival.
    _pair([2, 1, 2], 1, [
        [0, "book", "B", 3, 2, 2, [[1, 0, 1]]],
        [0, "book", "A", 3, 2, 3, [[1, 0, 1]]],
        [0, "book", "C", 0, 4, 2, [[1, 1, 0]]],
        [1, "cancel", "B"],
        [1, "book", "Y", 2, 1, 3, [[2, 0, 1]]],
        [1, "cancel", "A"],
    ], [[0, "start", "B", 0, 2], [0, "start", "A", 0, 3],
        [1, "cancel", "B"], [1, "cancel", "A"], [1, "start", "Y", 0, 4]],
          ["Y"], ["C"], [0, 1, 1]),
    # Both bundles fit after the release. Patience cannot end an active booking.
    _pair([1, 1, 1], 3, [
        [0, "book", "X", 3, 1, 1, [[1, 1, 1]]],
        [0, "book", "B", 2, 2, 4, [[1, 0, 1], [0, 1, 0]]],
        [1, "book", "A", 0, 3, 2, [[0, 1, 0]]],
    ], [[0, "start", "X", 0, 1], [1, "end", "X"],
        [1, "start", "B", 0, 5], [1, "start", "A", 0, 3], [3, "end", "A"]],
          ["B"], [], [0, 1, 0]),
]
