"""Post-collection sensitivity check. No participants or provider access."""
from itertools import product
import json

from natural import bank
from pilot_live import fingerprint


def collect():
    pool=bank.catalog(['dotenv'])
    report={}
    for key in ('dotenv-first','dotenv-records'):
        d=pool[key]
        batch=[]
        for name,sep,prefix,value,ending in product(
                ('export','exported','Export','label','size','mode','run','x'),
                ('',' ','  ','\t',' \t','\t ','   ','\t\t'),
                ('',' ','  ','\t'),('7','red','r2','0'),('','\n','\r','\r\n')):
            x=prefix+name+sep+'='+value
            y=[[name,value,1,False]]
            if ending:
                x+=ending+'next=1'
                y.append(['next','1',2,False])
            batch.append((x,y,'export_space' if name=='export' and sep else 'other'))
        assert len({x for x,y,g in batch})==len(batch)==4096
        entry={}
        for label in ('before','after'):
            program=bank.sources(d,label)
            observed=[]
            for i in range(0,len(batch),128):
                observed.extend(bank.execute(program,[x for x,y,g in batch[i:i+128]]))
            entry[label]=dict(result_sha256=fingerprint(observed))
            for group in ('export_space','other'):
                diffs=[o!=y for (x,y,g),o in zip(batch,observed,strict=True) if g==group]
                entry[label][group]=dict(inputs=len(diffs),different=sum(diffs))
        report[key]=entry
    return report


if __name__=='__main__':
    print(json.dumps(collect(),indent=2,sort_keys=True))
