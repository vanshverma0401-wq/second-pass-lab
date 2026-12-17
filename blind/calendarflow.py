"""Trusted paired study material. Export only the selected three-file program."""

from hard.tasks.calendarflow import REFERENCE


def _edit(program, filename, old, new):
    source = program[filename]
    if source.count(old) != 1:
        raise ValueError("expected a single source edit")
    return {**program, filename: source.replace(old, new)}


def _pair(slug, clean, filename, old, new):
    return slug, clean, _edit(clean, filename, old, new)


def _rules(old, new):
    return _edit(REFERENCE, "rules.py", old, new)


def _core(old, new):
    return _edit(REFERENCE, "core.py", old, new)


PAIRS = [
    _pair("hold_choice", dict(REFERENCE), "rules.py",
          "zip(free, options[0])", "zip(free, bundle)"),

    _pair("age_buckets", _rules(
        """        age = t - row[0]
        return (-row[3] - age // 3, row[0])""",
        """        submitted, _, _, priority = row[:4]
        bonus = (t - submitted) // 3
        return (-(priority + bonus), submitted)"""),
        "rules.py", "(t - submitted) // 3", "t // 3 - submitted // 3"),

    _pair("cancel_order", _core(
        """    for row in rows:
        key = row[2]
        if row[1] == "cancel" and (key in queue or key in active):""",
        """    cancellations = (row[2] for row in rows if row[1] == "cancel")
    for key in dict.fromkeys(cancellations):
        if key in queue or key in active:"""),
        "core.py", "dict.fromkeys(cancellations)", "sorted(set(cancellations))"),

    _pair("partial_hold", _rules(
        """                free = [max(0, a - b) for a, b in zip(free, options[0])]""",
        """                for i, count in enumerate(options[0]):
                    amount = min(free[i], count)
                    free[i] -= amount"""),
        "rules.py", "min(free[i], count)", "count if free[i] >= count else 0"),
]
