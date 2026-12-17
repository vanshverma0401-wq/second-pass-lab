"""Portable replay of the offline parser repair trial. No model, no network, no WASI guest.

The recorded trial (docs/repair/protocol.md) ran inside the pinned WebAssembly guest and read the
saved reviews from a private run folder, so it cannot be repeated from a clean copy. This module
repeats the part that needs neither: it rebuilds the ten parser programs the trial compared (four
pinned python-dotenv snapshots plus the hand-written patch candidates), runs the trial's own
generated inputs through each of them in an ordinary Python subprocess, and counts mismatches
against the trial's independent specification check.

    python3 -B -m repair.quick          first 16 blocks, a few seconds
    python3 -B -m repair.quick --full   all 1,944 blocks, a few minutes

Any other count (--blocks N) runs but is reported as not compared and exits with status 2,
because no frozen reference values exist for it.

The default run is compared with counts and output digests taken from the first 16 blocks of the
frozen block chain. The full run is compared with the totals in docs/repair/results.json. Only
upstream library code and hand-written patches are executed. No reviewer or model output is run.
Which patch each feedback route selected is recorded in docs/repair/quick-check.json. That
selection used the saved reviews, which stay private, so it is reported here and not recomputed.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from natural import dotenv
from pilot_live import fingerprint
from repair.check import reference
from repair.trial import FILE, cases, variants
from run_store import canonical

SNAPSHOTS = Path('third_party/python-dotenv')
DOCS = Path('docs/repair')
KINDS = ('dotenv-first', 'dotenv-records', 'compat')
BLOCK = 128
DRIVER = """
import sys, json
sys.path.insert(0, sys.argv[1])
from solution import solve
for line in sys.stdin:
    try:
        print(json.dumps(solve(json.loads(line)), allow_nan=False, ensure_ascii=True))
    except Exception as error:
        print(json.dumps({'exception': type(error).__name__}))
"""


def programs():
    """Rebuild every program named in the frozen plan and check each against its recorded hash."""
    expected = json.loads((DOCS/'quick-check.json').read_bytes())
    adapters = {'dotenv-'+d['name']: d['adapter'] for d in dotenv.CASES}
    built = {}
    for task in ('dotenv-first', 'dotenv-records'):
        for side in ('before', 'after'):
            text = (SNAPSHOTS/f"{task.split('-')[1]}-{side}"/'parser.py').read_text(encoding='utf-8-sig')
            source = {FILE: text, 'solution.py': adapters[task]}
            for code, files in variants(source, task):
                name = f"{task}_{side}_{code or 'base'}"
                if name in expected['sources']:
                    if fingerprint(files) != expected['sources'][name]:
                        raise ValueError('program differs from the frozen plan: '+name)
                    built[name] = files
    if built.keys() != expected['sources'].keys():
        raise ValueError('missing program')
    return built


def execute(files, inputs):
    """Run one program over all inputs in a separate interpreter with isolated import paths."""
    with TemporaryDirectory(prefix='spl-quick-') as tmp:
        task = Path(tmp)/'task'
        for name, text in files.items():
            dest = task/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text, encoding='utf-8')
        driver = Path(tmp)/'driver.py'
        driver.write_text(DRIVER)
        stream = ''.join(json.dumps(x, allow_nan=False)+'\n' for x in inputs)
        raw = subprocess.run([sys.executable, '-I', '-B', str(driver), str(task)], input=stream,
                             capture_output=True, text=True, check=True, cwd=tmp).stdout
    out = [json.loads(line) for line in raw.splitlines()]
    if len(out) != len(inputs):
        raise ValueError('incomplete output')
    return out


def replay(blocks):
    built = programs()
    misses, totals, digests = Counter(), Counter(), {}
    for kind in KINDS:
        inputs = [x for index in range(blocks) for x in cases(index, kind)]
        task = 'dotenv-records' if kind == 'compat' else kind
        wanted = [canonical(reference(task, x)) for x in inputs]
        for name, files in sorted(built.items()):
            if not name.startswith('dotenv-first' if kind == 'compat' else kind):
                continue
            actual = execute(files, inputs)
            key = kind+'/'+name
            totals[key] = len(inputs)
            misses[key] = sum(canonical(o) != y for o, y in zip(actual, wanted, strict=True))
            prints = [fingerprint(actual[i:i+BLOCK]) for i in range(0, len(actual), BLOCK)]
            digests[key] = hashlib.sha256(''.join(prints).encode()).hexdigest()
    return dict(blocks=blocks, evaluations=sum(totals.values()), misses=dict(misses),
                totals=dict(totals), outputs=digests)


def check(result):
    """Compare a replay with the frozen evidence. Return a list of differences."""
    problems = []
    quick = json.loads((DOCS/'quick-check.json').read_bytes())
    full = json.loads((DOCS/'results.json').read_bytes())['summary']
    if result['blocks'] == quick['blocks']:
        for field in ('misses', 'outputs'):
            if result[field] != quick[field]:
                problems.append('first blocks differ from the frozen chain: '+field)
    elif result['blocks'] == full['blocks']:
        for field in ('misses', 'totals'):
            if result[field] != full[field]:
                problems.append('totals differ from docs/repair/results.json: '+field)
        if result['evaluations'] != full['evaluations']:
            problems.append('evaluation count differs')
    else:
        problems.append('no frozen reference for this number of blocks')
    return problems


def verdict(result):
    """Add the comparison to a replay. A block count without frozen reference values is reported
    as not compared (matches_frozen_evidence is null), never as a match."""
    quick = json.loads((DOCS/'quick-check.json').read_bytes())
    full = json.loads((DOCS/'results.json').read_bytes())['summary']
    if result['blocks'] not in (quick['blocks'], full['blocks']):
        return dict(result, compared_with_frozen_evidence=False, matches_frozen_evidence=None, problems=[],
                    note=f"No frozen reference exists for a block count of {result['blocks']}. Nothing was verified. "
                         f"Use {quick['blocks']} (default) or {full['blocks']} (--full).")
    problems = check(result)
    return dict(result, compared_with_frozen_evidence=True, matches_frozen_evidence=not problems,
                problems=problems)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--full', action='store_true', help='replay all recorded blocks')
    parser.add_argument('--blocks', type=int,
                        help='replay this many blocks; only the default and the full count are compared')
    args = parser.parse_args()
    full = json.loads((DOCS/'results.json').read_bytes())['summary']
    quick = json.loads((DOCS/'quick-check.json').read_bytes())
    if args.blocks is not None and (args.full or not 1 <= args.blocks <= full['blocks']):
        parser.error(f"--blocks takes 1 to {full['blocks']} and cannot be combined with --full")
    blocks = args.blocks or (full['blocks'] if args.full else quick['blocks'])
    report = verdict(replay(blocks))
    print(json.dumps(report, indent=2, sort_keys=True))
    if report['problems']:
        sys.exit(1)
    if not report['compared_with_frozen_evidence']:
        sys.exit(2)  # ran, but nothing was verified


if __name__ == '__main__':
    main()
