# Offline validation · 15 December 2026

Git commit `e8c8395` preserves the extracted contents of Second-Pass-Lab.zip. The archive SHA-256 was `6a47bd29fd2fd0d99485de530cd33f957e053c5494a99341dc886148695753d3`. All 39 entries in the supplied manifest matched before editing. These hashes check file consistency.

## What ran

- Used Python 3.12.16 on the MacBook Air, with standard-library code only. System Python 3.9.6 is older than the project's 3.10 minimum. The local virtual environment is excluded from Git.
- Passed the 13 original tests. Regenerated the demo JSON, HTML, pilot schedule and blank scorecard. All four matched the original files byte for byte. Visually checked the desktop dashboard and exercised all three cases, the findings filter and the hash panel.
- Added four rehearsal tests and three analysis tests. **20 tests passed in total.**
- Checked the local CLI versions only. Codex reported 0.177.4 and Claude Code reported 2.1.6. No model was dispatched for the study. The pilot scorecard is blank.

## What the examples establish

| Scripted task | Original draft | All comments | Reproduced comments only | Interpretation |
| --- | --- | --- | --- | --- |
| Replay selection | Fail | Pass | Pass | The repeated-frame example reproduces the defect. |
| Stock reservation | Pass | Fail | Pass | Withholding bad advice protects a working draft. |
| Training streak | Fail | Pass | Fail | A weak example conceals a real bug. Filtering removes a useful warning. |

The candidate choices are scripted. Python executes the checks. These three cases demonstrate mechanisms and are excluded from the pilot.

## What changed

[rehearse.py](../rehearse.py) saves local jobs, their outputs and an event history in SQLite. It runs only the trusted replay-selection example. Two scripted writers share the same example and reviews, so the 12 candidate records contain only two distinct patches. Each review pair carries a source ID, original digest and delivered feedback digest.

A test exits abruptly just after committing the first review. The next process executes the remaining 13 scripted sessions and one scoring step. A further resume performs no new work. Tests cover changed seeds, corrupted digests, missing output, directory boundaries and byte-identical output across a restart. The [rehearsal tests](../tests/test_rehearsal.py) exercise local transaction recovery. They do not establish safety for interrupted remote requests.

[analyze.py](../analyze.py) now distinguishes a failed test from a timeout, invalid response or blocked session. Only fail-to-pass counts as a repair and only pass-to-fail counts as a regression. The broader pass transitions are reported separately. Undefined rates are null. The primary paired comparison still counts every non-pass as zero, following the existing protocol. See [transition tests](../tests/test_transitions.py).

The current rehearsal lacks live adapters, a robust response to ambiguous in-flight calls and an isolation boundary for untrusted code. It stores results in SQLite. The separate immutable file store and failure handling in [the build plan](BUILD.md) remain open.

## Reproduce locally

Run these in the repository with Python 3.10 or later. On this Mac, activate the local environment with `source .venv/bin/activate`. Each new run needs fresh directory names.

```sh
shasum -a 256 -c SHA256SUMS
python3 -B -m unittest discover -s tests -v
python3 -B demo.py run --out run-check-demo
cmp demo/report.json run-check-demo/report.json
cmp demo/report.html run-check-demo/report.html
python3 -B schedule.py --tasks 4 --seed 17 --seconds 300 > run-check-demo/plan.json
cmp docs/pilot-plan.json run-check-demo/plan.json
python3 -B analyze.py run-check-demo/plan.json --template run-check-demo/scorecard.csv
cmp docs/scorecard.csv run-check-demo/scorecard.csv
python3 -B rehearse.py run-check-queue > run-check-demo/first.json
python3 -B rehearse.py run-check-queue --resume > run-check-demo/restart.json
cmp run-check-demo/first.json run-check-demo/restart.json
```

The kickoff rehearsal output had SHA-256 `b0af012cf4dd949a156b0066fed250c8a3264ba9d142cc4ec810c3ea019b1bf6`. The saved run is local and excluded from Git. The bundled [demo](../demo/report.html) opens offline.
