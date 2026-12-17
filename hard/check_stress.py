"""Additional deterministic boundary checks on closed submissions, excluded from scoring."""
import json
from pathlib import Path
import sys

from hard.live import NAME, load_records, open_run, snapshot, fingerprint
from hard.suites import TASKS, bank, differences, oracle, spec
from hard.stress import cases
from hard.replay import render
from pilot.packages import encode, sha


def check(records):
    out = {}
    for task in TASKS:
        questions = cases(task)
        frozen = {encode(c) for suite in bank(task).values() for c, _ in suite}
        keys = set(map(encode, questions))
        if len(keys) != 128 or keys & frozen:
            raise ValueError('overlap ' + task)
        pairs = [(c, oracle(task, c)) for c in questions]
        if differences(task, spec(task).REFERENCE, pairs):
            raise ValueError('reference disagreement')
        results = {}
        for writer in ('codex','claude'):
            key = f'{task}/{writer}/'
            draft = records[key+'D']
            digest = draft['candidate_sha256']
            if any(records[key+a]['candidate_sha256'] != digest for a in ('R','S','SF','X','XF')):
                raise ValueError('assumption of unchanged code failed')
            results[writer] = dict(candidate_sha256=digest, mismatches=differences(task,draft['value'],pairs))
        out[task]=dict(n=len(keys), bank_sha256=fingerprint(pairs), reference_mismatches=0,
                       overlap=0, drafts=results)
        print(task, [r['mismatches'] for r in results.values()], flush=True)
    return dict(status='Post hoc only. Excluded from the frozen analysis and extension decision.',
                generator_sha256=sha(Path('hard/stress.py').read_bytes()), tasks=out)


if __name__ == '__main__':
    if sys.argv[1:] not in ([],['--export']):
        raise SystemExit('Use --export for first creation only.')
    with open_run(NAME,snapshot(),True) as (store,history):
        data=load_records(store,history)
        if len(data)!=68:
            raise ValueError('not closed')
        evidence=render(check(data))
    target=Path('docs/hard/v06-extra-checks.json')
    if sys.argv[1:] and not target.exists():
        with target.open('xb') as f:
            f.write(evidence)
    if target.read_bytes()!=evidence:
        raise ValueError('saved evidence differs')
