def build_graph(jobs, completed):
    done = set(completed)
    unmet = {}
    dependents = {job: set() for job in jobs}
    for job, prerequisites in jobs.items():
        if job in done:
            continue
        waiting = [dep for dep in prerequisites if dep not in done]
        unmet[job] = len(waiting)
        for dep in waiting:
            dependents[dep].add(job)
    return unmet, dependents
