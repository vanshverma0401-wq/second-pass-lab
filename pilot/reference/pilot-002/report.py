from graph import build_graph
from planner import schedule


def solve(case):
    unmet, dependents = build_graph(case["jobs"], case["completed"])
    waves, blocked = schedule(unmet, dependents)
    return {"waves": waves, "unresolved": blocked}
