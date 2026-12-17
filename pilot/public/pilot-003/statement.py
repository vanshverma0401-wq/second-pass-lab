from allocator import consume
from journal import entries


def solve(case):
    grants = []
    decisions = []
    for tick, record in entries(case):
        if "issue" in record:
            grants.append(record.copy())
        else:
            accepted = consume(grants, tick, record["units"])
            decisions.append({"id": record["id"], "accepted": accepted})
    balances = {
        g["id"]: g["units"] for g in grants
        if g["expiry"] > case["T"] and g["units"] > 0
    }
    return {"decisions": decisions, "balances": balances}
