"""Repeatable boundary-heavy inputs, partitioned by content before any scoring."""
import hashlib
import random
from run_store import canonical

SIZE = 192
SCREEN = 64
SEED = '2026-12-16-crosscheck-v1'


def draw(key, rng):
    ri, pick = rng.randint, rng.choice

    def series(n=14):
        return [ri(-8, 8) for _ in range(ri(0, n))]

    if key == 'boltons-ordered-window':
        seq = series(40)
        return dict(values=seq, exclude=pick(seq+[99]), start=pick([None,0,ri(-40,40)]),
                    stop=pick([None,ri(-40,40)]), step=ri(1,5))
    if key == 'boltons-progression':
        start, stop = ri(-40,40), ri(-40,40)
        stride = pick([1,2,3,4,ri(1,40)]) * (-1 if start > stop else 1)
        return dict(start=start/4, stop=stop/4, step=stride/4)
    if key == 'boltons-snapshot-match':
        entries = [[pick('abcdef'),ri(-100,100)] for _ in range(ri(0,25))]
        snap = dict(entries)
        if snap and ri(0,1):
            k = pick(list(snap))
            snap[k] = 1 if snap[k] == 0 else -snap[k]
        if not ri(0,5):
            snap['g'] = 8
        return dict(entries=entries, snapshot=snap)
    if key == 'boltons-ordered-merge':
        return dict(initial=series(),batches=[series(10) for _ in range(ri(0,8))])
    if key == 'humanize-mixed-fraction':
        base = ri(0,9999)
        return pick([-1,1])*(base+pick([0,0.99999,0.00001,0.7,ri(1,9999)/10000]))
    if key == 'humanize-metric-display':
        while True:
            n = pick([ri(1,999999999), 10**ri(3,9)-ri(1,4), ri(1,99999)])
            quantum = 10**max(0,len(str(n))-3)
            if (n % quantum)*2 != quantum:
                return n*pick([-1,1])
    if key == 'iters-residue-groups':
        m = ri(1,20)
        return [series(24),m,[ri(0,m-1) for _ in range(ri(0,20))]]
    if key == 'iters-stream-commands':
        return [series(),pick([0,0,1,ri(2,50)]),
                [pick(['read','peek','has']) for _ in range(ri(0,30))]]
    if key == 'iters-progression-slice':
        step = pick([-4,-2,-1,1,2,4])
        start, stop = sorted([ri(-100,100),ri(-100,100)], reverse=step<0)
        bound = lambda: pick([None,0,ri(-100,100)])
        return [[start,stop,step],[bound(),bound(),pick([None,-3,-2,-1,1,2])]]
    if key == 'iters-selection-rank':
        pool = [pick([None,ri(0,20),ri(0,3)]) for _ in range(ri(0,8))]
        reuse = bool(ri(0,1))
        n = ri(0,5)
        if pool and ri(0,1):
            idx = (rng.choices(range(len(pool)),k=n) if reuse else
                   rng.sample(range(len(pool)),min(n,len(pool))))
            chosen = [pool[i] for i in sorted(idx)]
        else:
            chosen = [pick(pool+[None,ri(0,20)]) for _ in range(n)]
        return [pool,chosen,reuse]
    if key == 'packaging-prefix':
        epoch = pick(['','0!',str(ri(1,99))+'!'])
        prefix = str(ri(0,99))+'.'+str(ri(0,99))
        other = pick([epoch,epoch,''])
        return [epoch+prefix+'.0'*ri(0,3),other+prefix+pick(['','.0','.'+str(ri(1,99))])]
    if key == 'packaging-select':
        base = str(ri(0,99))+'.'+str(ri(0,99))
        versions = [pick([base,str(ri(0,99)),base+'.0'])+pick(['','','a1','b2'])
                    for _ in range(ri(1,8))]
        return [pick(['','>='+base]),versions,bool(ri(0,1))]
    core = '.'.join(str(pick([0,ri(0,99)])) for _ in range(3))
    suffix = lambda: pick(['','-beta','-rc.1','-rc.A','-3','-a','-4.3','-A','-12'])
    build = lambda: pick(['','+dev.2','+ci'])
    if key == 'semver-release-selection':
        return [core+suffix()+build(),pick(['major','minor','patch'])]
    if key == 'semver-version-precedence':
        other = pick([core,core,core,'2.0.0'])
        return [core+suffix()+build(),other+suffix()+build()]
    raise KeyError(key)


def sample(key, block, excluded):
    """Block -1 is for screening. No identical serialized input can cross this split."""
    rng = random.Random(f'{SEED}/{key}/{block}')
    seen = set(excluded)
    cases = []
    n = SCREEN if block == -1 else SIZE
    for _ in range(100*n):
        case = draw(key, rng)
        data = canonical(case)
        if data in seen or (hashlib.sha256(data).digest()[0] < 64) != (block == -1):
            continue
        seen.add(data)
        cases.append(case)
        if len(cases) == n:
            return cases
    raise ValueError('insufficient unique cases for '+key)
