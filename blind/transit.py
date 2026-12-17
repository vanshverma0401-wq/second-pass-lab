"""Matched timetable programs. The descriptor never leaves the controller."""
from hard.tasks.transit import REFERENCE


def pair(slug, file, before, after, *changes):
    clean = dict(REFERENCE)
    for name, a, b in changes:
        if clean[name].count(a) != 1:
            raise ValueError(slug)
        clean[name] = clean[name].replace(a, b)
    if clean[file].count(before) != 1:
        raise ValueError(slug)
    return slug, clean, {**clean, file:clean[file].replace(before, after)}


C, R, S = "core.py", "rules.py", "solution.py"
PAIRS = [
    pair("pass_end", R, "if dep < passes", "if dep <= passes"),
    pair("transfer_boarding", C, "prev is not None and prev != line", "prev is not None",
         (S, "path+[i]", "[*path, i]")),
    pair("single_line_memory", R, "{**passes, line: dep + 6}", "{line: dep + 6}",
         (S, "price+fee", "fee + price"),(R, "r for r, path", "r for r, _")),
    pair("shortest_tie", R, "min(paths)", "min(paths, key=lambda p: (len(p), p))",
         (R, "set.intersection(*(set(path) for path in paths))", "set.intersection(*map(set, paths))")),
]
