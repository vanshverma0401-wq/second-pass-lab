"""Verify the timed receipts and report natural decisions separately from controls."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import os

from crosscheck import trial
from crosscheck.alternate import check
from crosscheck.generate import sample, SIZE
from crosscheck.decisions import ARMS
from pilot_live import fingerprint
from run_store import canonical, freeze


def losses(counts, side, change):
    # Count the same paired inputs once. A reversal swaps repairs and regressions.
    original = (side == 'before') != change
    return counts['unchanged_fail'] + counts['repair' if original else 'regression']


def compare(totals, rows, first='verified', second='all'):
    by_review,by_task,changed = Counter(),Counter(),set()
    accepted = Counter()
    for key, group in rows.items():
        delta = 0
        for review in group:
            picks = review['accept']
            accepted.update(k for k in ARMS if picks[k])
            if picks[first] != picks[second]:
                changed.add(key)
            diff = (losses(totals[key],review['side'],picks[first])
                    - losses(totals[key],review['side'],picks[second]))
            delta += diff
            by_review['better' if diff<0 else 'worse' if diff>0 else 'tie'] += 1
        by_task['better' if delta<0 else 'worse' if delta>0 else 'tie'] += 1
    return dict(changed_pairs=sorted(changed),
                changed_decisions=sum(r['accept'][first]!=r['accept'][second]
                                      for group in rows.values() for r in group),
                by_review=by_review,by_pair=by_task,accepted={a:accepted[a] for a in ARMS})


def recheck(root,plan,totals,blocks,excluded):
    # Each exact input is identified by its entire SHA-256 digest, within pair.
    # Walk one pair at a time to bound memory. Check every stored label and
    # generated case digest. Recompute the category totals from the raw strings.
    distinct = {}
    witnesses = {}
    for k in plan['paired']:
        seen,unique,events = {},Counter(),Counter()
        screen = {canonical(x) for x in sample(k,-1,excluded[k])}
        for block in blocks:
            row = block['rows'][k]
            xs = sample(k,block['index'],excluded[k])
            if len(xs)!=SIZE or fingerprint(xs)!=row['inputs']:
                raise ValueError('generator replay')
            if fingerprint([check(k,x) for x in xs])!=row['expected']:
                raise ValueError(('alternate answer disagrees', k, block['index']))
            keys = [canonical(x) for x in xs]
            if len(set(keys))!=SIZE or (screen | excluded[k]).intersection(keys):
                raise ValueError('overlap')
            for i,(data,flag) in enumerate(zip(keys,row['state'],strict=True)):
                ident = sha256(data).digest()
                state = trial.CATEGORIES[int(flag)]
                events[state] += 1
                if ident in seen:
                    if seen[ident] != state:
                        raise ValueError('inconsistent repeat')
                else:
                    seen[ident] = state
                    unique[state] += 1
                if flag == '1' and k not in witnesses:
                    sample_ = row['witness']['regression']
                    if (data != canonical(sample_['case']) or
                            canonical(check(k,xs[i]))!=canonical(sample_['expected']) or
                            canonical(sample_['before'])!=canonical(sample_['expected']) or
                            canonical(sample_['after'])==canonical(sample_['expected'])):
                        raise ValueError('regression witness')
                    witnesses[k] = dict(block=block['index'],position=i,**sample_)
        if events!=totals[k]:
            raise ValueError('event counts')
        distinct[k] = dict(unique)
        print('verified',k,len(seen),flush=True)
    return distinct,witnesses


def audit(root=trial.ROOT):
    saved = trial.read(root/'plan.json')
    receipt = trial.read(root/'summary.json')
    if not receipt.get('finished') or receipt['nanoseconds'] < 7200*10**9:
        raise ValueError('incomplete evaluation')
    plan, programs, excluded = trial.protocol()
    plan['started'] = saved['started']
    if canonical(saved)!=canonical(plan):
        raise ValueError('plan replay')
    count, elapsed, head, totals = trial.restore(root,plan)
    reconstructed = trial.summary(plan,count,elapsed,head,totals)
    if canonical(reconstructed)!=canonical(receipt):
        raise ValueError('summary mismatch')
    blocks = [trial.read(root/'blocks'/f'{i:06}.json') for i in range(count)]
    last = datetime.fromisoformat(plan['started'])
    for block in blocks:
        t0, t1 = (datetime.fromisoformat(block[k]) for k in ('start','end'))
        if not last<=t0<t1 or abs((t1-t0).total_seconds()-block['ns']/1e9)>1:
            raise ValueError('timing discontinuity')
        last = t1
    probes = sorted({0,count//2,count-1})
    for i in probes:
        if canonical(trial.evaluate(programs,excluded,i))!=canonical(blocks[i]['rows']):
            raise ValueError(('guest replay',i))
        print('guest replay',i,flush=True)
    distinct,witnesses = recheck(root,plan,totals,blocks,excluded)
    rows = {k:g['rows'] for k,g in plan['paired'].items()}
    controls = {k:[dict(side='after', **g['control'])]
                for k,g in plan['paired'].items() if g['control']}
    decisions = Counter(item['decision'] for group in rows.values()
                        for r in group for item in r['evidence'])
    if (sum(sum(v.values()) for v in totals.values()) * 2 != receipt['evaluations']
            or sum(map(len,rows.values()))!=56):
        raise ValueError('population')
    return dict(protocol=plan['protocol'],start=plan['started'],end=blocks[-1]['end'],
                summary=receipt,review_verdicts=decisions,
                reviews=rows,controls=controls,distinct=distinct,
                regression_witness=witnesses,guest_replay=probes,
                verified_vs_all=compare(totals,rows),
                verified_vs_none=compare(totals,rows,'verified','none'),
                screened_vs_verified=compare(totals,rows,'screened','verified'),
                control_only=compare(totals,controls),
                post_lock_checks={'alternate_expectations':receipt['evaluations']//2,
                                  'distinct_task_inputs':sum(sum(c.values()) for c in distinct.values())})


if __name__ == '__main__':
    os.umask(0o077)
    with trial.exclusive():
        result = audit()
        freeze(trial.ROOT/'audit.json',canonical(result))
        freeze(trial.DOCS/'results.json',json.dumps(result,sort_keys=True,indent=2).encode()+b'\n')
        print('audited',fingerprint(result),flush=True)
