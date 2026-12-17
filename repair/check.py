"""A specification oracle independent of the upstream parser, patch and reviewer."""
import re
from run_store import canonical

class Unclear(ValueError):
    pass

def reference(task, text):
    if task not in ('dotenv-first','dotenv-records') or type(text) is not str:
        raise Unclear('unsupported')
    if len(text)>4096:
        raise Unclear('limit')
    if text.startswith(chr(65279)):
        text=text[1:]
    lines=text.splitlines(keepends=True)
    if not 1<=len(lines)<=6 or text.endswith(('\n','\r')):
        raise Unclear('lines')
    result=[]
    for n,line in enumerate(lines,1):
        body=line.rstrip('\r\n')
        if task=='dotenv-records' and re.fullmatch(r'[a-zA-Z0-9_]+: [a-zA-Z0-9_]+',body):
            result.append([None,line,n,True])
            continue
        key,sep,raw=body.partition('=')
        key=key.strip(' \t')
        if not sep or not re.fullmatch('[a-zA-Z0-9_]+',key):
            raise Unclear('key')
        if not re.fullmatch(r'[a-zA-Z0-9 \t#]*',raw):
            raise Unclear('value')
        if task=='dotenv-first' and not re.fullmatch('[A-Za-z0-9]+',raw.strip(' \t')):
            raise Unclear('conflicting value rules')
        for i,c in enumerate(raw):
            if c=='#' and i and raw[i-1] in ' \t':
                raw=raw[:i]
                break
        result.append([key,raw.strip(' \t'),n,False])
    return result


def verdict(task,item,actual,repeat):
    try:
        truth=reference(task,item['case'])
    except Unclear:
        return 'abstain'
    if canonical(actual)!=canonical(repeat):
        return 'unstable'
    if canonical(truth)!=canonical(item['expected']):
        return 'wrong_expected'
    return 'passes' if canonical(actual)==canonical(truth) else 'confirmed'


def select(candidates,claims,decisions,mode):
    """Maximize satisfied examples, then minimize edits, then lexicographic patch ID."""
    if mode not in ('all','verified','none'):
        raise ValueError(mode)
    keep=[i for i,v in enumerate(decisions) if mode=='all' or mode=='verified' and v=='confirmed']
    def loss(code):
        wrong=sum(canonical(candidates[code][i])!=canonical(claims[i]['expected']) for i in keep)
        return wrong,len(code),code
    return min(candidates,key=loss)
