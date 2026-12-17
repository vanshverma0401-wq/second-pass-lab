# Build plan

## A practical product and a separate experiment

In everyday use, the whole handoff should require one task brief. A developer names the repository, allowed files, success criteria, test command and limits. The writer works alone in a disposable branch. A reviewer inspects a frozen snapshot. A checker tries to reproduce each reported failure. The writer has one opportunity to revise. The developer receives the patch, the before-and-after tests, verified findings, unresolved concerns, total usage and a recommendation. The developer decides whether to merge. For ordinary development, surface an unverified comment as an advisory when the requirement has no executable check.

In research mode, use planned, isolated comparisons without human edits or automatic review loops. Never train a participant on hidden failures from an earlier condition. Do not point a participant at this development directory. The controller, the participants and the scorer have different inputs.

## Milestones and acceptance tests

| Target | Deliverable | Acceptance check |
| --- | --- | --- |
| v0.1 · included | Scripts, three calibration tasks, example review decisions, schedule, analysis and report | Run all tests, regenerate the JSON and check it against the bundled data |
| v0.2 · [verified](V02.md) | Offline queue, failure accounting and read-only output store | Execute 16 simulated sessions and one scoring step. Kill after saving a review. Resume without calling a finished job again. Both writers have six candidate records and the same paired hashes |
| v0.3 · [offline checks passed](V03.md) | Task packager, trusted example checker, isolated evaluator and four synthetic multi-file tasks | Verify canary isolation, check references and catch every seeded defect. Human audit and isolation for untrusted patches remain open |
| v0.4 · [both directions verified](HANDOFF.md) | One supervised development handoff through each CLI on disposable content | Enforce a time cap. Reject disallowed changes. On malformed output, stop with a recorded reason. Record actual usage or unknown. Require explicit data and cost approval for live sessions |
| v0.5 · [pilot closed](PILOT-RESULTS.md) | Four-task feasibility pilot, then reproducible analysis | Account for every scheduled candidate, preserve pairing and reproduce scores in a clean evaluator. Inspect disagreements before designing a larger study |
| v0.6 · [completed at 64](hard/RESULTS.md) | Four harder development tasks, independent AI predictions and conditional extension | All sessions completed and replay agreed. The condition for 128 did not hold. |
| v0.7 · [closed at 64](blind/RESULTS.md) | Blinded review of matched controls and seeded faults | Verified 64 distinct sessions, all 32 claims, the paired summary and the decision to stop. |
| v0.8–0.9 · [historical review](natural/RESULTS.md) | Historical regression bank and paired review | 32 qualified pairs, 64 verified sessions, matching offline replay and a separate parser sensitivity check. |
| Later | Local project mode for real development plus a new independent study | Test on approved non-private patches first. Track time, manual interventions and regressions. Keep engineering logs out of the confirmatory study |

## Blinded review

Run `python3 -B analyze_blind.py` to verify the [redacted evidence](blind/v07-wave1.json) and [pair table](blind/v07-pairs.csv). The [report](blind/RESULTS.md) explains the separate private replay. Keep the [program bank](../blind/fixtures.py), label map and schedule outside reviewer workspaces. The [protocol](blind/protocol.md) closed the second wave without dispatch.

## Harder development tasks

The [new contracts](hard/contracts.json), [protocol](hard/protocol.md) and [independent review](hard/independent.md) precede the four 16-session task blocks. The [new report](hard/RESULTS.md) lists offline verification commands. Use the original pinned runtime. Only the operator with the private capture can replay raw outputs. The hard task modules include private keys and must never be mounted in a participant workspace. The [input adapter](../hard/io.py) exports only the public data and assigned dependencies.

## Pilot execution and offline replay

The [protocol amendment](STUDY.md) allowed the blind AI task review for this exploratory pilot only. The human worksheet is still open. The [pilot report](PILOT-RESULTS.md) includes the measurement limits and a verification recipe. The earlier native worker remains restricted to the original authored programs. Every submitted program ran as a WASI guest.

The original Mac used Python 3.12.16, wasmtime 51.0.0 and a pinned CPython 3.14.9 WASI archive. On a fresh host with the required sandbox tool, use a clean Python environment and the following setup to reproduce the guest checks. Skip setup on a host with an existing pinned guest. The setup command verifies the downloaded archive against the SHA-256 in [pilot_wasi.py](../pilot_wasi.py) before extraction. Keep the runtime and private capture outside version control.

```sh
python3 -m pip install wasmtime==51.0.0
mkdir -p private/wasm
curl --fail --location --output private/wasm/py.zip https://github.com/brettcannon/cpython-wasi-build/releases/download/v3.14.9/python-3.14.9-wasi_sdk-24.zip
python3 -B pilot_wasi.py setup
python3 -B pilot_admission.py
```

The guest receives case inputs on standard input. It has a 128 MiB linear-memory limit, 60 billion fuel units per batch, 20 seconds, 8 MiB total stdout, 128 KiB per answer and 16 KiB stderr. Only input modules and runtime libraries are mounted read-only. Expected results and comparisons stay outside. Repeated calls test state contamination within a batch. Measurement has limits because the driver and solver share an interpreter. Run private replay only on the original host with the frozen sources and verified private capture.

### Supervision record

The one-position controller was supervised externally in this chat. Its argument is a monitoring receipt supplied by the operator. It cannot query the accounts or independently enforce billing. The supervisor compared the active account and credit balance with the initial readings, required ordinary usage and more than 45% remaining across reported Codex windows, and checked both subscription controls. It supplied a fresh time-stamped receipt, sampled while waiting, refreshed a 25-second local lease, wrote a stop marker on an unsafe reading and saved checks after each command. Polling timestamps have limited resolution. See the pilot report for coverage. The provider checked CLI hashes, versions and authentication on each call. Only a new, explicitly authorized study should dispatch additional sessions. No daemon or continuing authorization is in effect.

## Original v0.2 implementation ticket

Build a Python coordinator that consumes the plan emitted by schedule.py. All work in this ticket is offline. Use fake implementations of the same adapter interface as future providers. Do not start subprocesses for providers. Test failures with deterministic, bounded scripts.

1. Introduce `Job(id, task, role, input_digests, limits)` and `Result(state, artifact_digest, exit_reason, elapsed_ms, usage)`. Use a unique `(run_id, job_id)` key. Hash canonical JSON with SHA-256. Save a snapshot of the plan and refuse to resume under changed inputs.
2. Store jobs and append-only state events in SQLite. Claim a ready job in one transaction. A completion is valid only when the file contents, saved digest and final state agree. Save via temporary file, flush and rename. Use private modes and a separate run directory. Never treat a stale in-flight provider call as safe to repeat.
3. Run only when dependencies are complete. In blocked branches record an explicit reason. Give the reviewer no write access. Route the same parsed review to both branches. The filtered route gets an exact order-preserving subset. Forward no verification traces.
4. Produce one terminal record per scheduled arm, even if earlier work failed. The trusted scorer starts only after all branches for that task are locked or terminal. Make task results unavailable to the next participant session.
5. Check job order, crash recovery, a deliberately corrupted saved digest, a rejected path, an unavailable tool, missing usage fields, and a timeout. Repeat from a clean directory and compare content hashes, ignoring clock and host fields. Tests must establish zero external requests.

## Design notes for provider access

Use [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode) and [Claude Code programmatic mode](https://code.claude.com/docs/en/headless) behind two narrow adapters. Check installed versions, authorized authentication, available flags, model identity and billing before the first live session. A command such as `codex exec` or `claude -p` can involve multiple provider requests. Claude's bare mode has different authentication requirements. Avoid assuming that a paid chat plan funds a background run.

Start with the same public snapshot, task prompt and allowed actions. The coordinator passes only resolved contents, never internal job names or labels. Validate provider output against a fixed schema, stripping metadata without changing claims. Fail closed on unavailable limits, undisclosed charges or a change to the selected configuration. Avoid recursive delegation and uncontrolled retries.

On a MacBook Air, use a dedicated source-only directory outside synced/private project trees. Keep provider credentials in the provider process only. Run untrusted generated code in a separate disposable sandbox or VM with enforced resource and network controls. Do not give the sandbox host credentials, the oracle or hidden files. The trusted side should issue inputs and compare outputs outside the candidate process. Validate returned patches for allowed paths, size and file type. No host shell execution of generated code. Worktrees help with concurrent edits but share repository history and are not an isolation boundary.

The Mac Studio is optional for later CPU-heavy verification or a separate local-model replication. Require an idle Studio, a separate job namespace and explicit authorization for transfer and execution. Keep private experiments, local model files, signed receipts and user data entirely separate. Running a CLI on a Mac may send its context to a hosted provider.

## After the pilot

When no reliable automated checker exists, present the finding to a human with the uncertainty attached. Do not treat a reviewer’s confidence as evidence. If filtering systematically drops valid concerns, test an advisory route on fresh tasks. If it works only for easily specified behavior, limit deployment to that class. Consider a count-matched random subset of claims as a further control for context length.
