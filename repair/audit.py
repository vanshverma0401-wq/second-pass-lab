"""Verify the complete block chain and total matched outcomes by feedback route."""
from collections import Counter
import hashlib
import json
from repair.trial import ROOT,canonical,fingerprint,prepare
from pathlib import Path


def audit():
    plan=json.loads((ROOT/'plan.json').read_bytes())
    summary=json.loads((ROOT/'summary.json').read_bytes())
    if (not summary['finished'] or plan['seconds']<7200 or summary['elapsed']<plan['seconds']
            or summary['plan']!=fingerprint(plan)):
        raise ValueError('incomplete trial')
    for name,digest in plan['code'].items():
        if hashlib.sha256((Path('repair')/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('changed trial source')
    rows,programs=prepare()
    if rows!=plan['rows'] or {k:fingerprint(v) for k,v in programs.items()}!=plan['sources']:
        raise ValueError('decision replay')
    chain=hashlib.sha256(canonical(plan))
    misses,totals=Counter(),Counter()
    with (ROOT/'blocks.jsonl').open() as log:
        for i,line in enumerate(log):
            n,block,proof=json.loads(line)
            chain.update(canonical(block))
            if n!=i or chain.hexdigest()!=proof or block.keys()!=summary['totals'].keys():
                raise ValueError('block integrity')
            for k,x in block.items():
                bad=x['bad']
                if sorted(set(bad))!=bad or any(v not in range(128) for v in bad):
                    raise ValueError('index')
                totals[k]+=128
                misses[k]+=len(bad)
    if (chain.hexdigest()!=summary['digest'] or totals!=summary['totals'] or misses!=summary['misses']
            or sum(totals.values())!=summary['evaluations'] or i+1!=summary['blocks']):
        raise ValueError('count mismatch')
    matched=[]
    for r in rows:
        o=dict(job=r['job'],task=r['task'],reviewer=r['reviewer'],side=r['side'],decisions=r['decisions'])
        for kind in ([r['task'],'compat'] if r['task']=='dotenv-first' else [r['task']]):
            o[kind]={arm:misses[kind+'/'+name] for arm,name in r['choices'].items()}
        matched.append(o)
    return dict(summary=summary,started=plan['started'],matched=matched)


if __name__=='__main__':
    print(json.dumps(audit(),sort_keys=True,indent=2))
