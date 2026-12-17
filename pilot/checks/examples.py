"""Hand-worked input and answer pairs for private regression checks.

Builders allocate fresh objects on every call. Only inputs leave this module
through cases(). The oracle computes answers independently of these examples.
"""


def _event(name, revision, tick, payload="", deleted=False):
    return dict(id=name, revision=revision, tick=tick, payload=payload, deleted=deleted)


def event_history():
    def window(sources, start=-1, end=2):
        return dict(sources=sources, start=start, end=end)

    return [
        (window([]), []),
        (window([[], [_event("a", 1, 0)]], 0, 0), []),
        (window([[_event("end", 1, 2), _event("at", 0, -1), _event("old", 2, -2)]]),
         [_event("at", 0, -1)]),
        (window([[_event("x", 9, 0, "removed", True), _event("y", 0, 1, "", True)],
                 [_event("x", 8, 1), _event("y", 1, -1, "return")]]),
         [_event("y", 1, -1, "return")]),
        (window([[_event("a", 2, 0), _event("b", 100, -100)],
                 [_event("b", 99, 1), _event("a", 10, 2)]]), []),
        (window([[_event("a", 1, 1), _event("A", 10, 1), _event("z", 2, 0)],
                 [_event("A", 10, 1), _event("_", 0, 1), _event("A", 2, 1)]]),
         [_event("z", 2, 0), _event("A", 10, 1), _event("_", 0, 1), _event("a", 1, 1)]),
        (window([[_event("n" * 16, 100, -100, " ~" * 16), _event("-", 0, 100)]],
                -100, 100), [_event("n" * 16, 100, -100, " ~" * 16)]),
        (window([[_event("u", revision, 0) for revision in range(29, 24, -1)]
                 for _ in range(6)]), [_event("u", 29, 0)]),
    ]


def readiness():
    def plan(jobs, completed, waves, unresolved):
        return dict(jobs=jobs, completed=completed), dict(waves=waves, unresolved=unresolved)

    return [
        plan({"a": [], "b": [], "z": ["a"], "c": ["b"]}, [],
             [["a", "b"], ["c", "z"]], []),
        plan({"d": ["d"], "q": ["d"]}, ["q", "d"], [], []),
        plan({"z": ["B", "a"], "B": ["c"] * 12, "a": ["c"], "c": [], "A": []},
             [], [["A", "c"], ["B", "a"], ["z"]], []),
        plan({"D": ["C"], "b": ["C"], "C": ["b", "a"], "a": [], "d": ["a"]},
             [], [["a"], ["d"]], ["C", "D", "b"]),
        plan({"a": ["a"], "e": ["a", "b"], "b": ["b"]}, [], [], ["a", "b", "e"]),
        plan({"a": ["b"], "b": ["a"], "c": ["b", "c"], "d": ["a", "c"]},
             ["c", "b"], [["a"], ["d"]], []),
        plan({"8": ["7"], "7": ["6"], "6": ["5"], "5": ["4"], "4": ["3"],
              "3": ["2"], "2": ["1"], "1": []}, [],
             [["1"], ["2"], ["3"], ["4"], ["5"], ["6"], ["7"], ["8"]], []),
        plan({name: [] for name in ("a", "Z", "z", "0", "-", "a0", "A", "_")},
             [], [["-", "0", "A", "Z", "_", "a", "a0", "z"]], []),
    ]


def _grant(name, issue, expiry, units):
    return dict(id=name, issue=issue, expiry=expiry, units=units)


def _request(name, tick, units):
    return dict(id=name, tick=tick, units=units)


def credits():
    def statement(grants, requests, through, decisions, balances):
        return (dict(grants=grants, requests=requests, T=through),
                dict(decisions=[dict(id=name, accepted=ok) for name, ok in decisions],
                     balances=balances))

    return [
        statement([], [], -100, [], {}),
        statement([], [_request("r", 0, 1), _request("a", 1, 1)], 0, [("r", False)], {}),
        statement([_grant("g", 0, 3, 2), _grant("f", 1, 3, 30), _grant("e", -1, 0, 30)],
                  [_request("r", 0, 1), _request("s", -1, 30)], 0,
                  [("s", True), ("r", True)], {"g": 1}),
        statement([_grant("A", -100, 0, 2), _grant("a", 0, 100, 1)],
                  [_request("b", 0, 2), _request("c", -1, 1)], 0,
                  [("c", True), ("b", False)], {"a": 1}),
        statement([_grant("x", -5, 1, 3), _grant("y", -5, 3, 5)],
                  [_request("late", 1, 3), _request("early", -4, 4)], 2,
                  [("early", True), ("late", True)], {"y": 1}),
        statement([_grant("g", 1, 4, 3), _grant("G", 2, 4, 2), _grant("z", 2, 3, 2)],
                  [_request("a", 2, 5), _request("A", 2, 3)], 2,
                  [("A", True), ("a", False)], {"G": 1, "g": 3}),
        statement([_grant("a", -2, 3, 2), _grant("b", -1, 4, 1)],
                  [_request("r", 0, 4), _request("s", 1, 3)], 1,
                  [("r", False), ("s", True)], {}),
        statement([_grant(f"g{i}", -100, 100, 30) for i in range(12)],
                  [_request(f"r{i}", i, 60) for i in reversed(range(12))], 100,
                  [(f"r{i}", i < 6) for i in range(12)], {}),
    ]


def _set(workout, exercise, weight, unit="kg", reps=1):
    return dict(workout=workout, exercise=exercise, weight=weight, unit=unit, reps=reps)


def workouts():
    def summary(display, sets, totals):
        return (dict(display=display, sets=sets),
                [dict(workout=w, exercise=e, total=t) for w, e, t in totals])

    return [
        summary("lb", [], []),
        summary("kg", [_set("W", "a", "0.005"), _set("W", "b", "0.125"),
                       _set("W", "c", "009.995")],
                [("W", "a", "0.01"), ("W", "b", "0.13"), ("W", "c", "10.00")]),
        summary("kg", [_set("s", "A", "1", "lb", 2), _set("s", "A", "0.1"),
                       _set("s", "B", "10", "lb")],
                [("s", "A", "1.01"), ("s", "B", "4.54")]),
        summary("lb", [_set("a", "x", "0.45359237"), _set("a", "x", "0.005", "lb"),
                       _set("b", "x", "1", "kg", 3)],
                [("a", "x", "1.01"), ("b", "x", "6.61")]),
        summary("lb", [_set("a", "a", "00000.00000001", "lb"),
                       _set("a", "b", "0.00499999", "lb"), _set("a", "c", "0.00500001", "lb")],
                [("a", "a", "0.00"), ("a", "b", "0.00"), ("a", "c", "0.01")]),
        summary("kg", [_set("a", "x", "0.004"), _set("a", "x", "0.004"),
                       _set("a", "y", "0.001", reps=5)],
                [("a", "x", "0.01"), ("a", "y", "0.01")]),
        summary("kg", [_set("a-b", "c", "1"), _set("a", "b-c", "2"),
                       _set("A", "c", "3"), _set("a", "A", "4")],
                [("A", "c", "3.00"), ("a", "A", "4.00"), ("a", "b-c", "2.00"),
                 ("a-b", "c", "1.00")]),
        summary("kg", [_set("x", "x", "99999.99999999", reps=100) for _ in range(30)],
                [("x", "x", "300000000.00")]),
    ]
