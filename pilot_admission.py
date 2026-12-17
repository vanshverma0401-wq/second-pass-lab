"""Qualify the exact guest with frozen, authored programs before collection."""
import json
from pathlib import Path
from time import monotonic

from pilot import qualify
from pilot.checks import cases, oracle
from pilot.mutants import variants
from pilot.packages import MODULES, source, encode, sha
from pilot.isolation import evaluate as authored_visible
import pilot_wasi as guest
from pilot_scoring import REPORT, REPORT_SHA256


def check(task, archive):
    start = monotonic()
    ref = source(task, reference=True)
    base = source(task)
    base.pop('test_visible.py')
    _, visible = authored_visible(task, base, collect_visible=True)
    exposed = {encode(x) for x in visible}
    sample = {}
    for case in qualify.inputs(task, archive['seeds'], archive['count_per_seed']):
        key = encode(case)
        if key not in exposed:
            sample.setdefault(key, case)
    bank = list(sample.values())
    answers = [encode(oracle(task,c)) for c in bank]
    stored = archive['tasks'][task]
    if (sha(json.dumps(bank,ensure_ascii=True,separators=(',',':')).encode()) != stored['inputs_sha256']
            or sha(b'\n'.join(answers)) != stored['expected_sha256']):
        raise RuntimeError("incorrect case bank")
    regress = cases(task, 0, 0)
    if bank[:8] != regress:
        raise RuntimeError("regression inputs changed")
    for patch in (ref, base):
        if [encode(x) for x in guest.evaluate(task, patch, visible)] != [encode(oracle(task,c)) for c in visible]:
            raise RuntimeError("visible mismatch")
    defects = {}
    for label, patch in {'base':base, **variants(task,ref)}.items():
        out = guest.evaluate(task,patch,regress)
        defects[label] = sum(encode(x)!=a for x,a in zip(out, answers[:8],strict=True))
        if not defects[label]:
            raise RuntimeError("undetected defect "+label)
    for start_at in range(0,len(bank),512):
        out = guest.evaluate(task,ref,bank[start_at:start_at+512])
        if [encode(x) for x in out]!=answers[start_at:start_at+512]:
            raise RuntimeError("reference disagreement")
    print(task, len(bank), "passed", round(monotonic()-start,2),flush=True)
    return dict(visible=len(visible), inputs=len(bank), reference_differences=0, curated_differences=defects)


def qualify_guest():
    raw = REPORT.read_bytes()
    if sha(raw) != REPORT_SHA256:
        raise RuntimeError("qualification report changed")
    archive = json.loads(raw)
    if archive['sources'] != qualify.manifest():
        raise RuntimeError('qualification sources have changed')
    probes = guest.probe()
    tasks = {task:check(task, archive) for task in MODULES}
    return dict(guest=guest.WASM_SHA,wasmtime=guest.RUNTIME,memory_bytes=guest.MEMORY,wall_seconds=guest.WALL,
                fuel=guest.FUEL,probes=probes,tasks=tasks,code_sha256=sha(Path(guest.__file__).read_bytes()))


if __name__=='__main__':
    print(json.dumps(qualify_guest(),indent=2,sort_keys=True))
