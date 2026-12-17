"""Paired analysis of a complete scorecard. Standard library, Python 3.10+."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import random
import re
import statistics

from schedule import STACKS, ROUTES

FIELDS = ("task_id", "writer", "arm", "draft_sha256", "review_sha256", "outcome")
VALID = {"pass", "fail", "timeout", "invalid", "blocked"}


def blank(plan):
    return [dict(zip(FIELDS, (task, writer, arm, "", "", "")))
            for task in plan["task_order"] for writer in STACKS for arm in ROUTES]


def validate(plan, rows):
    tasks = plan["task_order"]
    if not tasks or len(set(tasks)) != len(tasks):
        raise ValueError("invalid task list")
    expected = {(t, w, a) for t in tasks for w in STACKS for a in ROUTES}
    book = {}
    for row in rows:
        key = tuple(row[k] for k in FIELDS[:3])
        if key in book or key not in expected:
            raise ValueError(f"duplicate or unscheduled row {key}")
        if row["outcome"] not in VALID:
            raise ValueError(f"unscored or unknown outcome {key}")
        for field in ("draft_sha256", "review_sha256"):
            value = row[field]
            if field == "review_sha256" and row["arm"] in ("D", "R"):
                if value:
                    raise ValueError(f"unexpected review {key}")
            elif not re.fullmatch("[0-9a-f]{64}", value or ""):
                raise ValueError(f"missing or malformed {field} {key}")
        book[key] = row
    if set(book) != expected:
        raise ValueError(f"missing {len(expected - set(book))} scheduled rows")
    for t in tasks:
        for w in STACKS:
            if len({book[t,w,a]["draft_sha256"] for a in ROUTES}) != 1:
                raise ValueError(f"inconsistent draft for {t} {w}")
            for a in ("X", "S"):
                if book[t,w,a]["review_sha256"] != book[t,w,a+"F"]["review_sha256"]:
                    raise ValueError(f"inconsistent review for {t} {w} {a}")
    return book


def summarize(plan, rows):
    data = validate(plan, rows)
    tasks = plan["task_order"]

    def y(t, w, a):
        return int(data[t,w,a]["outcome"] == "pass")

    def by_task(t, a, b):
        return statistics.mean(y(t,w,a) - y(t,w,b) for w in STACKS)

    def contrast(a, b):
        return round(100 * statistics.mean(by_task(t,a,b) for t in tasks), 4)

    def counts(w, a):
        drafts = [data[t, w, "D"]["outcome"] for t in tasks]
        outcomes = [data[t, w, a]["outcome"] for t in tasks]
        status = Counter(outcomes)
        pairs = Counter(zip(drafts, outcomes))
        retained = pairs["pass", "pass"]
        repairs = pairs["fail", "pass"]
        regressions = pairs["pass", "fail"]
        # Eligibility depends only on the draft. D itself has no revision.
        repair_n = drafts.count("fail") if a != "D" else 0
        regression_n = drafts.count("pass") if a != "D" else 0
        return dict(
            passed=status["pass"],
            status={s: status[s] for s in sorted(VALID)},
            operational_failures=status["timeout"] + status["invalid"] + status["blocked"],
            nonpass_to_pass=status["pass"] - retained,
            pass_to_nonpass=drafts.count("pass") - retained,
            repairs=repairs,
            repair_denominator=repair_n,
            repair_rate=repairs / repair_n if repair_n else None,
            losses=regressions,
            regression_denominator=regression_n,
            regression_rate=regressions / regression_n if regression_n else None,
        )

    delta = [by_task(t,"XF","X") for t in tasks]
    out = dict(tasks=len(tasks), unit="task", primary_XF_minus_X_pp=contrast("XF","X"),
               descriptive_pp={"SF-S": contrast("SF","S"), "X-S": contrast("X","S"),
                               "X-R": contrast("X","R"), "XF-D": contrast("XF","D")},
               by_writer={}, paired_task_deltas=dict(zip(tasks, delta)),
               note="Exploratory only. Every non-pass counts as zero in contrasts. "
                    "Repairs count fail to pass and losses count pass to fail. "
                    "Rates are proportions of eligible drafts, null when undefined.")
    for w in STACKS:
        out["by_writer"][w] = {
            "arms": {a: counts(w,a) for a in ROUTES},
            "XF_only": sum(y(t,w,"XF") and not y(t,w,"X") for t in tasks),
            "X_only": sum(y(t,w,"X") and not y(t,w,"XF") for t in tasks),
        }
    if len(tasks) >= 20 and len(set(delta)) > 1:
        # Diagnostic task bootstrap for independent tasks only. Stratify/group for real repo clusters.
        rng = random.Random(17)
        dist = sorted(100 * sum(rng.choices(delta, k=len(delta))) / len(delta) for _ in range(10000))
        out["exploratory_task_bootstrap_95_pp"] = [round(dist[i],4) for i in (249,9749)]
        out["warning"] = "Assumes independent tasks. Do not use for related task clusters."
    else:
        out["warning"] = "Interval suppressed for <20 tasks or no paired variation. No inference from a pilot."
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--template", type=Path)
    g.add_argument("--scores", type=Path)
    args = p.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if args.template:
            with args.template.open("x", newline="", encoding="utf-8") as dest:
                output = csv.DictWriter(dest, fieldnames=FIELDS)
                output.writeheader()
                output.writerows(blank(plan))
        else:
            with args.scores.open(newline="", encoding="utf-8") as src:
                src = csv.DictReader(src)
                if tuple(src.fieldnames or ()) != FIELDS:
                    raise ValueError("scorecard header differs from template")
                print(json.dumps(summarize(plan, list(src)), indent=2))
    except (ValueError, KeyError, OSError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
