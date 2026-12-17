def consume(grants, tick, units):
    available = [g for g in grants if g["expiry"] > tick and g["units"]]
    available.sort(key=lambda g: g["expiry"])
    for grant in available:
        taken = min(units, grant["units"])
        grant["units"] -= taken
        units -= taken
        if units == 0:
            return True
    return False
