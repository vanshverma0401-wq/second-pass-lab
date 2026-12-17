"""Private matched parcel programs in wave order."""

from hard.tasks.parcel import REFERENCE, _edit


def _pair(slug, module, before, after, *refactors):
    clean = dict(REFERENCE)
    for filename, old, new in refactors:
        clean = _edit(clean, filename, old, new)
    return slug, clean, _edit(clean, module, before, after)


PAIRS = [
    _pair("round_balance", "rules.py",
          "fee - nearest(fee * returned, qty)", "nearest(fee * (qty - returned), qty)"),

    _pair("first_revision_tie", "core.py", "rev >= prior[1]", "rev > prior[1]",
          ("core.py", "if key not in winners or rev >= winners[key][1]:",
           "prior = winners.get(key)\n        if prior is None or rev >= prior[1]:")),

    _pair("remainder_lot_id", "rules.py",
          "key=lambda i: (-residues[i], i)", "key=lambda i: (-residues[i], lines[i][0])",
          ("rules.py", "rank = []", "residues = []"),
          ("rules.py", "for i, line in enumerate(lines):", "for line in lines:"),
          ("rules.py", "rank.append((-rem, i))", "residues.append(rem)"),
          ("rules.py", "for _, i in sorted(rank)[:spare]:",
           "order = sorted(range(len(lines)), key=lambda i: (-residues[i], i))\n"
           "    for i in order[:spare]:")),

    _pair("restock_at_tail", "core.py", "available, grams = lots[key]",
          "available, grams = lots.pop(key)",
          ("core.py", "lots[key][0] += n",
           "if n:\n            available, grams = lots[key]\n"
           "            lots[key] = [available + n, grams]")),
]
