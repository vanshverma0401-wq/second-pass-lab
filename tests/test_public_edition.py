"""Release checks for the public edition: what must not be published, and how the published
fingerprints connect to the frozen ones. See docs/PUBLIC-EDITION.md."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import unittest

from blind import fixtures
from pilot.packages import sha
import public_edition

ROOT = Path(__file__).resolve().parents[1]
TEXT = {".py", ".md", ".json", ".csv", ".txt", ".cff", ".yml", ".html", ""}
# Keys that carried account or usage-meter readings in the frozen evidence.
READING_KEYS = {"used", "remaining", "creditsUnchanged", "permitted", "min_remaining", "minimum_remaining",
                "minimum_remaining_percent", "first_remaining", "last_remaining", "subscriptionType"}
# Written in pieces so that this file passes its own check.
PRIVATE_TERMS = ["Apple" + "-linked", "Claude " + "Max", "Max " + "subscription", "usage " + "credits were",
                 "auto" + "-reload", "automatic " + "reload", "@gm" + "ail.com", "@icl" + "oud.com"]


LISTING = "SHA256SUMS"


def listed():
    """The release manifest: path -> SHA-256 for every file of the public distribution."""
    rows = [line.split("  ", 1) for line in (ROOT/LISTING).read_text(encoding="utf-8").splitlines()]
    return {name: digest for digest, name in rows}


def published():
    """The files of the public distribution. Anything else in a working folder, such as a locally
    installed runtime under private/ or the output of a run, is not published and is not scanned."""
    for name in sorted([*listed(), LISTING]):
        yield ROOT/name


def keys(value):
    if type(value) is dict:
        for key, item in value.items():
            yield key
            yield from keys(item)
    elif type(value) is list:
        for item in value:
            yield from keys(item)


class Distribution(unittest.TestCase):
    def test_manifest_lists_only_public_paths(self):
        for name in listed():
            parts = Path(name).parts
            self.assertFalse(Path(name).is_absolute() or ".." in parts, name)
            self.assertNotIn("private", parts, name)
            self.assertNotIn("__pycache__", parts, name)
            self.assertFalse(parts[0].startswith("run-") or parts[0] in (".env", ".venv"), name)

    def test_manifest_matches_the_files(self):
        wrong = [name for name, digest in listed().items()
                 if not (ROOT/name).is_file() or hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != digest]
        self.assertEqual(wrong, [])

    def test_every_tracked_file_is_listed(self):
        try:
            out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("not a Git checkout")
        tracked = {name for name in out.decode().split("\0") if name}
        if not tracked:
            self.skipTest("not a Git checkout")
        self.assertEqual(sorted(tracked ^ {*listed(), LISTING}), [])


class PrivateFields(unittest.TestCase):
    def test_no_usage_readings_in_any_json(self):
        for path in published():
            if path.suffix == ".json":
                found = READING_KEYS & set(keys(json.loads(path.read_bytes())))
                self.assertFalse(found, f"{path.relative_to(ROOT)}: {sorted(found)}")

    def test_no_account_wording_in_any_text(self):
        for path in published():
            if path.suffix in TEXT and "third_party" not in path.parts:
                text = path.read_text(encoding="utf-8", errors="replace")
                # Report the file and the term only, never the file's contents.
                for term in PRIVATE_TERMS:
                    self.assertFalse(term.lower() in text.lower(), f"{path.relative_to(ROOT)}: {term}")
                if re.search(r"/Users/[a-z]", text):
                    self.fail(f"{path.relative_to(ROOT)}: a home folder path")

    def test_readings_are_pass_or_fail_values(self):
        ledger = json.loads((ROOT/"docs/evidence/v04-supervised.json").read_bytes())
        samples = [s for r in ledger["records"] for s in r.get("codex_account_checks", [])]
        samples.append(ledger["post_run_account_check"])
        self.assertEqual(len(samples), 10)
        for sample in samples:
            self.assertEqual(set(sample), {"passed", "utcSeconds"})


class WithheldMaterial(unittest.TestCase):
    def test_sealed_programs_are_fingerprints_only(self):
        sealed = json.loads((fixtures.ROOT/"sealed.json").read_bytes())["tasks"]
        admission = json.loads(fixtures.ADMISSION.read_bytes())["tasks"]
        pool = fixtures.programs()
        self.assertEqual(sum(len(rows) for rows in sealed.values()), 16)
        for task, rows in sealed.items():
            for row in rows:
                for label in ("control", "fault"):
                    self.assertIsNone(pool[row[label]]["program"])
                    self.assertIsNone(pool[row[label]]["fault"])
                # No failing input, expected answer, bank position or per-suite count for a withheld
                # fault: only that it passes the visible examples and fails a hidden one.
                self.assertEqual(admission[task]["programs"][row["fault"]]["witness"], {"sealed": True})
                self.assertEqual(admission[task]["programs"][row["fault"]]["mismatches"],
                                 {"hidden_failed": True, "visible": 0})
                self.assertIsNone(admission[task]["programs"][row["control"]]["witness"])
        open_witnesses = [r["witness"] for t in admission.values() for r in t["programs"].values()
                          if type(r["witness"]) is dict and "index" in r["witness"]]
        self.assertEqual(len(open_witnesses), 16)  # the reviewed first-wave faults only

    def test_sealed_historical_tasks_carry_no_names_or_sources(self):
        schedule = json.loads((ROOT/"docs/natural/schedule.json").read_bytes())
        admission = json.loads((ROOT/"docs/natural/admission.json").read_bytes())["items"]
        second = {job["key"] for job in schedule["jobs"] if job["wave"] == 2}
        self.assertEqual(len(second), 16)
        for key in second:
            self.assertRegex(key, r"^[a-z]+-sealed-[0-9]+$")
            self.assertIs(admission[key]["sealed"], True)
            self.assertFalse({"url", "parent", "evidence", "commit", "name", "adapter"} & set(admission[key]))


class Fingerprints(unittest.TestCase):
    def test_ordinary_hashing_is_plain_sha256(self):
        listing = public_edition.listing()["files"]
        path, row = sorted(listing.items())[0]
        data = (ROOT/path).read_bytes()
        self.assertEqual(sha(data), hashlib.sha256(data).hexdigest())
        self.assertEqual(sha(data), row["public_sha256"])
        self.assertEqual(public_edition.frozen_sha(data), row["frozen_sha256"])
        self.assertEqual(public_edition.frozen_sha(b"anything else"), hashlib.sha256(b"anything else").hexdigest())

    def test_the_translation_is_scoped(self):
        from blind import live
        before = live.sha
        with public_edition.frozen_hashes():
            self.assertIsNot(live.sha, before)
            live.snapshot()
        self.assertIs(live.sha, before)
        with self.assertRaises(ValueError):  # plain hashes: the sources differ from the frozen ones
            live.snapshot()

    def test_listing_matches_this_checkout(self):
        self.assertEqual(public_edition.check(), [])

    def test_stage_configurations_connect_to_the_evidence(self):
        published = public_edition.listing()["configurations"]["stages"]
        built = public_edition.fingerprints()
        self.assertEqual(set(published), set(public_edition.STAGES))
        for stage, row in published.items():
            self.assertEqual(row["frozen_sha256"], public_edition.recorded(stage), stage)
            self.assertEqual(row["public_sha256"], built[stage]["public_sha256"], stage)
            self.assertNotEqual(row["public_sha256"], row["frozen_sha256"], stage)
            if row["rebuilt_from_public_files"]:
                self.assertEqual(built[stage]["frozen_sha256"], row["frozen_sha256"], stage)
            else:  # the historical stage: needs the private task names
                self.assertEqual(stage, "natural")
                self.assertIsNone(built[stage]["frozen_sha256"])

    def test_a_wrong_name_list_is_rejected(self):
        schedule = json.loads((ROOT/"docs/natural/schedule.json").read_bytes())
        neutral = sorted({job["key"] for job in schedule["jobs"] if job["wave"] == 2})
        guess = {key: key.replace("sealed", "guess") for key in neutral}
        self.assertTrue(public_edition.check(guess))
        with self.assertRaises(ValueError):
            public_edition.configuration("natural", dict(list(guess.items())[:-1]))
        from pilot_live import fingerprint
        frozen, _ = public_edition.configuration("natural", guess)
        self.assertNotEqual(fingerprint(frozen), public_edition.recorded("natural"))

    @unittest.skipUnless(os.environ.get("SPL_SEALED_NAMES"), "needs the private list of withheld task names")
    def test_historical_stage_with_the_private_names(self):
        names = json.loads(Path(os.environ["SPL_SEALED_NAMES"]).read_bytes())
        self.assertEqual(public_edition.check(names), [])
        self.assertEqual(public_edition.fingerprints(names)["natural"]["frozen_sha256"],
                         public_edition.recorded("natural"))


if __name__ == "__main__":
    unittest.main()
