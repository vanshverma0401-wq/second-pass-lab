"""Bounded executable contracts for the 14 non-parser pairs. No historical imports."""
from fractions import Fraction
from itertools import combinations, combinations_with_replacement
import re


class Unsupported(ValueError):
    """Outside our checker's grammar. Withhold judgment."""


def require(condition):
    if not condition:
        raise Unsupported()


def integer(x, low, high):
    return type(x) is int and low <= x <= high


def array(x, limit):
    return type(x) is list and len(x) <= limit


def numbers(xs, limit, bound=100):
    return array(xs, limit) and all(integer(x, -bound, bound) for x in xs)


def release(text, allow_pre=False):
    require(type(text) is str and len(text) <= 18)
    m = re.fullmatch(r'([0-9]{1,2}(?:\.[0-9]{1,2}){0,4})([ab][0-9]{1,2})?', text)
    require(m and (allow_pre or not m[2]))
    parts = tuple(map(int, m[1].split('.')))
    return parts, bool(m[2])


def pep_prefix(x):
    require(type(x) is str and len(x) <= 17)
    epoch, bang, tail = x.rpartition('!')
    require(not bang or re.fullmatch('[0-9]{1,2}', epoch))
    return int(epoch or '0'), release(tail)[0]


def semver(s):
    require(type(s) is str and len(s) <= 64)
    number = '(?:0|[1-9][0-9]*)'
    token = '(?:' + number + '|[a-zA-Z]+)'
    suffix = token + r'(?:\.' + token + ')*'
    match = re.fullmatch(rf'({number}\.{number}\.{number})(?:-({suffix}))?(?:\+{suffix})?', s)
    require(match)
    prerelease = match[2]
    ids = tuple((0, int(t)) if t.isdigit() else (1, t)
                for t in prerelease.split('.')) if prerelease else ()
    return tuple(map(int, match[1].split('.'))), not ids, ids


def mixed(x):
    require(type(x) in (float, int) and -10000 <= x <= 10000)
    magnitude = abs(float(x))
    total = int(magnitude) + Fraction(magnitude - int(magnitude)).limit_denominator(1000)
    whole, remainder = divmod(total.numerator, total.denominator)
    pieces = [str(whole)] if whole or not remainder else []
    if remainder:
        pieces.append(f'{remainder}/{total.denominator}')
    return ('-' if x < 0 and total else '') + ' '.join(pieces)


def metric(x):
    require(integer(x, -999999999, 999999999) and x != 0)
    # Round once at the three-digit quantum in integer watts before choosing the unit.
    size = abs(x)
    quantum = 10 ** max(0, len(str(size)) - 3)
    n, remainder = divmod(size, quantum)
    require(remainder * 2 != quantum)
    rounded = (n + (2 * remainder > quantum)) * quantum
    digits = len(str(rounded)) - 1
    unit, digit = divmod(digits, 3)
    amount = rounded / 1000 ** unit
    return ('-' if x < 0 else '') + f'{amount:.{2-digit}f} ' + ('W','kW','MW','GW')[unit]


def ordered(key, x):
    require(type(x) is dict)
    if key == 'boltons-progression':
        require(set(x) == {'start','stop','step'})
        require(all(type(z) in (float, int) and -10 <= z <= 10 and int(z*4) == z*4
                    for z in x.values()))
        a, b, c = (int(x[k]*4) for k in ('start','stop','step'))
        require(c and (b-a)*c >= 0)
        return [i/4 for i in range(a,b,c)]
    if key == 'boltons-ordered-window':
        require(set(x) == {'values','exclude','start','stop','step'})
        require(numbers(x['values'], 40, 1000) and integer(x['exclude'], -1000, 1000))
        require(all(x[k] is None or integer(x[k], -40, 40) for k in ('start','stop')))
        require(integer(x['step'], 1, 5))
        seq = [v for v in dict.fromkeys(x['values']) if v != x['exclude']]
        return seq[x['start']:x['stop']:x['step']]
    if key == 'boltons-ordered-merge':
        require(set(x) == {'initial','batches'} and array(x['batches'], 8))
        batches = [x['initial'], *x['batches']]
        require(all(numbers(v,20) for v in batches))
        return list(dict.fromkeys(v for batch in batches for v in batch))
    require(key == 'boltons-snapshot-match' and set(x) == {'entries','snapshot'})
    require(array(x['entries'], 25) and type(x['snapshot']) is dict and len(x['snapshot']) <= 25)
    require(all(array(pair,2) and len(pair) == 2 for pair in x['entries']))
    for k, v in [*x['entries'], *x['snapshot'].items()]:
        require(type(k) is str and re.fullmatch('[a-z]{1,12}', k) and integer(v, -100,100))
    return dict(x['entries']) == x['snapshot']


def reference(key, x):
    if key == 'humanize-mixed-fraction':
        return mixed(x)
    if key == 'humanize-metric-display':
        return metric(x)
    if key.startswith('boltons-'):
        return ordered(key, x)
    require(type(x) is list)
    if key == 'packaging-prefix':
        require(len(x) == 2)
        e, left = pep_prefix(x[0])
        f, right = pep_prefix(x[1])
        return e == f and left == (right + (0,)*5)[:len(left)]
    if key == 'packaging-select':
        require(len(x) == 3)
        spec, versions, allow = x
        require(type(spec) is str and (spec == '' or spec.startswith('>=')))
        require(array(versions, 8) and versions and type(allow) is bool)
        minimum = release(spec[2:])[0] if spec else ()
        threshold = (minimum + (0,)*5)[:5]
        out = []
        for index, version in enumerate(versions):
            core, pre = release(version, True)
            normalized = (core + (0,)*5)[:5]
            if (allow or not pre) and (not spec or (normalized, not pre) >= (threshold, True)):
                out.append(index)
        return out
    if key == 'semver-version-precedence':
        require(len(x) == 2)
        left, right = map(semver, x)
        return (left > right) - (left < right)
    if key == 'semver-release-selection':
        fields = ['major','minor','patch']
        require(len(x) == 2 and x[1] in fields)
        core, final, _ = semver(x[0])
        pos = fields.index(x[1])
        if final or any(core[pos+1:]):
            core = core[:pos] + (core[pos]+1,) + (0,)*(2-pos)
        return '.'.join(map(str, core))
    if key == 'iters-progression-slice':
        require(len(x) == 2 and numbers(x[0], 3) and len(x[0]) == 3 and x[0][2])
        require(array(x[1], 3) and len(x[1]) == 3 and x[1][2] != 0)
        require(all(v is None or integer(v,-100,100) for v in x[1]))
        return list(range(*x[0]))[slice(*x[1])]
    require(len(x) == 3)
    a,b,c = x
    if key == 'iters-selection-rank':
        require(array(a,10) and array(b,10) and type(c) is bool)
        require(all(v is None or integer(v,0,20) for v in a+b))
        tuples = combinations_with_replacement if c else combinations
        return next((i for i,t in enumerate(tuples(a,len(b))) if list(t) == b), None)
    if key == 'iters-stream-commands':
        require(numbers(a,50) and integer(b,0,50) and array(c,30))
        require(all(v in ('read','peek','has') for v in c))
        idx, outputs = 0, []
        for command in c:
            active = idx < len(a)
            outputs.append(active if command == 'has' else (a[idx] if active else None))
            idx += int(active and command == 'read')
        return [outputs, a[idx:]]
    require(key == 'iters-residue-groups' and numbers(a,60) and integer(b,1,20))
    require(array(c,20) and all(integer(v,0,b-1) for v in c))
    groups = {}
    for v in a:
        groups.setdefault(v % b, []).append(v)
    return [[v in groups for v in c], [[v, groups[v]] for v in sorted(groups)]]
