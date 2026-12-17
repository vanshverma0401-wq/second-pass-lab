def entries(case):
    events = [(g["issue"], 0, g["id"], g) for g in case["grants"]]
    events.extend((r["tick"], 1, r["id"], r) for r in case["requests"])
    for tick, _, _, record in sorted(events):
        if tick > case["T"]:
            break
        yield tick, record
