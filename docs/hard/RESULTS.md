# A harder task set still left nothing to filter

**Second Pass Lab · 15 December 2026 · Exploratory development round**

**The run stopped at 64 of a possible 128 sessions.** Both tools solved all four tasks on their first drafts. All 16 reviews returned an empty list. All 40 revisions left their draft untouched, including the retries without feedback. The filter never had a claim to remove. These data cannot establish whether filtering helps, hurts or makes no difference when a reviewer supplies advice.

[Scorecard](v06-scorecard.csv) · [Session ledger](v06-ledger.json) · [Analysis](v06-analysis.json) · [Protocol](protocol.md) · [Independent AI review](independent.md)

## Why the extension did not run

The [decision rule](protocol.md) was frozen with the task set and [allocation](plan.json) in commit `5b9c60f` before collection. One paired comparison could qualify if a demonstrably unsupported or passing example was actually removed, the writer received different feedback, and both resulting revisions could be scored. All pairings and replay checks passed. **Zero of eight cross-tool pairs and zero of eight same-tool pairs received different feedback.** Longer runtime alone did not qualify.

| Task, in execution order | Interaction under test | Codex draft | Claude draft | Nonempty reviews | Changed revisions |
| --- | --- | ---: | ---: | ---: | ---: |
| Timed transit | Transfer delays, line-specific passes, fare caps and tied journeys | Pass · 13.54 s | Pass · 11.71 s | 0/4 | 0/10 |
| Bundled assignments | Depot fees, exclusions, tier priority and risk across tied solutions | Pass · 18.82 s | Pass · 10.73 s | 0/4 | 0/10 |
| Booking queue | Aging, expiry, cancellations, fallback bundles and partial holds | Pass · 20.23 s | Pass · 15.80 s | 0/4 | 0/10 |
| Parcel ledger | Revisions, exact rounding, proportional allocation and partial refunds | Pass · 18.54 s | Pass · 14.89 s | 0/4 | 0/10 |

The [48 passing candidate rows](v06-scorecard.csv) correspond to **eight distinct programs on four tasks**. Counting them as 48 independent successes would overstate the evidence. There were no invalid replies, blocked calls, retries, timeouts or manual edits. All 64 responses parsed without using the optional preface or code-fence handling.

## Outcomes and effort

The same eight writer–task combinations passed under every route. No initial draft failed tests, so the repair rate is undefined. Each revision route lost zero of eight passing drafts. The predeclared difference in test success between filtered and full cross-tool feedback was 0 percentage points. With identical paired prompts and no differing outcomes, no interval, significance test or ranking is useful.

| Route | Passes | Participant calls if used alone | Combined CLI seconds if used alone |
| --- | ---: | ---: | ---: |
| Original draft | 8/8 | 8 | 124.253 |
| Retry without feedback | 8/8 | 16 | 164.241 |
| Full same-tool review | 8/8 | 24 | 216.854 |
| Filtered same-tool review | 8/8 | 24 | 216.768 |
| Full cross-tool review | 8/8 | 24 | 220.295 |
| Filtered cross-tool review | 8/8 | 24 | 221.637 |

Each row includes the shared stages that route requires. The rows overlap. Counting each command once gives **434.284 seconds** of participant time, including 108.499 seconds for reviews and 201.532 for revisions. The latter two stages took about 71% of participant time and produced no change to code. Scoring took 39.811 seconds. Collection ran from 10:03:30 to 10:15:52 IST, an elapsed 12 minutes 22 seconds including checks and transitions.

The [previous pilot](../PILOT-RESULTS.md) had one failing draft and one malformed reply. Median draft command time across all eight attempts rose from 5.38 to 15.34 seconds here. This comparison is descriptive. The tasks, instructions, response handling and case banks changed. Longer drafting time does not establish greater difficulty for the models.

## How the results were checked

- An independent AI reader recorded [eight blind predictions](predictions.json) before seeing the solutions. These agreed with the trusted oracles and isolated references. The reader also found a transit generator edge case outside the time bound. We corrected the generator, added a test using seed 43496 and reran admission before freezing. **Independent human review is pending.**
- All [13 isolation probes](admission.json) passed. The four reference programs matched their independent checkers on 8,224 hidden inputs. The tests distinguished all four starting programs and all 25 deliberately faulty variants. Those controls were never substituted into live sessions.
- Participants had fresh text-only sessions with public material. Only the controller executed candidate programs inside bounded WASI guests with read-only modules and runtime, no network, a 128 MiB linear memory limit, a fuel budget and a 20-second limit per batch. Expected answers stayed outside. The mutation check shares the candidate interpreter and is diagnostic. Passing finite tests does not prove correctness on every legal input.
- A separate process rebuilt the frozen inputs and rescored every distinct program. Both runs agreed across **16,560 comparisons per pass**. Each program faced three visible and eight regression examples in both orders plus 2,048 other private inputs. The replay used the same checker and platform.
- After the design freeze a separate AI reader prepared [512 additional boundary cases](../../hard/stress.py) without reading the submissions. They have zero input overlap with the scored cases. Each task’s two submitted programs passed all 128 additional cases for that task, giving **1,024 of 1,024** matches. These [post hoc checks](v06-extra-checks.json) did not affect primary outcomes or the extension decision.

## Subscription and usage checks

Only the operator's existing ChatGPT and Claude subscriptions were used. No API keys, new purchases, resets or paid fallback were used. Paid overage was off on both before and after collection. No credit usage was recorded. **No extra spending was observed.** Invoices and underlying request counts were unavailable. The ledger leaves billed amounts unknown.

| Tool | Sessions | CLI seconds | Input counter | Output counter |
| --- | ---: | ---: | ---: | ---: |
| Codex CLI 0.177.4 · GPT-6.2 Sol selected | 32 | 189.161 | 239,750 | 2,960 |
| Claude Code 2.1.347 · Sonnet 5.5 reported | 32 | 245.123 | 64 | 24,706 |

Both tools used low effort. The Codex stream did not independently identify the served snapshot. Codex reported 19,200 cached input tokens. Claude separately recorded 68,153 cache-creation and 61,464 cache-read tokens. Input counters use different definitions. Claude’s API-equivalent estimate was about $0.526, a separate measure from billed spending.

The shared Codex meter stayed above the stop setting during collection. Each call had a pre-check and a post-check, with 293 total readings and no credit balance change. A full intermediate poll fit inside 61 of the 64 command intervals. For the other three the logs cannot establish a full internal poll. Usage is shared and rounded, so the meter change cannot be attributed solely to this work. The 45% stop setting preserved a margin above the requested 40% floor.

## What to try next

For a separate development experiment, give reviewers a blinded mix of correct programs and programs with one verified subtle defect. Measure which errors they detect and how often they flag correct code. Then study revision behavior with paired feedback when a genuine disagreement occurs. Keep such deliberately introduced faults separate from naturally generated drafts. No additional sessions were scheduled.

## Reproduction

The first command recalculates the paired analysis from the exported scorecard. The other three require the original private capture on the study host. All are offline. The [build notes](../BUILD.md) describe the guest runtime. The redacted exports omit raw replies, prompts, identities and authentication material.

```sh
python3 -B analyze.py docs/hard/plan.json --scores docs/hard/v06-scorecard.csv
.venv/bin/python3 -B -m hard.verify
.venv/bin/python3 -B -m hard.replay
.venv/bin/python3 -B -m hard.check_stress
```

Vansh defined the scope and spending limits and authorized the conditional extension. Second Pass Lab was developed collaboratively with AI assistance. Codex implemented and operated the study, coordinated a separate AI audit, verified the evidence and drafted this report. Codex and Claude Code provided the participant responses.
