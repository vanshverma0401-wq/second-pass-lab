"""Fixed allocation for distinct harder synthetic tasks."""
from random import Random
from schedule import task_jobs, ROUTES
from hard.suites import TASKS


def schedule():
    order=list(TASKS)
    rng=Random(20261215)
    rng.shuffle(order)
    jobs=[j for t in order for j in task_jobs(t,rng,300)]
    return dict(task_order=order,seed=20261215,codebook=ROUTES,jobs=jobs,
                summary=dict(agent_sessions=64,candidate_patches=48,scoring_markers=4,
                             seconds_cap_per_session=300))


if __name__=="__main__":
    import json
    print(json.dumps(schedule(),indent=2))
