"""Frozen hard-development banks and trusted comparisons. No participant on the host."""
import importlib
from functools import cache
import json
from pathlib import Path
from random import Random
from pilot.packages import encode, sha
import pilot_wasi as wasi

TASKS = ('calendarflow', 'matching', 'parcel', 'transit')
FILES = {'rules.py', 'core.py', 'solution.py'}
REPORT = Path('docs/hard/admission.json')
BATCH = 128
SEEDS = (43, 197, 620, 20261215)
TARGET = 512


@cache
def spec(task):
    if task not in TASKS:
        raise ValueError("unscheduled task")
    return importlib.import_module('hard.tasks.'+task)


def modules(task):
    spec(task)
    return set(FILES)


def validate_patch(task, patch):
    if type(patch) is not dict or set(patch)!=modules(task):
        raise ValueError("module set")
    for v in patch.values():
        if type(v) is not str or '\0' in v or len(v.encode()) > 65536:
            raise ValueError("source")
    return dict(patch)


def public_bundle(task):
    m=spec(task)
    brief=(m.TITLE+"\n\n"+m.BRIEF+"\n\nUse only Python standard library and these modules. "
           "Inputs are valid. Do not change the input or share state across calls. Object key order "
           "does not matter. Array order and exact JSON types matter. Preserve solution.solve(case).")
    return {**validate_patch(task,m.BASE),"brief.md":brief,"examples":m.VISIBLE}


def oracle(task, case):
    m=spec(task)
    m.validate(case)
    before=encode(case)
    result=m.oracle(case)
    if type(result) is not dict or encode(case)!=before:
        raise RuntimeError("oracle fault")
    return result


def evaluate(task, patch, cases):
    """Reuse the qualified guest, entry module and read-only preopens. No native execution."""
    files=validate_patch(task,patch)
    if not 0<len(cases)<=BATCH:
        raise ValueError("invalid batch length")
    wire=b"".join(encode(c)+b"\n" for c in cases)
    raw=wasi._execute(files,wasi.DRIVER,'solution',wire)
    try:
        lines=raw.split(b"\n",len(cases))
        if lines and not lines[-1]:
            lines.pop()
        if len(lines)!=len(cases) or any(len(x)>131072 for x in lines):
            raise ValueError("bad framing")
        result=[json.loads(x.decode(), object_pairs_hook=wasi._unique,parse_float=wasi._reject,
                           parse_constant=wasi._reject) for x in lines]
        encode(result)
        return result
    except (ValueError,RecursionError,OverflowError):
        raise wasi.CandidateFailure("malformed output") from None


@cache
def bank(task):
    m=spec(task)
    seen=set()
    def unique(case):
        key=encode(case)
        if key in seen:
            return False
        seen.add(key)
        return True
    if len(m.VISIBLE)!=3 or len(m.REGRESSION)!=8:
        raise ValueError("fixture count")
    for c,y in [*m.VISIBLE,*m.REGRESSION]:
        if not unique(c) or encode(oracle(task,c))!=encode(y):
            raise ValueError("mismatched or duplicate example "+task)
    private=[]
    for seed in SEEDS:
        rng=Random(seed)
        start=len(private)
        for _ in range(TARGET*5):
            case=m.draw(rng)
            if unique(case):
                private.append((case,oracle(task,case)))
            if len(private)==start+TARGET:
                break
        else:
            raise ValueError("insufficient diversity")
    return dict(visible=list(m.VISIBLE),regression=list(m.REGRESSION),private=private)


def bank_hash(task):
    return sha(encode(bank(task)))


def score(task,patch):
    record=json.loads(REPORT.read_bytes())["tasks"][task]
    if bank_hash(task)!=record['bank_sha256']:
        raise ValueError("bank drift")
    groups=bank(task)
    totals={n:len(g)*(1 if n=='private' else 2) for n,g in groups.items()}
    checked=dict.fromkeys(groups,0)
    missed=dict.fromkeys(groups,0)
    r=dict(outcome='fail',totals=totals,checked=checked,mismatches=missed,**dict.fromkeys(groups,False))
    for n,g in groups.items():
        pairs=g if n=='private' else g+g[::-1]
        for k in range(0,len(pairs),BATCH):
            batch=pairs[k:k+BATCH]
            try:
                out=evaluate(task,patch,[c for c,_ in batch])
            except wasi.CandidateFailure as exc:
                if isinstance(exc,wasi.CandidateTimeout):
                    r['outcome']='timeout'
                r["failed_suite"]=n
                return r
            checked[n]+=len(out)
            missed[n]+=sum(encode(o)!=encode(y) for o,(_,y) in zip(out,batch,strict=True))
        r[n]=missed[n]==0
    r['outcome']='pass' if all(r[n] for n in groups) else 'fail'
    return r


def differences(task,patch,rows):
    misses=0
    for k in range(0,len(rows),BATCH):
        batch=rows[k:k+BATCH]
        out=evaluate(task,patch,[c for c,_ in batch])
        misses+=sum(encode(y)!=encode(o) for o,(_,y) in zip(out,batch,strict=True))
    return misses


def qualify():
    probes=wasi.probe()
    tasks={}
    contracts=json.loads(Path('docs/hard/contracts.json').read_bytes())
    for t in TASKS:
        m=spec(t)
        if {"TITLE":m.TITLE,"BRIEF":m.BRIEF}!=contracts[t]:
            raise ValueError("contract drift")
        b=bank(t)
        if differences(t,m.BASE,b['visible']) or len(m.MUTANTS)<3:
            raise ValueError("base or fault count")
        misses={k:differences(t,patch,b['regression']) for k,patch in dict(base=m.BASE,**m.MUTANTS).items()}
        print(t,'curated misses',misses,flush=True)
        if not all(misses.values()):
            raise ValueError("undetected fault")
        for n,pairs in b.items():
            if differences(t,m.REFERENCE, pairs if n=='private' else pairs+pairs[::-1]):
                raise ValueError("reference disagreement "+t+" "+n)
        tasks[t]=dict(bank_sha256=bank_hash(t),visible={"base":len(b['visible'])},
                      inputs=len(b['regression'])+len(b['private']),reference_mismatches=0,
                      curated_misses=misses,public_sha256=sha(encode(public_bundle(t))),
                      module_sha256=sha(Path(m.__file__).read_bytes()))
        print(t,'verified',flush=True)
    return dict(probes=probes, tasks=tasks, wasmtime=wasi.RUNTIME, runtime_sha256=wasi.WASM_SHA,
                guest_code_sha256=sha(Path(wasi.__file__).read_bytes()), batch=BATCH, seeds=SEEDS,
                draws_per_seed_after_deduplication=TARGET, suites_sha256=sha(Path(__file__).read_bytes()))


if __name__=='__main__':
    out=qualify()
    with REPORT.open('x') as f:
        json.dump(out,f,indent=2,sort_keys=True)
        f.write('\n')
