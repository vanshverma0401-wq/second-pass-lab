def consume(grants, tick, units):
    available = [g for g in grants if g["expiry"] > tick and g["units"]]
    available.sort(key=lambda g: (g["expiry"], g["id"]))
    debits = []
    for grant in available:
        taken = min(units, grant["units"])
        grant["units"] -= taken
        debits.append((grant, taken))
        units -= taken
        if units == 0:
            return True
    for grant, taken in debits:
        grant["units"] += taken
    return False
