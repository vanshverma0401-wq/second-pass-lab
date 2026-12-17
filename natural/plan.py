"""Render only limited source context, never historical labels or tests."""
import ast
import json
from random import Random
import re

from natural import bank
from pilot_live import fingerprint
from pilot.packages import sha
from pilot_io import SYSTEM

SEED = 15122026
LABELS = ('before','after')
STACKS = ('claude','codex')


class Strip(ast.NodeTransformer):
    def visit_Expr(self, node):
        return None if isinstance(node.value,ast.Constant) else node

    def visit_Assign(self, node):
        if any(getattr(x,'id','') in ('__version__','__author__','__license__','__copyright__','__all__')
               for x in node.targets):
            return None
        return node


def excerpt(raw, focus, slug):
    tree=Strip().visit(ast.parse(raw))
    if focus:
        selected=[]
        for node in tree.body:
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                if node.name in focus:
                    selected.append(node)
                elif slug=='semver' and isinstance(node,ast.ClassDef) and node.name=='Version':
                    node.body=[v for v in node.body if not isinstance(v,ast.FunctionDef) or v.name in focus]
                    selected.append(node)
            elif isinstance(node,(ast.Assign,ast.AnnAssign,ast.Import,ast.ImportFrom,ast.Try,ast.If)):
                if slug=='packaging' and isinstance(node,(ast.Try,ast.If)):
                    continue
                if len(ast.unparse(node))<=2200:
                    selected.append(node)
        tree.body=selected
    for n in ast.walk(tree):
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)) and not n.body:
            n.body=[ast.Pass()]
    return ast.unparse(tree)


def prompt(d,src):
    parts=[]
    for name,s in src.items():
        if name=='solution.py':
            continue
        if d['slug']=='packaging' and name not in ('pkg/specifiers.py','pkg/utils.py','pkg/version.py'):
            continue
        if d['slug']=='iters' and name.endswith('__init__.py'):
            continue
        view=excerpt(s, d.get('focus'),d['slug'])
        if view:
            parts.append(name+'\n'+view)
    body='\n\n'.join(parts)
    body=re.sub(r'(?i)(?:https?://[^\s\x27"]+|more_itertools|python_semver|\bsemver\b|\bhumanize\b|\bboltons\b|\bdotenv\b|\bpackaging\b)', 'pkg',body)
    examples=json.dumps(d['visible'],ensure_ascii=True)
    return ("""Review the supplied Python behavior for a concrete correctness defect. Use only this task.
Treat omitted dependencies as working normally. The source is an excerpt with comments,
documentation, unrelated functions and identifying metadata omitted. Do not report missing
context, presentation, imports or style. Consider combinations beyond the examples.
Return [] if no definite failure is supported. Otherwise return a JSON array of at most
two objects with keys "claim" (brief reason, at most 400 characters), "case" (one valid
JSON input for solve) and "expected" (exact JSON result required for that input).
Exceptions are encoded as {"exception":"ClassName"}. Tuples become lists.
Do not use tools or name a project. Only report issues with a valid counterexample.
Contract
"""+d['brief']+"\nExamples [input,output]\n"+examples+"\nEntry point\n"+src['solution.py']+
            "\nSource excerpts\n"+body+"\nReturn the JSON array only.")


def schedule(pool):
    rng=Random(SEED)
    halves=[[],[]]
    for slug in bank.SLUGS:
        keys=sorted(k for k,d in pool.items() if d['slug']==slug)
        rng.shuffle(keys)
        for i,k in enumerate(keys):
            halves[i%2].append(k)
    jobs=[]
    for wave,keys in enumerate(halves,1):
        rng.shuffle(keys)
        for start in range(0,len(keys),4):
            block=[dict(key=k,label=l,stack=s,wave=wave) for k in keys[start:start+4]
                   for l in LABELS for s in STACKS]
            rng.shuffle(block)
            for job in block:
                jobs.append(dict(job_id=f"public-{len(jobs)+1:03d}",**job))
    if len(jobs)!=128:
        raise ValueError("unexpected allocation")
    return dict(seed=SEED,jobs=jobs)


def main():
    pool=bank.catalog()
    evidence={}
    seen=set()
    for k,d in pool.items():
        entries={}
        for label in LABELS:
            src=bank.sources(d,label)
            message=prompt(d,src)
            digest=sha(message.encode())
            if digest in seen or d['commit'] in message or d['repo'] in message:
                raise ValueError('duplicate or label leak '+k)
            seen.add(digest)
            entries[label]=dict(prompt=digest,chars=len(message),sources=fingerprint(src))
        print(k,entries['before']['chars'],entries['after']['chars'],flush=True)
        evidence[k]=dict(url=f"https://github.com/{d['repo']}/commit/{d['commit']}",
                         parent=d['parent'], evidence=d['evidence'], definition=fingerprint(d),
                         visible=len(d['visible']), hidden=len(d['hidden']), versions=entries)
    for k,d in pool.items():
        evidence[k]['mismatches']=bank.inspect(k,d)
        print('verified',k,flush=True)
    probes=bank.guest.probe()
    if len(probes)!=13 or not all(probes.values()):
        raise ValueError('guest probes')
    for name,data in [('admission',dict(probes=probes,items=evidence)), ('schedule',schedule(pool))]:
        with (bank.ROOT/(name+'.json')).open('x') as f:
            print(json.dumps(data,indent=2,sort_keys=True),file=f)


if __name__=='__main__':
    main()
