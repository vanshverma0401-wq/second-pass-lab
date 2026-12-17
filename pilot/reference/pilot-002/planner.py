def schedule(unmet, dependents):
    waves = []
    ready = sorted(job for job, count in unmet.items() if count == 0)
    while ready:
        wave = ready
        ready = []
        for job in wave:
            del unmet[job]
            for child in sorted(dependents[job]):
                unmet[child] -= 1
                if unmet[child] == 0:
                    ready.append(child)
        waves.append(sorted(wave))
    return waves, sorted(unmet)
