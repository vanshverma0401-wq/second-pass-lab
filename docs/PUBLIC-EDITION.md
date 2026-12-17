# Public edition

This repository is the public edition of a study that was frozen on 15 and 16 December 2026. Most of its files are byte-identical to the frozen study copy. This page says what differs, why, and how the published evidence still verifies.

No result, score, count, timing or token total was changed.

## What is withheld

**1. The task pairs that no reviewer saw.** The blinded stage qualified 32 synthetic pairs and the historical stage qualified 32 published fixes. Each stage reviewed 16 and stopped, because its extension rule was not met. The other 16 + 16 were scheduled but never shown to a reviewer. They are withheld so that they stay unseen and can be used as test material in a later wave.

In their place this repository publishes fingerprints:

- [blind/sealed.json](blind/sealed.json) holds the SHA-256 fingerprint of the control and the faulty program of each withheld synthetic pair. With the published seed, these fingerprints reproduce the frozen 128-job schedule exactly, which the tests check.
- In [blind/admission.json](blind/admission.json) each withheld faulty program keeps only its qualification status. Its `mismatches` entry is `{"hidden_failed": true, "visible": 0}`: it passes every visible example and fails at least one hidden example. Its `witness` entry is replaced by `{"sealed": true}`. The frozen entry gave the number of failing inputs in each generated suite and named one failing input by its position in the test bank. The generators are published, so the position would have given away a failing input and the expected answer, and a count equal to the size of a suite would have shown that every input of that suite fails. The qualification check in `blind/live.py` reads the public form unchanged: no visible mismatch, and a hidden failure for faulty programs only.
- In [natural/admission.json](natural/admission.json) the 16 withheld fixes appear as `sealed` entries. Each keeps the fingerprint of its task definition, of both source versions and of both prompts. The project commit, the test reference and the descriptive task name are removed, and the name is replaced by a neutral one in the schedule.

**2. Account details.** The frozen documents named the subscription plans, the sign-in method and individual usage-meter readings of the accounts the study ran on. The public documents say that the operator's existing subscriptions were used with paid overage disabled, and keep the stop rule (stop at 45% remaining, to protect a 40% floor). In the evidence, each usage reading is replaced by a value that says whether it passed the stop rule. The provider adapter reads the plan it requires from a local setting, `SPL_CLAUDE_PLAN`, instead of naming it in the code.

**What is not withheld: the four replies of the supervised handoff.** Everywhere else the study publishes only the hash of a model reply. In the handoff exercise each reply is a one-line answer that is the result itself, and the handoff report prints it. [evidence/v04-supervised.json](evidence/v04-supervised.json) therefore keeps the four replies as recorded, and the checker verifies each against its hash.

**How unseen the withheld pairs are.** They were never shown to a reviewer and are not published. They are not independent material, though. The 16 synthetic pairs belong to the four task families whose other pairs are published here, with the same briefs and test generators. The 16 historical fixes come from the six public projects named in [THIRD_PARTY.md](../THIRD_PARTY.md). A later study can use them as a first unseen wave, and should not treat them as a fresh sample of tasks.

## How the evidence still verifies

The study pins its inputs by SHA-256: each stage records the hashes of its protocol, schedule and source files, and the tests compare those records with the files. Changing a pinned file would break that comparison, so the changes are handled openly:

- [public-edition.json](public-edition.json) lists every changed file with the SHA-256 of the frozen original, the SHA-256 of the public file and the reason. It also carries one fingerprint of all the frozen originals together.
- Ordinary hashing is unchanged: `pilot.packages.sha` is plain SHA-256. The translation lives in one separately named place, [public_edition.py](../public_edition.py). `frozen_sha` returns the frozen hash for the exact bytes of a listed public file, and `frozen_hashes()` makes the four stage modules use it for the length of one block. The tests that compare published files with recorded hashes call these by name.
- [SHA256SUMS](../SHA256SUMS) lists the real hashes of the files published here.

### Stage configurations

Each live stage fingerprints its whole configuration before it runs: schedule, source hashes, tool versions, limits and the interpreter. The ledgers record that fingerprint. Because some sources differ here, each stage has two fingerprints, and `public-edition.json` lists both under `configurations`:

- `frozen_sha256` is the value in the evidence. It is what the stage computed on the frozen copy.
- `public_sha256` is the same configuration with each frozen file hash replaced by the hash of the published file.

`python3 -B -m public_edition` rebuilds both from a checkout and compares them with the list and with the evidence. The procedure is the same for every stage: build the configuration from the published files, set the interpreter to the recorded one (the configuration includes the interpreter's version string, so it is taken from the qualification record in `docs/evidence/v03-qualification.json`), and translate file hashes through the list.

For three stages (first pilot, harder round, blinded review) this reproduces the recorded fingerprint from the published files alone. For the historical stage it cannot, and this page says so plainly: that stage's configuration embeds its schedule, and the schedule names each task. The 16 withheld tasks carry neutral names here, because the original names describe the fix. The frozen fingerprint is reproduced only with the private list of original names, `python3 -B -m public_edition --sealed-names FILE`. The SHA-256 of that list is published as `sealed_names_sha256`, so the list cannot be changed later. A test checks all of this on every run and skips only the step that needs the private list.

What a reader cannot check from this repository is that the private originals have the listed hashes, and that the historical stage's recorded fingerprint follows from the private names. Both are kept privately, together with the withheld pairs, and can be shown to a reviewer on request.

Two more things follow from the changes:

- The controllers and the `replay` and `verify` commands of each stage produce the frozen form of a ledger, with the usage readings. They need the private run folders in any case. The published ledgers are that output with the readings replaced as described above.
- Statements in the dated result reports about "the 32 pairs" describe the full qualified bank. Only the 16 reviewed pairs of each stage are published.

## Files that differ

`public-edition.json` is the complete list. In summary:

| Change | Files |
| --- | --- |
| Withheld task pairs | `blind/calendarflow.py`, `blind/matching.py`, `blind/parcel.py`, `blind/transit.py`, `blind/fixtures.py`, `docs/blind/admission.json`, six task files under `natural/`, `docs/natural/admission.json`, `docs/natural/schedule.json` |
| Account details removed from text | `docs/HANDOFF.md`, `docs/PILOT-RESULTS.md`, `docs/hard/RESULTS.md`, `docs/hard/protocol.md`, `docs/blind/RESULTS.md`, `docs/blind/protocol.md`, `docs/natural/RESULTS.md`, `docs/natural/protocol.md`, `docs/crosscheck/RESULTS.md` |
| Usage readings replaced in evidence | `docs/evidence/v04-supervised.json`, `docs/evidence/v05-ledger.json`, `docs/evidence/v05-analysis.json`, `docs/hard/v06-ledger.json`, `docs/hard/v06-analysis.json`, `docs/blind/v07-wave1.json`, `docs/natural/wave1.json` |
| Code that reads the public form | `pilot_provider.py`, `verify_handoff.py` |
| Tests updated | six files under `tests/` |

New in this edition and not part of the frozen copy: `public_edition.py` and its tests, `repair/quick.py` with its reference values and tests, the python-dotenv snapshots and the licence texts under `third_party/`, and this page.
