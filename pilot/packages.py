"""Export explicit public inputs only. Never copy a directory tree or its history."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent
CONTRACTS = ROOT.parent / "docs" / "CONTRACTS.md"
MODULES = {
    "pilot-001": ("events", "merge", "export"),
    "pilot-002": ("graph", "planner", "report"),
    "pilot-003": ("journal", "allocator", "statement"),
    "pilot-004": ("records", "units", "summary"),
}


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hashes(files):
    return {name: sha(text.encode("utf-8")) for name, text in files.items()}


def brief(task):
    shared, *sections = CONTRACTS.read_text(encoding="utf-8").split("\n## ")
    section, = [s for s in sections if s.startswith(task + " · ")]
    title, body = section.split("\n", 1)
    return (f"# {title.split(' · ', 1)[1]}\n\n"
            "Repair the three Python source modules to satisfy the specification. "
            "Leave the brief and tests unchanged. Run `python3 -B -m unittest test_visible`.\n\n"
            + shared.split("\n", 1)[1].strip() + "\n" + body.rstrip() + "\n")


def modules(task):
    if task not in MODULES:
        raise ValueError("unknown task")
    return {name + ".py" for name in MODULES[task]}


def source(task, reference=False):
    names = modules(task)
    area = ROOT / ("reference" if reference else "public") / task
    if not reference:
        names.add("test_visible.py")
    if area.is_symlink() or area.parent.is_symlink() or not area.is_dir():
        raise ValueError("invalid source directory")
    result = {}
    for name in sorted(names):
        path = area / name
        if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
            raise ValueError("invalid source file")
        result[name] = path.read_bytes().decode("utf-8")
    return result


def public_bundle(task):
    return {**source(task), "brief.md": brief(task)}


def validate_patch(task, patch):
    if type(patch) is not dict or set(patch) != modules(task):
        raise ValueError("provide exactly the three permitted modules")
    for text in patch.values():
        if type(text) is not str or "\0" in text or len(text.encode("utf-8")) > 65536:
            raise ValueError("invalid or oversized source")
    return dict(patch)


def materialize(files, target):
    if not files or any(not re.fullmatch(r"[a-z_]+\.py|brief\.md", name) for name in files):
        raise ValueError("unsafe file name")
    target.mkdir(mode=0o700)
    try:
        for name, text in files.items():
            path = target / name
            path.write_bytes(text.encode("utf-8"))
            path.chmod(0o400)
    except BaseException:
        shutil.rmtree(target)
        raise


def export(task, name):
    if not re.fullmatch("run-[a-zA-Z0-9_-]+", name):
        raise ValueError("use a fresh run-* directory name")
    files = public_bundle(task)
    materialize(files, Path(name))
    return hashes(files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=MODULES)
    parser.add_argument("name")
    args = parser.parse_args()
    try:
        print(json.dumps(export(args.task, args.name), sort_keys=True, indent=2))
    except (ValueError, OSError) as error:
        parser.error(str(error))
