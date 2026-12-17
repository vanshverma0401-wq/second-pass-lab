# Release notes

## v1.0.0 · December 2026

The first public release. It closes the exploratory phase of the project.

### What is in it

- The harness: a resumable coordinator, scheduler, run store, isolated WebAssembly executor, session adapters for Claude Code and Codex, scoring and audit code.
- Seven recorded stages (protocols 0.2 to 0.7, build versions 0.1 to 0.11): supervised handoff, first pilot, harder round, blinded review, historical fixes, parser repair trial and cross-project patch decisions.
- The protocol for each stage with the redacted ledgers, schedules, scorecards and analyses.
- A portable replay of the parser repair trial that recomputes all 3,981,312 evaluations and matches the recorded totals. It reproduces how each candidate patch scored. Which patch each feedback route selected comes from the recorded decisions.
- A technical report ([Markdown](docs/technical-report.md), [PDF](docs/technical-report.pdf)), an offline demo and a roadmap.
- 180 unit tests that run on the Python standard library alone, and a workflow that runs them on Linux.

### Checked for this release

On Linux with Python 3.12, from a clean copy with no accounts and no model calls:

- the full test suite passes (180 tests, of which 16 are skipped because they need macOS isolation, the locally built WebAssembly guest or the private list of withheld task names; in a copy unpacked from the release archive a 17th, the comparison with Git's file list, is skipped as well);
- the demo rebuilds to a byte-identical report;
- the pilot, harder-round, blinded-review and handoff analyses recompute from the published evidence;
- the parser repair trial replays in full and every total matches the published table;
- `python3 -B -m public_edition` confirms the listed file hashes and stage configuration fingerprints, and the release checks, which read the files listed in `SHA256SUMS`, find no account reading, and find nothing about a withheld task beyond what is published on purpose: its fingerprints and its qualification metadata, such as the record that it passes the visible examples and fails a hidden one.

### Not in this repository

- Raw model replies, prompts, usage logs and account data. The ledgers carry their hashes. The one exception is the supervised handoff, whose four one-line replies are its result and are published.
- The 32 qualified task pairs that no reviewer saw, and the failing-input records and per-suite failure counts that would help rebuild 16 of them. Their fingerprints and qualification status are published so they can be used later as unseen test material.
- Subscription plan names, sign-in details and usage-meter readings. The stop rule is published, and each reading is recorded as a pass or a fail.
- The private development history. Commit identifiers cited in the stage reports refer to it.
- Source code of the six open-source projects used in the historical stage, apart from four snapshots of one python-dotenv file. See [THIRD_PARTY.md](THIRD_PARTY.md).

- The WebAssembly guest and runtime. See [docs/BUILD.md](docs/BUILD.md).

[docs/PUBLIC-EDITION.md](docs/PUBLIC-EDITION.md) lists every file and every stage configuration that differs from the frozen study copy, with the SHA-256 of both versions. `python3 -B -m public_edition` checks a checkout against that list.

### Known limits

- The main research question is open. Checking changed almost no real feedback, so the comparison the harness was built for has not yet been observed on live writers. This is too little variation to estimate an effect, not evidence of no effect.
- Independent human review of the tasks, checks and reports is pending.
- Live sessions and the cross-project trial cannot be rerun from this repository alone.
- The two offline protocols were written before their runs but never committed to the development history, unlike the four live-stage protocols.
- All tasks published here are development material only.
