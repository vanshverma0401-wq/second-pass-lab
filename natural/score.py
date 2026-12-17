"""Compare reviewer examples to the actual revision pair. Never run generated code."""
from collections import Counter, defaultdict
import json
from natural import bank
from pilot_live import fingerprint
from pilot_provider import _unique


def decode(text):
    try:
        if len(text.encode())>16384:
            raise ValueError()
        parsed=json.loads(text, object_pairs_hook=_unique)
        if type(parsed)!=list or len(parsed)>2:
            raise ValueError()
        for item in parsed:
            if (type(item)!=dict or set(item)!={'claim','case','expected'}
                or type(item['claim'])!=str or not item['claim'].strip() or len(item['claim'])>400):
                raise ValueError()
            fingerprint(item)
        return parsed
    except (ValueError,OverflowError,RecursionError):
        return None


def classify(d,label,text):
    reports=decode(text)
    if reports is None:
        return dict(status="invalid",findings=[])
    out=[]
    for report in reports:
        case=report['case']
        proposed=fingerprint(report['expected'])
        res=dict(case_sha256=fingerprint(case),expected_sha256=proposed)
        try:
            for side in ('before','after'):
                src=bank.sources(d,side)
                values=[fingerprint(bank.execute(src,[case])[0]) for i in range(2)]
                if values[0]!=values[1]:
                    raise ValueError('unstable')
                res[side]=values[0]
        except (ValueError,OverflowError,RecursionError,bank.guest.CandidateFailure):
            res['verdict']='unresolved'
        else:
            if res[label]==proposed:
                res['verdict']='passing'
            elif label=='before' and res['after']==proposed:
                res['verdict']='witness'
            else:
                res['verdict']='outside_fix'
        out.append(res)
    return dict(status='flag' if out else 'empty',findings=out)


def signal(rows):
    by_tool={}
    pairs=defaultdict(dict)
    removed=0
    for tool in ('codex','claude'):
        sample=[r for r in rows if r['stack']==tool]
        stats=Counter()
        for r in sample:
            side=r['label']
            stats[side]+=1
            stats[side+'_'+r['status']]+=1
            if r['status']=='invalid':
                continue
            verdicts=[x['verdict'] for x in r['findings']]
            hit='witness' in verdicts
            stats['witnesses']+=hit
            stats.update('claim_'+v for v in verdicts)
            removed+=verdicts.count('passing')
            if 'unresolved' not in verdicts:
                pairs[(r['key'],side)][tool]=hit if side=='before' else r['status']=='flag'
        by_tool[tool]=dict(stats)
    discordant=sorted({k for (k,l),v in pairs.items() if len(set(v.values()))==2})
    return dict(by_tool=by_tool, discordant=discordant, nonreproducing=removed,
                signal=removed>=1 or len(discordant)>=2)
