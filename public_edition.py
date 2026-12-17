"""Connect the public edition to the frozen study copy. See docs/PUBLIC-EDITION.md.

The study pins its inputs by SHA-256. Some pinned files differ in the public edition, so two sets of
fingerprints exist: those of the frozen originals, which the evidence records, and those of the files
published here. docs/public-edition.json lists both for every changed file and for every stage
configuration. This module is the only place where one is translated into the other.

    python3 -B -m public_edition                  compare the published values with this checkout
    python3 -B -m public_edition --sealed-names F also reproduce the historical stage's frozen
                                                  fingerprint; F is the private list of task names
"""
import argparse
import contextlib
import hashlib
import importlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LISTING = ROOT / "docs" / "public-edition.json"

# stage -> (module with snapshot(), evidence file, key of the recorded fingerprint)
STAGES = {
    "pilot": ("pilot_live", "docs/evidence/v05-analysis.json", "snapshot_sha256"),
    "hard": ("hard.live", "docs/hard/v06-analysis.json", "snapshot_sha256"),
    "blind": ("blind.live", "docs/blind/v07-wave1.json", "configuration_sha256"),
    "natural": ("natural.live", "docs/natural/wave1.json", "configuration_sha256"),
}
# Each configuration records the interpreter of the original runs. Reproducing a fingerprint on
# another interpreter means using this recorded value, as docs/evidence/v03-qualification.json has it.
INTERPRETER = ("docs/evidence/v03-qualification.json", "environment", "python")


def listing():
    return json.loads(LISTING.read_bytes())


def frozen_sha(data, files=None):
    """SHA-256 of data, except that the exact bytes of a listed public file give the SHA-256 of its
    frozen original. Ordinary hashing stays in pilot.packages.sha."""
    files = listing()["files"] if files is None else files
    digest = hashlib.sha256(data).hexdigest()
    known = {row["public_sha256"]: row["frozen_sha256"] for row in files.values()}
    return known.get(digest, digest)


@contextlib.contextmanager
def frozen_hashes():
    """Inside this block the four stage modules compare the published files as stand-ins for their
    frozen originals: their hash checks use frozen_sha. Outside it they use plain SHA-256, and the
    blinded stage's own source check then fails on purpose, because its sources differ here."""
    files = listing()["files"]
    modules = [importlib.import_module(name) for name, _, _ in STAGES.values()]
    saved = [module.sha for module in modules]
    try:
        for module in modules:
            module.sha = lambda data: frozen_sha(data, files)
        yield
    finally:
        for module, function in zip(modules, saved):
            module.sha = function


def interpreter():
    path, section, key = INTERPRETER
    return json.loads((ROOT / path).read_bytes())[section][key]


def _swap(value, table):
    """Replace every string that is a key of table, at any depth."""
    if type(value) is dict:
        return {key: _swap(item, table) for key, item in value.items()}
    if type(value) is list:
        return [_swap(item, table) for item in value]
    return table.get(value, value) if type(value) is str else value


def recorded(stage):
    _, path, key = STAGES[stage]
    return json.loads((ROOT / path).read_bytes())[key]


def configuration(stage, sealed_names=None):
    """Return (frozen, public) configurations of one stage, rebuilt from this checkout.

    frozen: what the stage's snapshot() gave on the frozen copy, with the recorded interpreter.
    public: the same with every frozen file hash replaced by the hash of the published file.
    The historical stage embeds its schedule, in which the 16 withheld tasks carry neutral names.
    Its frozen form therefore needs sealed_names, the private map from neutral to original name.
    Without it the first value is None.
    """
    from pilot_live import fingerprint  # noqa: F401  (keeps the import order of the study modules)
    module = importlib.import_module(STAGES[stage][0])
    files = listing()["files"]
    with frozen_hashes():
        config = module.snapshot()
    config = dict(config, python=interpreter())
    public = _swap(config, {row["frozen_sha256"]: row["public_sha256"] for row in files.values()})
    if stage != "natural":
        return config, public
    if sealed_names is None:
        return None, public
    neutral = sorted({job["key"] for job in config["plan"]["jobs"] if job["wave"] == 2})
    if sorted(sealed_names) != neutral or len(set(sealed_names.values())) != len(neutral):
        raise ValueError("the name list does not match the withheld tasks")
    jobs = [dict(job, key=sealed_names.get(job["key"], job["key"])) for job in config["plan"]["jobs"]]
    return dict(config, plan=dict(config["plan"], jobs=jobs)), public


def fingerprints(sealed_names=None):
    """Fingerprints of the four stage configurations as rebuilt from this checkout."""
    from pilot_live import fingerprint
    result = {}
    for stage in STAGES:
        frozen, public = configuration(stage, sealed_names)
        result[stage] = dict(frozen_sha256=None if frozen is None else fingerprint(frozen),
                             public_sha256=fingerprint(public))
    return result


def names_fingerprint(sealed_names):
    from pilot.packages import encode
    return hashlib.sha256(encode(sealed_names)).hexdigest()


def check(sealed_names=None):
    """Compare this checkout with docs/public-edition.json and the evidence. Return a list of problems."""
    published = listing()["configurations"]
    problems = []
    if published["interpreter"] != interpreter():
        problems.append("interpreter")
    if sealed_names is not None and names_fingerprint(sealed_names) != published["sealed_names_sha256"]:
        problems.append("the name list is not the one fingerprinted in docs/public-edition.json")
        sealed_names = None
    built = fingerprints(sealed_names)
    for stage, row in published["stages"].items():
        if row["frozen_sha256"] != recorded(stage):
            problems.append(stage + ": listed frozen fingerprint differs from the evidence")
        if built[stage]["public_sha256"] != row["public_sha256"]:
            problems.append(stage + ": public fingerprint differs")
        frozen = built[stage]["frozen_sha256"]
        if frozen is None:
            if row["rebuilt_from_public_files"] is not False:
                problems.append(stage + ": frozen fingerprint was not rebuilt")
        elif frozen != row["frozen_sha256"]:
            problems.append(stage + ": frozen fingerprint differs")
    for path, row in listing()["files"].items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != row["public_sha256"]:
            problems.append(path + ": file differs from the listed public hash")
    return problems


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sealed-names", type=Path, help="private JSON map from neutral to original task name")
    args = parser.parse_args()
    names = json.loads(args.sealed_names.read_bytes()) if args.sealed_names else None
    found = check(names)
    report = dict(matches_public_edition_listing=not found, problems=found,
                  historical_stage_frozen_fingerprint="rebuilt" if names and not found else "not rebuilt (needs --sealed-names)",
                  stages=fingerprints(names if not found else None))
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(1 if found else 0)
