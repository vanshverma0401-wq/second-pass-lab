"""Post-lock cross-check on the generated subset only. Never used to choose a change.

These functions intentionally accept data only from the bounded case generator.
They are alternate calculations by the same developer, not independent human review.
"""
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from math import comb
from collections import deque


def _version(text):
    core, _, suffix = text.partition('+')[0].partition('-')
    return [int(z) for z in core.split('.')], suffix


def _compare(x, y):
    return (x > y) - (x < y)


def _precedence(left, right):
    a, first = _version(left)
    b, second = _version(right)
    if a != b:
        return _compare(a,b)
    if not (first and second):
        return _compare(not first,not second)
    p,q = first.split('.'),second.split('.')
    for u,v in zip(p,q):
        if u == v:
            continue
        if u.isnumeric() != v.isnumeric():
            return -1 if u.isnumeric() else 1
        return _compare(int(u),int(v)) if u.isnumeric() else _compare(u,v)
    return _compare(len(p),len(q))


def _rank(pool, chosen, reuse):
    # Greedy earliest feasible indices give the first lexicographic tuple.
    # Count the skipped subtrees combinatorially, without enumerating them.
    start = rank = 0
    for pos, value in enumerate(chosen):
        remaining = len(chosen) - pos - 1
        for i in range(start,len(pool)):
            if pool[i] == value:
                start = i if reuse else i + 1
                break
            count = len(pool) - i - 1
            rank += comb(count + (remaining if reuse else 0), remaining)
        else:
            return None
    return rank


def _metric(watts):
    # Fixed-point round the unscaled amount with Decimal, then repeatedly rescale.
    n = Decimal(abs(watts))
    n = n.quantize(Decimal(1).scaleb(n.adjusted()-2), rounding=ROUND_HALF_UP)
    level = 0
    while n >= 1000:
        n /= 1000
        level += 1
    prefix = '-' if watts < 0 else ''
    return prefix + format(n, f'.{2-n.adjusted()}f') + ' ' + ['W','kW','MW','GW'][level]


def _dotted(s):
    return [int(x) for x in s.split('.')] + [0]*(4-s.count('.'))


def check(key,x):
    if key == 'boltons-ordered-merge':
        result = []
        for row in [x['initial']] + x['batches']:
            for item in row:
                if item not in result:
                    result.append(item)
        return result
    if key == 'boltons-ordered-window':
        items = []
        for item in x['values']:
            if item != x['exclude'] and item not in items:
                items.append(item)
        start,stop,step = slice(x['start'],x['stop'],x['step']).indices(len(items))
        return [items[i] for i in range(start,stop,step)]
    if key == 'boltons-snapshot-match':
        target = x['snapshot']
        if set(target) != {k for k,v in x['entries']}:
            return False
        return all(next(v for k,v in reversed(x['entries']) if k == key_) == value
                   for key_,value in target.items())
    if key == 'boltons-progression':
        result = []
        val = x['start']
        for _ in range(80):
            if x['step']*(x['stop']-val) <= 0:
                break
            result.append(float(val))
            val += x['step']
        return result
    if key == 'iters-progression-slice':
        (start,stop,step),selection = x
        indices = slice(*selection).indices(len(range(start,stop,step)))
        return [start + i*step for i in range(*indices)]
    if key == 'iters-selection-rank':
        return _rank(*x)
    if key == 'iters-residue-groups':
        values, modulus, queries = x
        residues = [divmod(v,modulus)[1] for v in values]
        return [[i in residues for i in queries],
                [[r,[v for v,t in zip(values,residues) if t == r]] for r in sorted(set(residues))]]
    if key == 'iters-stream-commands':
        queue = deque(x[0])
        output = []
        for cmd in x[2]:
            if cmd == 'has':
                output.append(bool(queue))
            elif not queue:
                output.append(None)
            else:
                output.append(queue.popleft() if cmd == 'read' else queue[0])
        return [output,list(queue)]
    if key == 'packaging-prefix':
        (e,_,left),(f,_,right) = (v.rpartition('!') for v in x)
        n = left.count('.') + 1
        return int(e or 0)==int(f or 0) and _dotted(left)[:n]==_dotted(right)[:n]
    if key == 'packaging-select':
        spec,versions,allow = x
        out = []
        for i,text in enumerate(versions):
            base = text.split('b')[0].split('a')[0]
            if base != text and not allow:
                continue
            if spec:
                diff = _compare(_dotted(base),_dotted(spec[2:]))
                if diff < 0 or (diff == 0 and text != base):
                    continue
            out.append(i)
        return out
    if key == 'humanize-metric-display':
        return _metric(x)
    if key == 'humanize-mixed-fraction':
        # Same standard-library approximation required by the brief, on the whole input.
        f = Fraction(float(x)).limit_denominator(1000)
        if f.denominator == 1 or abs(f) < 1:
            return str(f)
        return str(int(f)) + ' ' + str(abs(f-int(f)))
    if key == 'semver-release-selection':
        parts, pre = _version(x[0])
        j = {'major':0,'minor':1,'patch':2}[x[1]]
        if not pre or sum(parts[j+1:]) > 0:
            parts[j] += 1
            for i in range(j+1,3):
                parts[i] = 0
        return '%d.%d.%d' % tuple(parts)
    if key == 'semver-version-precedence':
        return _precedence(*x)
    raise KeyError(key)
