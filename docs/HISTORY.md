# Second Pass Lab · Project history

> One dated record of how the project was built, in two parts. Part 1 is the delivery plan as it stood on 16 December 2026: what was built and decided at each step. Part 2 is the project front page as it stood on the same day, including the older offline commands, which run from the repository root. Neither part is the current overview. For that, read the [README](../README.md) and the [roadmap](../ROADMAP.md).

## Part 1 · Delivery log

**16 December 2026 · Offline patch evaluation complete**

The [historical review](natural/RESULTS.md) covered six projects and surfaced shared behavior that would be missed by using a fixed revision as the sole reference. In the [blinded review](blind/RESULTS.md), both tools detected all 16 seeded faults with zero false alarms. Verification removed none of 32 claims. The [64-session development round](hard/RESULTS.md) produced eight passing drafts and 16 empty reviews. The [first pilot](PILOT-RESULTS.md) yielded only two claims, both about the same real bug. Neither round created a difference in delivered feedback. No further provider sessions are scheduled.

### Progress and dependencies

| Status | Milestone | Result or next decision |
| --- | --- | --- |
| Dec 15 · Complete | Offline prototype | The original dashboard reproduced all three examples. A scripted review survived a restart. [Kickoff](KICKOFF.md) |
| Dec 15 · Complete | v0.2 · Coordinator | All 120 seeded schedules and their replays agreed. Every simulated run retained all 48 records, including failures. [Recovery](V02.md) and [stress test](V03.md) |
| Dec 15 · Offline checks passed | v0.3 · Four multi-file tasks | Two matching runs each checked 48,171 distinct task inputs. The references agreed with independent answers and all seeded defects were detected. [Verification](V03.md) |
| Dec 15 · Exploratory checks passed | Independent review and isolation | [Blind AI predictions](review/independent.md) matched all ten answers. The [bounded WASI guest](evidence/v05-admission.json) passed 13 probes. [Human review](TASK-REVIEW.md) remains open. |
| Dec 15 · Complete | v0.4 · Supervised handoff | All [four sessions](HANDOFF.md) completed. Both drafts passed 10 of 10 inputs and both reviews were correct. No extra spending was observed. |
| Dec 15 · Closed | v0.5 · Feasibility pilot | [57 live sessions, seven blocked](PILOT-RESULTS.md). The sealed queue accounts for 48 candidate rows. Two scoring passes agreed for all 12 distinct programs. |
| Dec 15 · Complete | Software controls | On [13 seeded faults](evidence/v05-scripted-controls.json), the filter kept reproducible claims and withheld the other examples. These checks are excluded from the live study. |
| Dec 15 · Complete | v0.6 · Four harder tasks | [64 distinct sessions](hard/RESULTS.md) with no retries. Both scoring runs matched. Each program also passed 128 extra boundary cases. |
| Dec 15 · Stopped at 64 | Conditional extension to 128 | No pair met the [rule fixed before dispatch](hard/protocol.md). No additional calls were made. |
| Dec 15 · Closed | v0.7 · [Blinded diagnosis](blind/RESULTS.md) | 64 verified reviews across 16 matched pairs. Neither [extension criterion](blind/protocol.md) was met. |
| Dec 15 · Closed | v0.8–0.9 · [Public historical changes](natural/RESULTS.md) | Qualified 32 pairs and completed 64 reviews on 16 pairs. The second wave remained unused. |
| Dec 15 · Complete | v0.10 · [Parser repair](repair/protocol.md) | One changed choice in eight, no difference on primary inputs. |
| Dec 16 · Complete | v0.11 · [Cross-project patch decisions](crosscheck/RESULTS.md) | 14 pairs, 56 archived reviews, 33 confirmed claims. Checking prevented 12 artificial reversals and changed no actual review decisions. |

### Current decision

Prioritize reviews where two plausible claims disagree with independent evidence. Keep naturally occurring disagreements and deliberately mixed feedback separate. Freeze a comparison of live writers on identical drafts with all, verified or no advice. Measure useful repairs, regressions, abstentions, time and cost. Human review remains pending. Live work stays paused while the shared quota is below the reserve.

For the later team mode, let either agent request a counterexample and invite the other to debug the same issue. Test joint planning and shared debugging against a solo agent under equal budgets. Keep this future product work separate from the controlled study.

### Earlier decision after the synthetic review

The blinded review ended at 64. The other 16 pairs remain unused by live reviewers. The most selective fault failed just one hidden input, yet both tools supplied distinct working counterexamples. More of the same short programs would give little information about what happens when feedback is wrong.

1. Seek longer changes with natural mistakes and independently documented expected behavior. Preserve matched clean examples, avoid private projects and separate development data from any confirmatory set.
2. Keep executable false alarms, faulty expectations on genuine failures, missing evidence and missed faults separate. Decide in advance how to handle claims about behavior that cannot be exercised by an example.
3. Before confirmatory work, obtain human review and specify sampling, exclusions, effect size and precision. Evaluate revision quality only on a design that can produce different feedback for the two conditions.

### The research decision

Does passing along only independently reproduced review findings prevent bad edits without losing useful repairs? For each writer, save one draft and one cross-tool review. Send all findings to one fresh revision and only reproducible findings to another. Keep the revision instructions and limits equal. Use separate hidden tests after all outputs for the task are locked.

The [exploratory protocol](STUDY.md) compares six versions per writer, including the original draft, a retry without comments and two same-tool review conditions. Each task needs 2 drafts, 4 reviews and 10 revisions. Four tasks yield 64 planned sessions and 48 candidate records. **Only four tasks are independent.** This pilot can show whether the experiment works. It cannot establish which tool is better or whether the filter works in general.

[Xiang et al.](https://arxiv.org/abs/2607.21656) found that review outcomes varied by direction on their programming tasks. [Jin and Chen](https://link.springer.com/article/10.1007/s10515-026-00638-5) evaluated proposed fixes with tests, and [Song et al.](https://arxiv.org/abs/2610.36010) studied a learned review verifier. Our narrower comparison holds the draft and review fixed and measures both repairs gained and working solutions lost. A broader literature review is needed before claiming novelty.

### Research record

The owner set scope, resource limits and the human-review exception. ChatGPT and Codex supported design and implementation. A separate Codex reader audited the task packages. Codex and Claude Code participated in the pilot. A public release or paper is a separate decision.

## Part 2 · Lab log

When should a coding agent act on a review? This project tests what happens when the writer gets every claim or only the claims that an independent check can reproduce.

**16 December 2026 · [Cross-project results](crosscheck/RESULTS.md) · [Blinded review](blind/RESULTS.md) · [Harder development round](hard/RESULTS.md) · [First pilot](PILOT-RESULTS.md) · [Research plan](#part-1--delivery-log)**

### Which changes did verification prevent?

Across 14 historical fixes, checking the feedback changed **0 of 56 decisions** on saved reviews. All 33 claims were supported. The checker blocked all 12 deliberately false reversals in separate controls. The [two-hour evaluation](crosscheck/RESULTS.md) tested published patches and leaves live writer performance open. In the earlier [two-parser trial](repair/results.json), one of eight choices changed and the primary failure counts stayed the same. A difference appeared only on a secondary compatibility check outside the [primary scope](repair/protocol.md).

### Historical Python fixes

[64 reviews across six public projects](natural/RESULTS.md) demonstrated all 16 selected historical fixes. Both reviewers also flagged the same two corrected snapshots. A targeted check of 16,384 parser evaluations across four snapshots confirmed a mismatch between the task description and shared behavior. The [extension rule](natural/protocol.md) closed collection at 64.

### Blinded review

Both reviewers demonstrated all 16 seeded faults and raised no false alarms on 16 matched controls. All 32 submitted examples reproduced and differed from the qualification inputs. Checking removed no claims. The [decision rule](blind/protocol.md) closed this exploratory round after 64 sequential sessions. Human review is pending.

[Results and worked example](blind/RESULTS.md) · [Matched pairs](blind/v07-pairs.csv) · [Redacted evidence](blind/v07-wave1.json)

```sh
python3 -B analyze_blind.py
```

### Harder development round

All 64 sessions completed one at a time. Eight drafts passed, all 16 reviews were empty and all 40 revisions kept the original code. Checking the reviews changed no feedback. Under the [conditional extension rule](hard/protocol.md), the run ended at 64. A fresh process reproduced all 16,560 comparisons. These [results](hard/RESULTS.md) leave the effect of filtering unresolved.

[Scorecard](hard/v06-scorecard.csv) · [Session ledger](hard/v06-ledger.json) · [Paired analysis](hard/v06-analysis.json) · [Independent AI review](hard/independent.md)

```sh
python3 -B analyze.py docs/hard/plan.json --scores docs/hard/v06-scorecard.csv
```

### First pilot

Across four synthetic tasks, the filter changed **none of 14 live reviews**. Twelve were empty and both submitted claims reproduced the same defect. The no-feedback revision also repaired it. These observations leave the value of filtering unresolved.

Of 64 sequential slots, 57 reached a provider. One draft failed the JSON contract, blocking seven dependent sessions. Of 48 candidate records, 41 passed, one failed tests, one was invalid and five were blocked. A fresh process reproduced the scores for all 12 distinct programs. The [blind AI review](review/independent.md) is complete. Human review remains pending.

This project was developed collaboratively with AI assistance. Review the [scorecard](evidence/v05-scorecard.csv), [session ledger](evidence/v05-ledger.json) or [analysis](evidence/v05-analysis.json). Recalculate the paired results without accounts, private captures or model calls.

```sh
python3 -B analyze.py docs/pilot-plan.json --scores docs/evidence/v05-scorecard.csv
```

The earlier [offline verification](V03.md), scripted examples and [four-session development handoff](HANDOFF.md) remain separate from the measured pilot.

### Inspect the new task packages

Read the [contracts](CONTRACTS.md) and [review worksheet](TASK-REVIEW.md). To try the offline evaluator on this Mac, activate the project Python environment and use a fresh output name. This earlier worker requires macOS with `sandbox-exec`. Use the bundled programs only.

```sh
python3 -B -m pilot.probe
python3 -B -m pilot.qualify run-check --seed 17 --count 100
```

For a separate disposable JSON example, run `python3 -B handoff.py run-handoff`. The [handoff notes](HANDOFF.md) explain the allowed data, spending limit and remaining checks. The rehearsal writes four prompt files and a local receipt without invoking a provider.

### Run the offline coordinator

Use Python 3.10 or later on macOS or Linux. From the project folder, choose a new run name and keep the original settings when resuming.

```sh
python3 -B coordinator.py run-full --plan docs/pilot-plan.json
python3 -B coordinator.py run-full --plan docs/pilot-plan.json --resume
```

Open `run-full/report.json` for the saved result. This exercises 64 scripted sessions using the three bundled examples, with one repeated. Omitting `--plan` runs one 16-session block. See [V0.2](V02.md) for failure simulations and recovery. The output uses calibration IDs so the live pilot validator rejects it. No model calls or arbitrary external patches are supported.

Open [the interactive demonstration](../demo/report.html) in a web browser. It works offline. The examples are original and synthetic. Reviewer comments and proposed patches are scripted. The runner actually calls the example functions, evaluates counterexamples, runs the tests and hashes the results. The scripted demo has no model measurements.

### First five minutes on a Mac

Unzip the folder. In Finder, open it, then open the **demo** folder and double-click **report.html**. Try the last example. The reviewer correctly notices a potential streak bug, but the supplied example passes. A strict filter loses a useful clue.

To reproduce it, open Terminal, type `cd `, drag the extracted **Second-Pass-Lab** folder into Terminal, then press Return. Use Python 3.12 for the current test suite. The scripted demo itself uses only the standard library. WASI integration tests require the [pinned local guest](BUILD.md).

```sh
python3 --version
python3 -B -m unittest discover -s tests -v
python3 -B demo.py run --out run-01
open run-01/report.html
```

Choose a fresh output directory on each run. To compare the scored data with the packaged report, run `cmp demo/report.json run-01/report.json`. No output and exit 0 mean equal bytes. The demonstration uses trusted bundled Python only. **Never run submitted patches using the demo or give participants this directory.** This checkout contains solutions and test material. Temporary directories avoid ordinary file collisions and offer no security isolation.

| Calibration task | Draft | All comments | Reproduced only |
| --- | --- | --- | --- |
| Replay selection | Fail | Pass | Pass |
| Stock reservation | Pass | Fail | Pass |
| Training streak | Fail | Pass | Fail |

The display above summarizes three different scripted mechanisms. Do not combine them into a success rate.

### What to open next

| Path | What's inside |
| --- | --- |
| [BUILD.md](BUILD.md) | Engineering milestones, practical handoff design, local data boundaries and acceptance criteria |
| [STUDY.md](STUDY.md) | Frozen exploratory protocol, endpoints, allocation, costs and limitations |
| [PILOT-TASKS.md](PILOT-TASKS.md) | Four implemented development tasks awaiting independent human review |
| [pilot-plan.json](pilot-plan.json) | Job order and dependencies. The scheduler never runs a job |
| [scorecard.csv](scorecard.csv) | Empty 48-row analysis template. No fabricated observations |
| [../prompts](../prompts) | Original templates. The pilot used [../pilot_io.py](../pilot_io.py) |
| [../demo/report.json](../demo/report.json) | Auditable scripted decisions, outputs and SHA-256 hashes |
| [../fixtures](../fixtures) | Three small trusted example problems, tests and authored solutions |

### Useful commands

```sh
python3 -B demo.py run
python3 -B demo.py export seek public-seek
python3 -B schedule.py --tasks 4 --seed 17 --seconds 300 > my-plan.json
python3 -B analyze.py my-plan.json --template my-scorecard.csv
```

The export command creates a fresh folder containing the public brief, buggy module and visible checks for one **calibration** case. The task name can be `seek`, `inventory` or `streak`. Never treat publicly bundled examples as an unseen benchmark.

The analysis command at the top checks pair integrity and prints a descriptive analysis. The blank template is intentionally rejected. The scheduler and scorecard do not launch providers. The original v0.1 demo stays separate from the later coordinator and macOS worker.

### Original one-task rehearsal

Use a fresh local folder name starting with `run-`. A second invocation with `--resume` checks the original inputs and reuses completed work.

```sh
python3 -B rehearse.py run-example
python3 -B rehearse.py run-example --resume
```

This earlier implementation runs one calibration task with 16 simulated sessions and one local scoring step. Both scripted writers use identical material, yielding 12 records for two distinct patches. Keep its SQLite runs separate from the v0.2 coordinator. See [the build plan](BUILD.md) for isolation limits.
