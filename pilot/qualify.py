"""Compare bundled development programs against independent, trusted-side answers."""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import sys

from run_store import freeze
from .checks import cases, oracle
from .isolation import evaluate, profile, PYTHON
from .mutants import variants
from .packages import MODULES, ROOT, CONTRACTS, encode, sha, hashes, public_bundle, source, modules
from .probe import verify

BATCH = 256


def inputs(task, seeds, count):
    canned = cases(task, seeds[0], 0)
    result = list(canned)
    for seed in seeds:
        sample = cases(task, seed, count)
        if sample[:len(canned)] != canned or len(sample) != count + len(canned):
            raise ValueError("case bank changed")
        result.extend(sample[len(canned):])
    return result


def check(task, seeds, count):
    public = public_bundle(task)
    base = {name: public[name] for name in sorted(modules(task))}
    ref = source(task, reference=True)
    programs = {"base": base, "reference": ref, **variants(task, ref)}
    if len(programs) < 5:
        raise ValueError("expected at least three mutants")
    base_count, base_inputs = evaluate(task, base, collect_visible=True)
    ref_count, ref_inputs = evaluate(task, ref, collect_visible=True)
    if base_count != ref_count or encode(base_inputs) != encode(ref_inputs):
        raise ValueError("visible checks differed by program")
    visible = dict(base=base_count, reference=ref_count)
    exposed = {encode(case) for case in base_inputs}
    unique = {}
    overlap = duplicates = 0
    for case in inputs(task, seeds, count):
        key = encode(case)
        if key in exposed:
            overlap += 1
        elif key in unique:
            duplicates += 1
        else:
            unique[key] = case
    sample = list(unique.values())
    # Preserve input order, including the order of keys in job mappings.
    wire = json.dumps(sample, ensure_ascii=True, separators=(",", ":")).encode()
    expected = [encode(oracle(task, case)) for case in sample]
    errors = {label: 0 for label in programs}
    for start in range(0, len(sample), BATCH):
        batch = sample[start:start+BATCH]
        answers = expected[start:start+BATCH]
        for label, program in programs.items():
            outputs = evaluate(task, program, batch)
            errors[label] += sum(encode(value) != correct
                                 for value, correct in zip(outputs, answers, strict=True))
    if errors["reference"] or any(n == 0 for k, n in errors.items() if k != "reference"):
        raise ValueError(f"{task} qualification failed: {errors}")
    return dict(public=hashes(public), programs={k: hashes(v) for k,v in programs.items()},
                visible=visible, inputs_sha256=sha(wire), expected_sha256=sha(b"\n".join(expected)),
                public_overlap=overlap, duplicates=duplicates,
                inputs=len(sample), unique_inputs=len({encode(case) for case in sample}),
                evaluations=len(sample)*len(programs), differences=errors)


def manifest():
    paths = [CONTRACTS, *ROOT.glob("*.py"), *(ROOT / "checks").glob("*.py")]
    for task in MODULES:
        for area in ("public", "reference"):
            paths.extend((ROOT / area / task).glob("*.py"))
    return {str(p.relative_to(ROOT.parent)): sha(p.read_bytes()) for p in sorted(paths)}


def qualify(name, seeds, count):
    if not re.fullmatch("run-[A-Za-z0-9_-]+", name):
        raise ValueError("use a fresh run-* directory name")
    if not seeds or len(set(seeds)) != len(seeds) or count < 0:
        raise ValueError("supply distinct seeds and a nonnegative count")
    root = Path(name)
    root.mkdir(mode=0o700)
    sources = manifest()
    env = dict(python=sys.version, os=platform.system(), release=platform.release(),
               machine=platform.machine(), interpreter=sha(PYTHON.read_bytes()),
               sandbox=sha(profile().encode()))
    config = dict(mode="development_qualification", seeds=seeds, count_per_seed=count,
                  batch=BATCH, environment=env, sources=sources, live_sessions=0)
    freeze(root / "config.json", encode(config))
    probes = verify()
    results = {}
    for task in MODULES:
        result = check(task, seeds, count)
        freeze(root / (task+".json"), encode(result))
        results[task] = result
        print(task, result["inputs"], result["differences"], flush=True)
    if sources != manifest():
        raise ValueError("source digests changed during qualification")
    report = dict(**config, probes=probes, tasks=results,
                  evaluations=sum(t["evaluations"] for t in results.values()),
                  inputs=sum(t["inputs"] for t in results.values()))
    freeze(root / "report.json", (json.dumps(report, sort_keys=True, indent=2)+"\n").encode())
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--seed", action="append", type=int)
    parser.add_argument("--count", type=int, default=100)
    args = parser.parse_args()
    os.umask(0o077)
    result = qualify(args.name, args.seed or [17], args.count)
    print(result["evaluations"], "development comparisons. No live model sessions.")
