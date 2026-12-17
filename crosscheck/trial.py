"""Offline, checkpointed paired evaluation. No model invocations."""
import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
import time

from crosscheck.decisions import prepare, SIDES
from crosscheck.generate import sample, SIZE, SCREEN, SEED
from crosscheck.oracle import reference
from natural import bank, live
from pilot_live import fingerprint
from run_store import canonical, freeze, read_private

SECONDS = 7200
CATEGORIES = ('unchanged_pass', 'regression', 'repair', 'unchanged_fail')
ROOT = Path('run-v11-crosscheck')
DOCS = Path('docs/crosscheck')


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def source_lock():
    files = [Path('crosscheck')/name for name in ('__init__.py','decisions.py','generate.py','oracle.py','trial.py')]
    files += [DOCS/'protocol.md',bank.ROOT/'wave1.json']
    return {**live.snapshot()['sources'], **{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}


def protocol():
    locked = source_lock()
    paired, programs, excluded = prepare()
    if source_lock() != locked:
        raise ValueError('sources changed during preparation')
    return dict(protocol='0.7', paired=paired, source=locked, duration=SECONDS,
                size=SIZE, screen=SCREEN, seed=SEED, live_sessions=0, python=sys.version), programs, excluded


def score_pair(key, src, cases):
    truth = [reference(key,x) for x in cases]
    outputs = {s:bank.execute(src[s],cases) for s in SIDES}
    state = []
    witness = {}
    for x,y,a,b in zip(cases,truth,outputs['before'],outputs['after'],strict=True):
        i = (2 * (canonical(a)!=canonical(y))) + (canonical(b)!=canonical(y))
        state.append(str(i))
        if i in (1,2) and CATEGORIES[i] not in witness:
            witness[CATEGORIES[i]] = dict(case=x,expected=y,before=a,after=b)
    return dict(inputs=fingerprint(cases),expected=fingerprint(truth),outputs=fingerprint(outputs),
                state=''.join(state),witness=witness)


def evaluate(programs, excluded, number):
    rows = {}
    for key in sorted(programs):
        xs = sample(key,number,excluded[key])
        rows[key] = score_pair(key,programs[key],xs)
    return rows


def account(totals, rows):
    if set(totals) != set(rows):
        raise ValueError('task drift')
    for k, result in rows.items():
        state = result['state']
        if len(state)!=SIZE or set(state)-set('0123'):
            raise ValueError('bad event count')
        totals[k].update(CATEGORIES[int(s)] for s in state)


def read(path):
    return json.loads(read_private(path))


def restore(root, plan):
    proof = fingerprint(plan)
    elapsed = count = 0
    totals = {k:Counter() for k in plan['paired']}
    for index, path in enumerate(sorted((root/'blocks').glob('*.json'))):
        if path.name != f'{index:06}.json':
            raise ValueError('missing block')
        block = read(path)
        if block['previous'] != proof or index != block['index'] or block['ns'] <= 0:
            raise ValueError('broken chain')
        if elapsed >= plan['duration'] * 10**9:
            raise ValueError('extra block')
        account(totals, block['rows'])
        elapsed += block['ns']
        proof = fingerprint(block)
        count += 1
    return count, elapsed, proof, totals


def summary(plan, count, elapsed, proof, totals):
    return dict(plan=fingerprint(plan), head=proof, blocks=count, nanoseconds=elapsed,
                finished=elapsed >= plan['duration']*10**9, totals=totals,
                evaluations=count*len(totals)*plan['size']*2)


@contextmanager
def exclusive():
    # A single process for smoke tests, timed execution or replay.
    with open('crosscheck/__init__.py','rb') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def run(resume=False):
    os.umask(0o077)
    with exclusive():
        if not resume:
            ROOT.mkdir(mode=0o700)
            (ROOT/'blocks').mkdir()
        if (ROOT/'STOP').exists():
            raise ValueError('stop marker')
        plan, programs, excluded = protocol()
        if resume:
            saved = read(ROOT/'plan.json')
            plan['started'] = saved['started']
            if canonical(plan)!=canonical(saved):
                raise ValueError('plan changed')
        else:
            plan['started'] = stamp()
            freeze(ROOT/'plan.json',canonical(plan))
        count, elapsed, proof, totals = restore(ROOT,plan)
        print('locked',stamp(),fingerprint(plan),'completed blocks',count,flush=True)
        while True:
            info = summary(plan,count,elapsed,proof,totals)
            temp = ROOT/'progress.tmp'
            temp.write_bytes(canonical(dict(info,updated=stamp())))
            temp.replace(ROOT/'progress.json')
            if count == 1 or count % 25 == 0 or info['finished']:
                print(count,round(elapsed/1e9,2),info['evaluations'],stamp(),flush=True)
            if info['finished']:
                freeze(ROOT/'summary.json',canonical(info))
                return
            if (ROOT/'STOP').exists() or source_lock()!=plan['source']:
                raise ValueError('stop or changed sources')
            start_time = stamp()
            start = time.monotonic_ns()
            rows = evaluate(programs,excluded,count)
            ns = time.monotonic_ns()-start
            block = dict(index=count,previous=proof,rows=rows,ns=ns,start=start_time,end=stamp())
            account(totals,rows)
            freeze(ROOT/'blocks'/f'{count:06}.json',canonical(block))
            proof = fingerprint(block)
            count += 1
            elapsed += ns


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--resume',action='store_true')
    run(**vars(parser.parse_args()))
