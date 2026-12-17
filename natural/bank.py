"""Public revision pairs. Source bytes stay in ignored bare repositories."""
import ast
from functools import cache
from importlib import import_module
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from pilot_live import fingerprint
from pilot.packages import sha
import pilot_wasi as guest

ROOT = Path('docs/natural')
DATA = Path('run-v08-setup')
SLUGS = ('dotenv', 'packaging', 'iters', 'humanize', 'semver', 'boltons')
DRIVER = """
import sys, json
sys.path.insert(0,'/task')
if sys.argv[1]=='short':
    import types
    sys.modules['zlib']=types.ModuleType('zlib')
    sys.modules['gzip']=types.ModuleType('gzip')
    sys.modules['gzip'].GzipFile=None
if sys.argv[1]=='host':
    import socket
    socket.gethostname=lambda: 'guest'

try:
    from solution import solve
except BaseException as error:
    print(json.dumps({'import':str(error)[:200]}))
    sys.exit()
for line in sys.stdin:
    try:
        x = solve(json.loads(line))
        print(json.dumps(x,allow_nan=False,ensure_ascii=True))
    except Exception as error:
        print(json.dumps({'exception':type(error).__name__}))
"""


def repository(slug, *args):
    return subprocess.check_output(['git','-C',str(DATA/(slug+'.git')),*args])


def catalog(slugs=SLUGS):
    pool = {}
    for slug in slugs:
        m = import_module('natural.'+slug)
        for d in m.CASES:
            key = slug+'-'+d['name']
            if key in pool or not re.fullmatch('[a-f0-9]{40}', d['commit']):
                raise ValueError(key)
            pool[key] = dict(d, slug=slug, repo=m.REPO, parent=repository(slug,'rev-parse',d['commit']+'^').decode().strip())
    return pool


@cache
def content(slug, commit, path):
    return repository(slug, 'show', commit+':'+path).decode('utf-8-sig')


def sources(d, label):
    rev = d['parent' if label=='before' else 'commit']
    src = {out: content(d['slug'],rev,path) for out,path in d['files'].items()}
    return dict(src, **{'solution.py':d['adapter']})


def execute(src, cases, diagnose=False):
    with TemporaryDirectory(prefix='spl-historical-') as tmp:
        task = Path(tmp)/'task'
        task.mkdir()
        for name, txt in src.items():
            dest = task/name
            if not dest.resolve().is_relative_to(task.resolve()) or dest.suffix!='.py':
                raise ValueError('bad file')
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_text(txt)
        stream = Path(tmp)/'input'
        stream.write_text(''.join(json.dumps(c,allow_nan=False)+'\n' for c in cases))
        mode = 'short' if 'from lib import bytes2human' in src['solution.py'] else (
            'host' if 'socket.gethostname' in src.get('lib.py','') else '')
        raw = guest._guest(task,DRIVER,mode,stream)
    out = [json.loads(line) for line in raw.splitlines()]
    if len(out)!=len(cases) or any(type(x)==dict and 'import' in x for x in out):
        raise ValueError(str(out)[:200] if diagnose else 'guest failure')
    return out


def inspect(k,d):
    batch=d['visible']+d['hidden']
    xs = [x for x,_ in batch]
    expected = [y for _,y in batch]
    mismatches = {}
    for label in ('before','after'):
        src = sources(d,label)
        observed = execute(src,xs,True)
        misses = [i for i,(a,b) in enumerate(zip(expected,observed,strict=True)) if fingerprint(a)!=fingerprint(b)]
        if label=='before' and (not misses or min(misses)<len(d['visible'])) or label=='after' and misses:
            raise ValueError((label,observed,expected))
        mismatches[label] = misses
    return mismatches


if __name__ == '__main__':
    for key,d in catalog(sys.argv[1:] or SLUGS).items():
        try:
            print(key, inspect(key,d),flush=True)
        except Exception as exc:
            print(key,'FAIL',str(exc)[:260],flush=True)
