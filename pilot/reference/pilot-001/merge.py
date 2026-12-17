def latest(events):
    winners = {}
    for event in events:
        key = event["id"]
        current = winners.get(key)
        if current is None or event["revision"] > current["revision"]:
            winners[key] = event
    return winners.values()
