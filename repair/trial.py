"""One-process development experiment. No network, paid tools, or generated code execution."""
import json,os,sys,time,random,hashlib
from pathlib import Path
from itertools import combinations
from collections import Counter
from datetime import datetime,timezone
from natural import bank,score,verify,live
from pilot_live import fingerprint
from run_store import canonical,open_run,freeze
from repair.check import reference,select,verdict

ROOT=Path('run-v10-offline')
FILE='pkg/parser.py'
RULES={
 'E':(r'(?:export[^\S\r\n]+)?',r'(?:export[^\S\r\n]+(?![^\S\r\n]*=))?'),
 'M':('self.string = stream.read()\n','self.string = stream.read()\n        if self.string.startswith(chr(65279)):\n            self.string = self.string[1:]\n'),
 'L':(r'[^\r\n]*(?:\r|\n|\r\n)?',r'[^\r\n]*(?:\r\n?|\n)?'),
 'H':('    return re.sub(', '    if part.startswith("#"):\n        return ""\n    return re.sub(')
}
def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def variants(src,task):
    available=[k for k in sorted(RULES) if RULES[k][0] in src[FILE] and (k!='L' or task.endswith('records'))]
    for n in range(len(available)+1):
        for keys in combinations(available,n):
            s=src[FILE]
            for k in keys:
                old,new=RULES[k]
                if s.count(old)!=1: raise ValueError(k)
                s=s.replace(old,new)
            yield ''.join(keys),{**src,FILE:s}

def prepare():
    cfg=live.snapshot()
    with open_run(live.NAME,cfg,True) as (store,h):
        rec,answers,checks=verify.audit(store,h,cfg)
    ledger=json.loads((bank.ROOT/'wave1.json').read_bytes())
    assert len(answers)==len(rec)==64
    pool=bank.catalog(['dotenv'])
    selected={}
    rows=[]
    for row,ans in zip(ledger['rows'],answers,strict=True):
        task=row['key']
        if not task.startswith('dotenv-'): continue
        d=pool[task]
        side=row['label']
        src=bank.sources(d,side)
        assert fingerprint(src)==live.admitted(task)['versions'][side]['sources']
        assert hashlib.sha256(ans.encode()).hexdigest()==row['reply_sha256']
        claims=score.decode(ans)
        xs=[c['case'] for c in claims]
        seen=[bank.execute(src,xs) for _ in range(2)] if xs else [[],[]]
        decisions=[verdict(task,item,a,b) for item,a,b in zip(claims,*seen,strict=True)]
        candidates={}
        programs={}
        for code,files in variants(src,task):
            tests=xs+[x for x,y in d['visible']]
            outputs=bank.execute(files,tests)
            if canonical(outputs[len(xs):])==canonical([y for x,y in d['visible']]):
                programs[code]=files
                candidates[code]=outputs[:len(xs)]
        choices={}
        for mode in ('none','all','verified'):
            code=select(candidates,claims,decisions,mode)
            ident=task+'_'+side+'_'+(code or 'base')
            selected[ident]=programs[code]
            choices[mode]=ident
        rows.append(dict(job=row['job_id'],task=task,side=side,reviewer=row['stack'],
                         receipt=row['reply_sha256'],decisions=decisions,choices=choices))
    assert len(rows)==8
    return rows,selected

def cases(index,task,size=128):
    """Disjoint numeric suffixes identify each generated case within its stratum."""
    rng=random.Random(161226+index)
    for j in range(size):
        key=rng.choice(['export','export','Export','field','t','exported','KEY'])
        ws=rng.choice(['',' ','  ','\t',' \t'])
        val=str(index*size+j+100)
        eq=rng.choice(['=','= ','=\t'])
        end=rng.choice(['\n','\r','\r\n'])
        line=rng.choice(['',' ','\t'])+key+ws+eq+val
        marker=rng.choice(['','\ufeff'])
        if task=='compat':
            line=key+ws+'=#'+val
        if task=='dotenv-records':
            line+=rng.choice(['',' # comment','#tag','  red','\tblue'])
            if rng.randrange(2):
                line='oops: bad'+end+line
        if rng.randrange(2):
            line+=end+'tail='+str(rng.randint(0,99))
        yield marker+line

def run(seconds):
    os.umask(0o077)
    ROOT.mkdir(mode=0o700)
    rows,programs=prepare()
    plan=dict(rows=rows,sources={k:fingerprint(v) for k,v in programs.items()},
              seconds=seconds,started=stamp(),code={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(Path('repair').glob('*.py'))})
    freeze(ROOT/'plan.json',canonical(plan))
    print(json.dumps(rows),flush=True)
    started=time.monotonic()
    count=0
    totals=Counter()
    misses=Counter()
    digests=hashlib.sha256(canonical(plan))
    with (ROOT/'blocks.jsonl').open('x') as stream:
        while count==0 or time.monotonic()-started<seconds:
            block={}
            for kind in ('dotenv-first','dotenv-records','compat'):
                xs=list(cases(count,kind))
                expected=[canonical(reference('dotenv-records' if kind=='compat' else kind,x)) for x in xs]
                for name,src in sorted(programs.items()):
                    if not name.startswith('dotenv-first' if kind=='compat' else kind): continue
                    actual=bank.execute(src,xs)
                    bad=[i for i,(o,y) in enumerate(zip(actual,expected,strict=True)) if canonical(o)!=y]
                    key=kind+'/'+name
                    totals[key]+=len(xs)
                    misses[key]+=len(bad)
                    block[key]=dict(bad=bad,output=fingerprint(actual))
            digests.update(canonical(block))
            stream.write(json.dumps([count,block,digests.hexdigest()],separators=(',',':'))+'\n')
            stream.flush()
            count+=1
            elapsed=time.monotonic()-started
            summary=dict(blocks=count,elapsed=round(elapsed,2),end=stamp(),evaluations=sum(totals.values()),
                         totals=dict(totals),misses=dict(misses),digest=digests.hexdigest(),
                         finished=elapsed>=seconds,plan=fingerprint(plan))
            tmp=ROOT/'summary.tmp'
            tmp.write_bytes(canonical(summary))
            tmp.replace(ROOT/'summary.json')
            if count==1 or count%100==0: print(count,round(elapsed,2),sum(totals.values()),flush=True)
    print('closed',stamp(),flush=True)

if __name__=='__main__':
    run(int(sys.argv[1]))
