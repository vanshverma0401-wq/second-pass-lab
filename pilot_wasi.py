"""Run submitted Python ONLY as data inside a fresh, bounded WASI instance."""
import argparse
from functools import cache
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import tempfile
from threading import Timer, Lock
import zipfile

from pilot.packages import MODULES, materialize, validate_patch

HOME = Path(__file__).resolve().parent / "private" / "wasm"
ARCHIVE = HOME / "py.zip"
URL = ("https://github.com/brettcannon/cpython-wasi-build/releases/download/"
       "v3.14.9/python-3.14.9-wasi_sdk-24.zip")
SHA = "8de7834105edef8db8a13299e2587cf8945021dd8764f2691d83bbc25129dfa2"
WASM_SHA = "656b769a310998d3b04093abf8e12c4356823388c58626aa80b2b5bdb0851288"
RUNTIME = "51.0.0"
MEMORY = 128 << 20
OUTPUT = 8 << 20
FUEL = 60_000_000_000
WALL = 20
GATE = Lock()

# Supplied to the guest as its interpreter entry point. No oracle or private
# test source is mounted. Data crosses the boundary only as bounded JSON.
DRIVER = """
import json, sys, importlib
sys.path.insert(0, '/task')
solve = importlib.import_module(sys.argv[1]).solve
def check(x):
    if type(x) is dict:
        for k,v in x.items():
            if type(k) is not str: raise ValueError()
            check(v)
    elif type(x) is list:
        for v in x: check(v)
    elif type(x) not in (bool, int, str, type(None)): raise ValueError()
def encode(x):
    check(x)
    return json.dumps(x, ensure_ascii=True, separators=(',',':'),allow_nan=False)
for line in sys.stdin:
    x=json.loads(line)
    before=encode(x)
    result=solve(x)
    if before!=encode(x): raise ValueError()
    print(encode(result))
"""


class CandidateFailure(Exception):
    pass


class CandidateTimeout(CandidateFailure):
    pass


def _archive():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA:
        raise RuntimeError("WASI interpreter archive changed")
    return zipfile.ZipFile(ARCHIVE)


def setup():
    """Extract only after comparing the pinned upstream artifact digest."""
    with _archive() as z:
        if (HOME/'lib').exists() or (HOME/'python.wasm').exists():
            raise FileExistsError("runtime tree exists")
        z.extractall(HOME)


@cache
def runtime():
    import wasmtime as w
    if importlib.metadata.version("wasmtime") != RUNTIME:
        raise RuntimeError("wrong Wasmtime version")
    with _archive() as z:
        names = {s for s in z.namelist() if s.startswith("lib/") and not s.endswith("/")}
        actual = {str(p.relative_to(HOME)) for p in (HOME/'lib').rglob('*') if p.is_file()}
        if actual != names or (HOME/'lib').is_symlink() or any(p.is_symlink() for p in (HOME/'lib').rglob('*')):
            raise RuntimeError("unrecognized runtime files")
        for name in names:
            if z.read(name) != (HOME/name).read_bytes():
                raise RuntimeError("runtime data changed")
    wasm = (HOME / "python.wasm").read_bytes()
    if hashlib.sha256(wasm).hexdigest() != WASM_SHA:
        raise RuntimeError("interpreter digest mismatch")
    config = w.Config()
    config.consume_fuel = True
    config.epoch_interruption = True
    engine = w.Engine(config)
    module = w.Module(engine, wasm)
    if {item.module for item in module.imports} != {"wasi_snapshot_preview1"}:
        raise RuntimeError("unexpected guest imports")
    return w, engine, module


def _guest(folder, code, arg, payload, *, fuel=FUEL, wall=WALL):
    w, engine, module = runtime()
    out = bytearray()
    err = bytearray()
    overflow = []
    def sink(buf, max_size):
        def append(data):
            if len(data)+len(buf) > max_size:
                overflow.append(True)
                engine.increment_epoch()
                return -1
            buf.extend(data)
            return len(data)
        return append
    with GATE, w.Store(engine) as store, w.Linker(engine) as linker:
        store.set_limits(memory_size=MEMORY, memories=1, instances=1)
        store.set_fuel(fuel)
        store.set_epoch_deadline(1)
        wasi = w.WasiConfig()
        wasi.argv = ["/python.wasm", "-B", "-S", "-c", code, arg]
        wasi.env = [("PYTHONHOME", "/"), ("PYTHONHASHSEED", "0")]
        wasi.preopen_dir(str(HOME / "lib"), "/lib", False)
        wasi.preopen_dir(str(folder), "/task", False)
        wasi.stdin_file = str(payload)
        wasi.stdout_custom = sink(out, OUTPUT)
        wasi.stderr_custom = sink(err, 16384)
        store.set_wasi(wasi)
        linker.define_wasi()
        start = linker.instantiate(store, module).exports(store)["_start"]
        timer = Timer(wall, engine.increment_epoch)
        timer.start()
        try:
            start(store)
        except w.ExitTrap as exc:
            if exc.code != 0:
                raise CandidateFailure("guest exit") from None
        except w.Trap as exc:
            if overflow:
                raise CandidateFailure("output limit") from None
            if exc.trap_code in (w.TrapCode.OUT_OF_FUEL, w.TrapCode.INTERRUPT):
                raise CandidateTimeout("execution limit") from None
            raise CandidateFailure("guest trap") from None
        finally:
            timer.cancel()
            timer.join()
        if overflow:
            raise CandidateFailure("output limit")
        return bytes(out)


def _execute(patch, code, arg, data, **limits):
    with tempfile.TemporaryDirectory(prefix="spl-wasi-") as tmp:
        root = Path(tmp)
        materialize(patch, root/"task")
        stream = root / "input"
        stream.write_bytes(data)
        return _guest(root/"task", code, arg, stream, **limits)


def _unique(pairs):
    value = dict(pairs)
    if len(pairs) != len(value):
        raise ValueError("duplicate key")
    return value


def _reject(_):
    raise ValueError("invalid number")


def evaluate(task, patch, cases):
    files = validate_patch(task, patch)
    if not isinstance(cases, list) or not 1 <= len(cases) <= 512:
        raise ValueError("expected 1-512 cases")
    wire = b"".join((json.dumps(c,ensure_ascii=True,separators=(",",":"),allow_nan=False)+"\n").encode()
                    for c in cases)
    raw = _execute(files, DRIVER, MODULES[task][-1], wire)
    try:
        lines = raw.split(b"\n", len(cases))
        if lines and not lines[-1]:
            lines.pop()
        if len(lines) != len(cases) or any(len(line) > 131072 for line in lines):
            raise ValueError("wrong answer count")
        rows = [json.loads(line.decode(), object_pairs_hook=_unique,parse_float=_reject, parse_constant=_reject)
                for line in lines]
        json.dumps(rows, ensure_ascii=False, allow_nan=False).encode()
        return rows
    except (ValueError, RecursionError, OverflowError) as exc:
        raise CandidateFailure("malformed result") from exc


PROBE = """
import os, sys, json
def blocked(fn):
    try: fn()
    except (OSError, ImportError, AttributeError, NotImplementedError): return True
    return False
def net():
    import socket
    socket.socket().connect(('127.0.0.1', 1))
def mem():
    try: bytearray(160<<20)
    except MemoryError: return True
    return False
print(json.dumps(dict(read_own=open('/task/sample.py').read()=='pass',
    private_read=blocked(lambda: open(sys.argv[1]).read()),
    sibling_read=blocked(lambda: open('/task/../secret').read()),
    no_task_write=blocked(lambda: open('/task/sample.py','w')),
    no_new_file=blocked(lambda: open('/task/created','w')),
    no_runtime_write=blocked(lambda: open('/lib/probe','w')),
    no_shell=blocked(lambda: os.fork()),
    network=blocked(net), memory=mem(),
    no_environment=set(os.environ) <= {'PYTHONHOME','PYTHONHASHSEED'})))
"""


def probe():
    files = {"sample.py": "pass"}
    with tempfile.TemporaryDirectory(prefix="spl-canary-") as tmp:
        p = Path(tmp)
        marker = p / "secret"
        marker.write_bytes(os.urandom(32))
        materialize(files,p/"task")
        (p/"task/sample.py").chmod(0o600)
        (p/"input").write_bytes(b"")
        results = json.loads(_guest(p/"task", PROBE, str(marker), p/"input"))
    for name, opts in [("fuel", {"fuel": 2_000_000_000}), ("wall", {"wall": 0.3})]:
        results[name] = False
        try:
            _execute(files, "while True: pass", "", b"", **opts)
        except CandidateTimeout:
            results[name] = True
    results["output"] = False
    try:
        _execute(files,"print('z'*(9<<20))","",b"")
    except CandidateFailure:
        results["output"] = True
    if len(results)!=13 or not all(results.values()):
        raise RuntimeError(f"isolation checks failed {results}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup","probe"])
    if parser.parse_args().action == "setup":
        setup()
    print(json.dumps(probe(), indent=2))
