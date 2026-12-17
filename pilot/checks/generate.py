"""Bounded case generators. Each takes a dedicated random.Random instance."""

from string import ascii_letters, digits


def _names(rng, count):
    # Mix case, punctuation and numeric-looking text with arbitrary identifiers.
    bank = ["A", "a", "a0", "_", "-", "2", "10", "02", "a-b", "A_B", "z" * 16]
    names = rng.sample(bank, rng.randint(0, min(count, len(bank))))
    while len(names) < count:
        name = "".join(rng.choices(ascii_letters + digits + "_-", k=rng.randint(1, 16)))
        if name not in names:
            names.append(name)
    rng.shuffle(names)
    return names


def _tick(rng):
    return rng.randint(-100, 100)


def event_history(rng):
    start, end = sorted((_tick(rng), _tick(rng)))
    if rng.randrange(10) == 0:
        end = start
    sources = [[] for _ in range(rng.randint(1, 6))]
    names = _names(rng, rng.randint(1, 12))
    ticks = [start, end, max(-100, start - 1), max(-100, end - 1), _tick(rng)]
    history = {}
    for _ in range(rng.randint(0, 30)):
        name = rng.choice(names)
        rev = rng.choice([0, 100, 9, 10]) if rng.randrange(2) else rng.randint(0, 100)
        if (name, rev) not in history:
            payload = "".join(chr(rng.randint(32, 126)) for _ in range(rng.randint(0, 32)))
            tick = rng.choice(ticks) if rng.randrange(3) else _tick(rng)
            history[name, rev] = dict(id=name, revision=rev, tick=tick,
                                      payload=payload, deleted=rng.randrange(4) == 0)
        rng.choice(sources).append(history[name, rev].copy())
    return dict(sources=sources, start=start, end=end)


def readiness(rng):
    names = _names(rng, rng.randint(1, 8))
    mode = rng.choice(["dag", "mixed", "cycle", "dense"])
    jobs = {}
    for i, name in enumerate(names):
        pool = names[:i] if mode == "dag" else names
        length = rng.randint(0, 12 if mode == "dense" else 3)
        parents = rng.choices(pool, k=length) if pool else []
        if mode == "cycle":
            parents.append(names[i - 1])
        if parents and rng.randrange(3) == 0:
            parents.extend([parents[0]] * rng.randint(0, 12 - len(parents)))
        jobs[name] = parents

    completed = rng.sample(names, rng.randint(0, len(names))) if rng.randrange(3) else []
    rng.shuffle(names)
    return dict(jobs={name: jobs[name] for name in names}, completed=completed)


def credits(rng):
    g, r = rng.randint(0, 12), rng.randint(0, 12)
    names = _names(rng, g + r)
    anchor = rng.randint(-98, 98)
    ticks = [anchor - 1, anchor, anchor + 1]
    grants, requests = [], []
    for name in names[:g]:
        if rng.randrange(3):
            issue = rng.choice([anchor - 1, anchor, -100])
            expiry = rng.choice([anchor + 1, anchor + 2, 100])
        else:
            issue, expiry = sorted(rng.sample(range(-100, 101), 2))
        ticks.extend([issue, expiry])
        grants.append(dict(id=name, issue=issue, expiry=expiry, units=rng.randint(1, 30)))
    for name in names[g:]:
        tick = rng.choice([anchor, anchor, rng.choice(ticks), _tick(rng)])
        units = rng.randint(1, 60)
        if grants and rng.randrange(2):
            units = rng.choice(grants)["units"] + rng.randrange(2)
        requests.append(dict(id=name, tick=tick, units=units))
    return dict(grants=grants, requests=requests,
                T=rng.choice([anchor, anchor + 1, rng.choice(ticks), _tick(rng), 100]))


def _weight(rng):
    if rng.randrange(3) == 0:
        return rng.choice(["0.00000001", "0.45359237", "99999.99999999", "1", "2.675"])
    whole = str(rng.randint(0, 99999)).zfill(rng.randint(1, 5))
    if rng.randrange(2):
        # At, immediately below, or immediately above a half-cent boundary.
        cents = rng.randrange(100)
        tail = rng.choice(["499999", "5", "500001"])
        return f"{whole}.{cents:02d}{tail}"
    width = rng.randint(0, 8)
    if width:
        return whole + "." + str(rng.randrange(1, 10**width)).zfill(width)
    return whole if int(whole) else "1"


def workouts(rng):
    names = _names(rng, rng.randint(1, 6))
    sets = []
    for _ in range(rng.randint(0, 30)):
        sets.append(dict(workout=rng.choice(names), exercise=rng.choice(names),
                         weight=_weight(rng), unit=rng.choice(["kg", "lb"]),
                         reps=rng.choice([1, 100, rng.randint(1, 100)])))
    return dict(sets=sets, display=rng.choice(["kg", "lb"]))
