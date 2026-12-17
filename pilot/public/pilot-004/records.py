def grouped(sets):
    groups = {}
    for item in sets:
        key = (item["workout"], item["exercise"])
        groups.setdefault(key, []).append(item)
    return groups.values()
