"""Trusted matching variants for the two blinded review waves."""
from hard.tasks.matching import REFERENCE


def _edit(program, filename, old, new):
    source = program[filename]
    if source.count(old) != 1:
        raise ValueError("nonunique source fragment")
    return {**program, filename: source.replace(old, new)}


def _pair(slug, clean, filename, old, new):
    return slug, clean, _edit(clean, filename, old, new)


_opening = _edit(REFERENCE, "core.py",
    'fee = 0 if d in opened else case["setup"][d]',
    '''amount = case["setup"][d]
            depot_key = d
            fee = 0 if depot_key in opened else amount''')
_opening = _edit(_opening, "core.py", "opened | {d}", "opened | {depot_key}")

_masks = _edit(REFERENCE, "solution.py",
    '''        for i, s in enumerate(pick):
            result["masks"][i] |= 1 << s''',
    '''        bits = (1 << s for s in pick)
        result["masks"] = [seen | bit for seen, bit in zip(result["masks"], bits)]''')

_coverage = _edit(REFERENCE, "rules.py",
    "rank = ([-c for c in counts], risks, spent)",
    '''radix = len(slots) + 1
    coverage = 0
    for count in counts:
        coverage = coverage * radix + count
    rank = (-coverage, risks, spent)''')


PAIRS = [
    _pair("risk_sum", REFERENCE, "rules.py",
          ", risks, spent)", ", max(risks, default=0), sum(risks), spent)"),
    _pair("opening_identity", _opening, "core.py",
          "depot_key = d", "depot_key = amount"),
    _pair("mask_carry", _masks, "solution.py", "seen | bit", "seen + bit"),
    _pair("coverage_radix", _coverage, "rules.py",
          "radix = len(slots) + 1", "radix = len(set(slots)) + 1"),
]
