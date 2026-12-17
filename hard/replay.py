"""Rebuild the public pilot evidence from the sealed local capture. No provider calls."""
from collections import Counter
import csv
from datetime import datetime
import io
import json
from pathlib import Path
import sys

import analyze
from hard import live
from run_store import canonical, open_run, read_private
from hard.verify import verify


def render(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def count_work(items):
    by_tool = {}
    for tool in ("claude", "codex"):
        calls = [r for r in items if r["stack"] == tool and "command_start" in r]
        usage = Counter()
        for row in calls:
            usage.update(row["usage"] or {})
        by_tool[tool] = dict(turns=len(calls), elapsed_ms=sum(r["elapsed_ms"] for r in calls),
                             tokens=dict(usage), billed_usd=None, requests=None)
    return by_tool


def collect(store, history, records, config):
    audit = verify(store, records, config)
    if not audit["complete"]:
        raise ValueError("incomplete run")
    rows, ledger, repeats, reviews = [], [], {}, []
    probes = []
    normalized=[]
    for job, (key, r) in zip(config["plan"]["jobs"], records.items(), strict=True):
        if job["job_id"] != key:
            raise ValueError("changed order")
        terminal = json.loads(history[key][2])
        expected = dict(state=r["state"], artifact_digest=live.fingerprint(r),
                        exit_reason=r["reason"], elapsed_ms=r["elapsed_ms"], usage=r["usage"])
        if canonical(terminal) != canonical(expected):
            raise ValueError("ledger mismatch")
        task = job["task_id"]
        item = {k:r[k] for k in ("job_id", "position", "kind", "stack", "started", "finished", "state",
                "reason", "model", "version", "command_start", "command_end", "prompt_sha256",
                "reply_sha256", "candidate_sha256", "filtered_sha256", "delivered_sha256",
                "delivered_count", "decisions", "elapsed_ms", "cpu_ms", "usage", "billed_usd",
                "api_equivalent_usd") if k in r}
        item.update(receipt_sha256=live.fingerprint(r), public_sha256=r["request"]["input_digests"]["public"])
        if "command_start" in r:
            if r['state']=="done":
                response=read_private(store.root/r["folder"]/"response.json")
                reply=live.pilot_provider._parse(r["stack"],response)["text"]
                if live.pilot_io.payload(reply,r["kind"])[1]:
                    normalized.append(key)
            raw = read_private(store.root / f"usage-{r['position']:03d}.json")
            samples = json.loads(raw)
            probes.extend(s["remaining"] for s in samples)
            item.update(observations=len(samples), monitoring_sha256=live.sha(raw),
                        min_remaining=min(s["remaining"] for s in samples))
        if r["kind"] == "review" and r["state"]=="done":
            draft = records[job["depends_on"][0]]["value"]
            subset, decisions = live.filter_claims(task, draft, r["value"])
            if canonical([subset, decisions]) != canonical([r["filtered"],r["decisions"]]):
                raise ValueError("filter unstable")
            item.update(claims=len(r["value"]), forwarded=len(subset))
            route = key.split("review-")[0] + key[-1]
            a, b = records[route], records[route+"F"]
            reviews.append(dict(review=key, claims=len(r["value"]), forwarded=len(subset),
                                feedback_changed=a["delivered_sha256"]!=b["delivered_sha256"],
                                prompt_changed=a["prompt_sha256"]!=b["prompt_sha256"],
                                patch_changed=a.get("candidate_sha256")!=b.get("candidate_sha256"),
                                decisions=decisions,
                                measurable=(a["state"]==b["state"]=="done" and
                                    a["delivered_sha256"]!=b["delivered_sha256"] and
                                    a["prompt_sha256"]!=b["prompt_sha256"] and
                                    any(d in ("unsupported","passing") for d in decisions) and
                                    all(records[task+"/score"]["scoring"]["details"][q]["outcome"] in ("pass","fail")
                                        for q in (route,route+"F")))))
        if r["kind"] == "score":
            again = live.score_task(task, records)
            if canonical(again) != canonical(r["scoring"]):
                raise ValueError("unstable scoring " + task)
            keys = {records[k]["candidate_sha256"]:v for k,v in again["details"].items()
                    if "candidate_sha256" in records[k]}
            if len(keys) != again["distinct_patches"]:
                raise ValueError("distinct count mismatch")
            repeats[task] = dict(distinct=len(keys), checked=sum(sum(v["checked"].values()) for v in keys.values()),
                                 scoring_sha256=live.fingerprint(again), matching_replay=True)
            rows.extend(again["rows"])
            item["suites"] = again["details"]
            print(task, repeats[task]["distinct"], "distinct patches matched",flush=True)
        ledger.append(item)
    analysis = analyze.summarize(config["plan"], rows)
    report = dict(normalized=normalized,eligible_reviews=[r["review"] for r in reviews if r["measurable"]],protocol=config["protocol"], snapshot_sha256=live.fingerprint(config),
                  qualification_sha256=config["qualification"], frozen=config["sources"],
                  cli_sha256=config["cli_sha256"], human_review=config["human_review"], audit=audit,
                  paired=analysis, replay=repeats, feedback=reviews, tools=count_work(ledger),
                  usage=dict(first_remaining=probes[0], last_remaining=probes[-1], minimum_remaining=min(probes),
                             credits_unchanged=True, allowed_extra_usd=0, billed_usd=None),
                  span_seconds=(datetime.fromisoformat(ledger[-1]["finished"])-
                                datetime.fromisoformat(ledger[0]["started"])).total_seconds())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=analyze.FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return {"v06-analysis.json":render(report), "v06-scorecard.csv":buf.getvalue().encode(),
            "v06-ledger.json":render(ledger)}


def main():
    if sys.argv[1:] not in ([], ["--export"]):
        raise SystemExit("use --export once to create files, omit to verify")
    config = live.snapshot()
    with open_run(live.NAME,config,True) as (store,history):
        records = live.load_records(store,history)
        bundle = collect(store,history,records,config)
        for name,data in bundle.items():
            file = Path("docs/hard")/name
            if sys.argv[1:] and not file.exists():
                with file.open("xb") as f:
                    f.write(data)
            if file.read_bytes()!=data:
                raise ValueError("evidence differs: "+name)
            print(name,live.sha(data))


if __name__=="__main__":
    main()
