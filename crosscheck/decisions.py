"""Lock all routing and patch choices without seeing any evaluation outcomes."""
import hashlib
import json
from collections import Counter, defaultdict
from crosscheck.generate import sample
from crosscheck.oracle import reference, Unsupported
from natural import bank, live, score, verify
from pilot_live import fingerprint
from run_store import canonical, open_run

SIDES = ('before','after')
ARMS = ('none','all','verified','screened')


def verdict(key, claim, actual, repeat):
    try:
        expected = reference(key, claim['case'])
    except Unsupported:
        return 'abstain'
    if canonical(actual) != canonical(repeat):
        return 'unstable'
    if canonical(expected) != canonical(claim['expected']):
        return 'wrong_expected'
    return 'passes' if canonical(expected) == canonical(actual) else 'confirmed'


def choose(items, regressions):
    # Items hold typed comparisons with the current and proposed output.
    def accept(kept):
        return bool(kept) and all(i['new'] for i in kept) and any(not i['old'] for i in kept)
    filtered = accept([i for i in items if i['decision'] == 'confirmed'])
    return dict(none=False, all=accept(items), verified=filtered,
                screened=filtered and regressions == 0)


def archives():
    cfg = live.snapshot()
    with open_run(live.NAME, cfg, True) as (store, history):
        records, answers, _ = verify.audit(store, history, cfg)
    ledger = json.loads((bank.ROOT/'wave1.json').read_bytes())
    if len(records) != 64 or ledger['configuration_sha256'] != fingerprint(cfg):
        raise ValueError('archived cohort')
    groups = defaultdict(list)
    for job, row, record, answer in zip(cfg['plan']['jobs'][:64], ledger['rows'],
                                        records, answers, strict=True):
        if (any(row[k] != job[k] for k in ('key','stack','job_id','label'))
                or row['job_id'] != record['job_id']
                or row['reply_sha256'] != hashlib.sha256(answer.encode()).hexdigest()):
            raise ValueError('receipt drift')
        if not row['key'].startswith('dotenv-'):
            claims = score.decode(answer)
            if claims is None:
                raise ValueError('invalid review')
            groups[row['key']].append((row,claims))
    if len(groups) != 14:
        raise ValueError('missing historical pair')
    return groups


def prepare():
    groups = archives()
    pool = bank.catalog()
    plan, programs, excluded = {}, {}, {}
    for key in sorted(groups):
        reviews = groups[key]
        if Counter((r['label'], r['stack']) for r,_ in reviews) != Counter(
                (side,stack) for side in SIDES for stack in ('claude','codex')):
            raise ValueError('unbalanced records')
        d = pool[key]
        meta = live.admitted(key)
        src = {s:bank.sources(d,s) for s in SIDES}
        hashes = {s:fingerprint(src[s]) for s in SIDES}
        if (meta['definition'] != fingerprint(d) or
                any(meta['versions'][s]['sources'] != hashes[s] for s in SIDES)):
            raise ValueError('source drift')
        programs[key] = src
        qualification = d['visible'] + d['hidden']
        for x,y in qualification:
            if canonical(reference(key,x)) != canonical(y):
                raise ValueError('contract mismatch')
        cases = [c['case'] for _,cs in reviews for c in cs]
        seen = {canonical(x) for x in cases}
        cases += [x for x,_ in qualification]
        excluded[key] = {canonical(x) for x in cases}
        challenge = sample(key,-1,excluded[key])
        truth = [canonical(reference(key,x)) for x in challenge]
        outputs, repeats, screened = {}, {}, {}
        for s in SIDES:
            outputs[s] = bank.execute(src[s],cases)
            repeats[s] = bank.execute(src[s],cases)
            if canonical(outputs[s]) != canonical(repeats[s]):
                raise ValueError('unstable example')
            screened[s] = bank.execute(src[s],challenge)
        n = len(cases)-len(qualification)
        for i in range(n,n+len(d['visible'])):
            if any(canonical(outputs[s][i]) != canonical(qualification[i-n][1]) for s in SIDES):
                raise ValueError('visible checks failed')
        # Keep a single distinct false demand when the old answer is a value,
        # never a serialized exception. This is an artificial negative control.
        false_item = None
        for i in range(n+len(d['visible']),len(cases)):
            old, new = outputs['before'][i], outputs['after'][i]
            if (canonical(cases[i]) not in seen and type(old) is not dict
                    and canonical(old) != canonical(new) and canonical(new) == canonical(qualification[i-n][1])):
                false_item = (i,dict(case=cases[i],expected=old))
                break
        ok = {s:[canonical(a)==b for a,b in zip(screened[s],truth,strict=True)] for s in SIDES}
        risks = {s:sum(a and not b for a,b in zip(ok[s],ok[t],strict=True))
                 for s,t in (SIDES, SIDES[::-1])}

        def evidence(side, i, c):
            other = 'before' if side == 'after' else 'after'
            old = outputs[side][i]
            expected = canonical(c['expected'])
            return dict(decision=verdict(key,c,old,repeats[side][i]), old=canonical(old)==expected,
                        new=canonical(outputs[other][i])==expected)

        rows = []
        offset = 0
        for r,cs in reviews:
            side = r['label']
            facts = [evidence(side,offset+i,c) for i,c in enumerate(cs)]
            offset += len(cs)
            rows.append(dict(job=r['job_id'],stack=r['stack'],side=side,receipt=r['reply_sha256'],
                             evidence=facts,accept=choose(facts,risks[side])))
        if offset != n:
            raise ValueError('claim count')
        control = None
        if false_item is not None:
            i,c = false_item
            fact = evidence('after',i,c)
            if fact != dict(decision='wrong_expected',old=False,new=True):
                raise ValueError('bad negative control')
            control = dict(case_sha256=fingerprint(c['case']), decision=fact['decision'],
                           accept=choose([fact],risks['after']))
        plan[key] = dict(sources=hashes,screen=fingerprint([challenge,screened,[x.decode() for x in truth]]),
                         risks=risks,exclude=fingerprint(sorted(x.hex() for x in excluded[key])),
                         rows=rows,control=control)
    return plan, programs, excluded
