"""Print a randomized pilot plan. This module never launches an agent or scores code."""

import argparse
import json
import random
import sys


STACKS = ("codex", "claude")
ROUTES = {
    "D": "Frozen initial draft",
    "R": "Fresh revision of D with no reviewer feedback",
    "S": "Fresh revision of D with raw same-stack review",
    "SF": "Fresh revision of D with filtered same-stack review",
    "X": "Fresh revision of D with raw cross-stack review",
    "XF": "Fresh revision of D with filtered cross-stack review",
}


def task_jobs(task_id, rng, seconds):
    """Order both drafts, four reviews and ten revisions before a scoring barrier."""
    stages = {"draft": [], "review": [], "revision": []}
    public = {"task": f"{task_id}/brief", "base": f"{task_id}/base",
              "public_tests": f"{task_id}/public-tests"}

    def session(writer, kind, label, stack, draft=None, review=None, view=None):
        job_id = f"{task_id}/{writer}/{label}"
        is_review = kind == "review"
        inputs = dict(public)
        dependencies = []
        if draft:
            inputs["draft"] = draft["output"]["artifact_id"]
            dependencies.append(draft["job_id"])
        if review:
            inputs["feedback"] = {"source": review["output"]["artifact_id"], "view": view}
            dependencies.append(review["job_id"])
        artifact_kind = "review" if is_review else "patch"
        job = {
            "task_id": task_id, "job_id": job_id, "kind": kind,
            "writer": writer, "stack": stack, "fresh_session": True,
            "route": None if is_review else label,
            "review_id": job_id if is_review else review["job_id"] if review else None,
            "seconds_cap": seconds, "depends_on": dependencies, "inputs": inputs,
            "output": {"artifact_id": f"{job_id}/{artifact_kind}", "kind": artifact_kind},
        }
        stages[kind].append(job)
        return job

    for writer in STACKS:
        draft = session(writer, "draft", "D", writer)
        session(writer, "revision", "R", writer, draft)
        for reviewer in STACKS:
            family = "S" if reviewer == writer else "X"
            review = session(writer, "review", f"review-{family}", reviewer, draft)
            session(writer, "revision", family, writer, draft, review, "raw")
            session(writer, "revision", family + "F", writer, draft, review, "filtered")

    ordered = []
    for stage in stages.values():
        rng.shuffle(stage)
        ordered.extend(stage)
    # All routes are locked before hidden tests become visible to the evaluator.
    patches = [job["output"]["artifact_id"] for job in ordered if job["route"]]
    barrier = {
        "task_id": task_id, "job_id": f"{task_id}/score", "kind": "score",
        "writer": None, "stack": None, "fresh_session": False,
        "route": None, "review_id": None, "seconds_cap": None,
        "depends_on": [job["job_id"] for job in ordered],
        "inputs": {"patches": patches, "hidden_tests": f"{task_id}/sealed-tests"},
        "output": {"artifact_id": f"{task_id}/scores", "kind": "scorecard"},
    }
    return [*ordered, barrier]


def build_schedule(tasks=4, seed=17, seconds=300):
    """Use a local RNG so other tools cannot change this schedule's ordering."""
    if tasks < 1 or seconds < 1:
        raise ValueError("tasks and seconds must be positive integers")
    rng = random.Random(seed)
    task_ids = [f"pilot-{i:03d}" for i in range(1, tasks + 1)]
    rng.shuffle(task_ids)
    jobs = [job for task in task_ids for job in task_jobs(task, rng, seconds)]
    return {
        "schema_version": 1, "mode": "plan_only", "seed": seed, "task_order": task_ids,
        "summary": {
            "tasks": tasks, "agent_sessions": sum(j["fresh_session"] for j in jobs),
            "candidate_patches": sum(j["output"]["kind"] == "patch" for j in jobs),
            "scoring_markers": sum(j["kind"] == "score" for j in jobs),
            "seconds_cap_per_session": seconds,
        },
        "codebook": ROUTES,
        "notes": [
            "IDs represent planned synthetic tasks and artifacts. No files or hashes are generated.",
            "Counts measure planned agent sessions. API request counts and prices are unknown.",
            "This plan makes no model calls, executes no jobs and scores no patches.",
            "Run in array order. Freeze each artifact and record its SHA-256 before reuse.",
            "Pass only resolved input contents to agents. Hide source IDs, routes and agent names.",
            "Raw and filtered views share one immutable review. Apply the fixed filter offline.",
            "Only the isolated scorer receives hidden tests after all task outputs are locked.",
        ],
        "jobs": jobs,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=int, default=4, help="number of synthetic tasks")
    parser.add_argument("--seed", type=int, default=17, help="randomization seed")
    parser.add_argument("--seconds", type=int, default=300, help="planned limit per agent session")
    args = parser.parse_args()
    try:
        plan = build_schedule(args.tasks, args.seed, args.seconds)
    except ValueError as error:
        parser.error(str(error))
    json.dump(plan, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
