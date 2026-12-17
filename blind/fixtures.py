"""Controller-only construction and qualification of the blinded review bank."""
from importlib import import_module
import json
from pathlib import Path
from random import Random
from hard.suites import TASKS, bank, bank_hash, evaluate, oracle, spec, validate_patch
from hard.stress import cases
from pilot.packages import encode, sha
from pilot_live import fingerprint
import pilot_wasi as guest

ROOT = Path('docs/blind')
ADMISSION = ROOT/'admission.json'
SEED = 7121507
TOOLS = ('claude','codex')


def programs():
    pool = {}
    sealed = json.loads((ROOT/'sealed.json').read_bytes())['tasks']
    for task in TASKS:
        pairs = import_module('blind.'+task).PAIRS
        if len(pairs)!=4 or len({s for s,_,_ in pairs})!=4:
            raise ValueError('pair count')
        for i,(fault,correct,variant) in enumerate(pairs):
            edits = [f for f in correct if correct[f]!=variant[f]]
            if len(edits)!=1:
                raise ValueError('must change one source file')
            for label, code in [('control',correct),('fault',variant)]:
                validate_patch(task,code)
                if any(fault in value for value in code.values()):
                    raise ValueError('fault label in program '+fault)
                key = fingerprint(code)
                if key in pool:
                    raise ValueError('duplicate programs')
                pool[key] = dict(task=task, wave=i//4+1, pair=i, label=label, fault=fault,
                                 program=code)
        # Public edition: the second-wave pairs are withheld. Only their fingerprints are known.
        for row in sealed[task]:
            for label in ('control','fault'):
                if row[label] in pool:
                    raise ValueError('duplicate programs')
                pool[row[label]] = dict(task=task, wave=2, pair=row['pair'], label=label,
                                        fault=None, program=None)
    return pool


def agenda():
    rng=Random(SEED)
    pool=programs()
    jobs=[]
    for wave in (1,2):
        for pair in range((wave-1)*4,wave*4):
            block=[]
            for t in TASKS:
                keys=[k for k,r in pool.items() if r['task']==t and r['pair']==pair]
                if len(keys)!=2:
                    raise ValueError('pair')
                block.extend(dict(sha256=k,stack=s,wave=wave) for k in keys for s in TOOLS)
            rng.shuffle(block)
            for row in block:
                jobs.append(dict(job_id=f"review-{len(jobs)+1:03d}",**row))
    return dict(seed=SEED,jobs=jobs)


def qualify_task(task):
    """All variants must complete every input. Only the host knows the expected outputs."""
    expected=json.loads(Path('docs/hard/admission.json').read_bytes())['tasks'][task]
    if expected['bank_sha256']!=bank_hash(task) or expected['module_sha256']!=sha(Path(spec(task).__file__).read_bytes()):
        raise ValueError('prior fixture changed')
    groups={**bank(task),'boundary':[(c,oracle(task,c)) for c in cases(task)]}
    hidden=groups['regression']+groups['private']+groups['boundary']
    if len(set(encode(c) for c,_ in hidden+groups['visible']))!=2187:
        raise ValueError('duplicate inputs')
    records={}
    for key,row in programs().items():
        if row['task']!=task or row['program'] is None:
            continue
        misses={}
        witness=None
        for name,pairs in groups.items():
            wrong=0
            for start in range(0,len(pairs),128):
                batch=pairs[start:start+128]
                outputs=evaluate(task,row['program'],[c for c,_ in batch])
                for i,(o,(c,y)) in enumerate(zip(outputs,batch,strict=True)):
                    if encode(o)!=encode(y):
                        wrong+=1
                        if not witness:
                            witness=dict(suite=name,index=start+i,case_sha256=fingerprint(c),
                                         expected_sha256=fingerprint(y),observed_sha256=fingerprint(o))
            misses[name]=wrong
        if misses['visible'] or bool(witness)!=(row['label']=='fault'):
            raise ValueError((task,row['fault'],row['label'],misses))
        if witness:
            case,y=groups[witness['suite']][witness['index']]
            again=evaluate(task,row['program'],[case])[0]
            if fingerprint(again)!=witness['observed_sha256']:
                raise ValueError("unstable witness")
        records[key]=dict(mismatches=misses,witness=witness)
        print(task, row["pair"], row["label"],sum(misses.values()),flush=True)
    return dict(programs=records, data_sha256=fingerprint(groups),
                source_sha256=sha(Path('blind',task+'.py').read_bytes()))


def main():
    probes=guest.probe()
    tasks={t:qualify_task(t) for t in ('calendarflow','transit','matching','parcel')}
    result=dict(probes=probes,guest=guest.WASM_SHA,execution_sha256=sha(Path(guest.__file__).read_bytes()),
                runner_sha256=sha(Path(__file__).read_bytes()),tasks=tasks)
    for out,value in [(ADMISSION,result),(ROOT/'schedule.json',agenda())]:
        with out.open('x') as f:
            json.dump(value,f,indent=2,sort_keys=True)
            f.write('\n')


if __name__=='__main__':
    main()
