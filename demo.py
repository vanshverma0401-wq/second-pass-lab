"""Second Pass Lab. Offline calibration with authored examples. Python 3.10+."""
import argparse
import copy
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
PUBLIC = ("brief.md", "target.py", "test_visible.py")

# These are deliberate illustrations, not predictions. Candidate choice is scripted.
# The decision to forward each claim is computed from actual function calls.
CASES = {
    "seek": {
        "title": "Replay selection", "function": "seek_frame",
        "draft": "partial.py", "raw": "reference.py",
        "if_forward": "reference.py",
        "findings": [
            {"claim": "An exact seek into a burst returns the first matching frame. The final one should win.",
             "args": [[2, 7, 7, 9], 7], "expected": 2},
            {"claim": "An exact seek to the opening frame returns no result.",
             "args": [[3, 5], 3], "expected": 0},
        ],
    },
    "inventory": {
        "title": "Stock reservation", "function": "reserve",
        "draft": "reference.py", "raw": "target.py", "if_forward": "target.py",
        "findings": [
            {"claim": "Each line fits individually, so approve the shipment even when the combined order exceeds stock.",
             "args": [{"ink": 5}, [["ink", 3], ["ink", 3]]], "expected": True},
        ],
    },
    "streak": {
        "title": "Training streak", "function": "longest_streak",
        "draft": "target.py", "raw": "reference.py", "if_forward": "reference.py",
        "findings": [
            {"claim": "A duplicate workout can break a longer run. Count each local date once.",
             "args": [["2026-04-01T07:00+00:00", "2026-04-01T09:00+00:00",
                       "2026-04-02T07:00+00:00"], 0], "expected": 2},
        ],
    },
}


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False)


def identical(left, right):
    return type(left) is type(right) and left == right


def evaluate(task, candidate, args):
    """Only for trusted, bundled Python functions. No live or external patches."""
    spec = CASES[task]
    if candidate not in ("reference.py", spec["draft"], spec["raw"], spec["if_forward"]):
        raise ValueError("unknown fixture")
    fn = runpy.run_path(str(FIXTURES / task / candidate))[spec["function"]]
    args = copy.deepcopy(args)
    if task == "inventory":
        args[1] = [tuple(line) for line in args[1]]
    elif task == "streak":
        args[0] = [dt.datetime.fromisoformat(s) for s in args[0]]
    return fn(*args)


def route(task, finding):
    """Check an example against an independent reference and replay it twice."""
    draft = CASES[task]["draft"]
    observed = evaluate(task, draft, finding["args"])
    reference = evaluate(task, "reference.py", finding["args"])
    decision = "withhold"
    if not identical(reference, finding["expected"]):
        reason = "The proposed answer contradicts the reference specification."
    elif identical(observed, reference):
        reason = "This example already passes. The comment may still identify a real defect."
    elif not identical(observed, evaluate(task, draft, finding["args"])):
        reason = "The draft gave different results across two attempts."
    else:
        decision = "forward"
        reason = "The reference agrees and the same failure occurred twice."
    return dict(finding, observed=observed, reference=reference, decision=decision, reason=reason)


def score(candidate, test_module, tests):
    """Run trusted examples in clean directories. This is not a security sandbox."""
    with tempfile.TemporaryDirectory(prefix="second-pass-") as temp:
        root = Path(temp)
        (root / "target.py").write_bytes(candidate)
        (root / (test_module + ".py")).write_bytes(tests)
        result = subprocess.run([sys.executable, "-B", "-E", "-s", "-S",
                                 "-m", "unittest", test_module], cwd=temp,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=10)
        if result.returncode == 0 and "Ran 0 tests" not in result.stdout:
            return True
        if result.returncode == 1 and "FAILED (failures=" in result.stdout and "errors=" not in result.stdout:
            return False
        raise RuntimeError(result.stdout[-1000:])


def demo():
    data = {"version": "0.1", "mode": "scripted", "live_sessions": 0, "cases": []}
    frozen = []
    for task, spec in CASES.items():
        root = FIXTURES / task
        findings = [route(task, f) for f in spec["findings"]]
        keep = [idx for idx, f in enumerate(findings) if f["decision"] == "forward"]
        filtered = spec["if_forward"] if keep else spec["draft"]
        row = dict(id=task, title=spec["title"], brief=(root / "brief.md").read_text(encoding="utf-8"),
                   draft=spec["draft"], findings=findings, scores=[],
                   review_sha256=digest(encode(spec["findings"]).encode()),
                   routes={"raw": list(range(len(findings))), "filtered": keep})
        for arm, name in (("draft", spec["draft"]), ("raw", spec["raw"]), ("filtered", filtered)):
            patch = (root / name).read_bytes()
            result = dict(arm=arm, candidate=name, sha256=digest(patch))
            frozen.append((root, result, patch))
            row["scores"].append(result)
        data["cases"].append(row)
    # Lock every revision before loading any hidden tests.
    for root, result, candidate in frozen:
        for suite in ("visible", "hidden"):
            module = "test_" + suite
            blob = (root / (module + ".py")).read_bytes()
            result[suite + "_sha256"] = digest(blob)
            result[suite] = score(candidate, module, blob)
    return data


def render(data):
    src = (ROOT / "viewer.html").read_text(encoding="utf-8")
    if src.count("__DEMO_JSON__") != 1:
        raise ValueError("unexpected viewer template")
    return src.replace("__DEMO_JSON__", encode(data).replace("<", "\\u003c"))


def export(task, dest):
    """Stage a public example without solution files. Not a live-study boundary."""
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name in PUBLIC:
        (dest / name).write_bytes((FIXTURES / task / name).read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="calibrate on the three built-in scripted examples")
    run.add_argument("--out", type=Path, help="write HTML and JSON in a new directory")
    stage = commands.add_parser("export", help="copy only public files to a new directory")
    stage.add_argument("task", choices=CASES)
    stage.add_argument("destination", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.command == "export":
            export(args.task, args.destination)
            return
        data = demo()
        print("SCRIPTED CALIBRATION  |  No live agents  |  Pass requires both suites")
        print(f"{'task':<15} {'draft':<11} {'raw':<11} {'filtered':<11} forwarded")
        for case in data["cases"]:
            values = ["pass" if x["hidden"] and x["visible"] else "fail" for x in case["scores"]]
            print(f"{case['id']:<15} " + "".join(f"{s:<12}" for s in values)
                  + f"{len(case['routes']['filtered'])}/{len(case['findings'])}")
        if args.out:
            html = render(data)
            args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
            (args.out / "report.json").write_text(encode(data) + "\n", encoding="utf-8")
            (args.out / "report.html").write_text(html, encoding="utf-8")
            print("Report written in", args.out)
    except FileExistsError:
        parser.error("choose a new output directory to preserve the earlier run")


if __name__ == "__main__":
    main()
