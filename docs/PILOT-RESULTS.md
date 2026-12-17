# What changed when we checked reviewers’ claims?

**Second Pass Lab · Exploratory pilot · 15 December 2026 · Four synthetic tasks**

Checking the reviews changed **0 of 14 feedback lists**. Twelve reviews were empty. Both remaining reviews described the same real bug, and both examples reproduced. The writer therefore received identical instructions and feedback on each paired revision. This run cannot tell us whether withholding a claim helps or hurts.

**Decision** — Keep the tested runner, revise the next development sample and hold the larger comparison. The [next plan](../ROADMAP.md) separates those steps. A second human reader is still [pending](TASK-REVIEW.md).

## What ran

From 09:36:25 to 09:46:43 IST, the controller accounted for all 64 participant slots and four local scoring steps. It dispatched 57 distinct single-turn sessions, one at a time, with no retries. The [session ledger](evidence/v05-ledger.json) and [scorecard](evidence/v05-scorecard.csv) track different units.

| Stage | Scheduled | Accepted | Invalid | Blocked before dispatch |
| --- | ---: | ---: | ---: | ---: |
| Drafts | 8 | 7 | 1 | 0 |
| Reviews | 16 | 14 | 0 | 2 |
| Revisions | 40 | 35 | 0 | 5 |
| **All slots** | **64** | **56** | **1** | **7** |

Claude’s event-history draft began with an explanation before its JSON. The frozen parser rejected it. There was no valid draft for either reviewer or any of the five revision sessions. The operator preserved the response without manual extraction, substitution or reissue. These seven slots consumed no participant calls. The two review slots do not contribute candidate rows.

## Results by task, in execution order

| Task | Live sessions | Pass | Failed tests | Invalid | Blocked candidates | Distinct programs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Merge event histories | 9 | 6 | 0 | 1 | 5 | 1 |
| Allocate expiring credits | 16 | 12 | 0 | 0 | 0 | 2 |
| Schedule dependencies | 16 | 11 | 1 | 0 | 0 | 3 |
| Convert workout units | 16 | 12 | 0 | 0 | 0 | 6 |
| **Total** | **57** | **41** | **1** | **1** | **5** | **12** |

Of the 48 scheduled candidates, 42 produced runnable programs. Multiple sessions returned identical code. There were only four task blocks. Treating programs, revisions or individual test cases as independent experiments would exaggerate the evidence.

### The one failed draft

In Claude’s dependency scheduler, tasks a and b are ready first. Completing a releases z and completing b releases c. The draft returned z before c in the next wave. The contract requires the whole wave to be sorted, so the order is c, z. All visible tests passed. The draft missed one curated example in both orders and 192 of the 11,715 other private inputs.

Both reviewers proposed this example. It coincides with the first curated regression input. We verified that their saved prompts contained the public brief, base, visible tests and draft only. Neither included the example or the ID z as a job. The independently supplied example did reach the revisions through feedback. Count the two reports as one defect and do not treat that regression input as additional independent evidence of the repair.

All five revisions corrected the order, including the retry with no review. These results cannot identify which message caused a repair.

## The paired comparison

Values below count each of eight scheduled writer–task pairs. One invalid draft contributes a non-pass to D and a blocked non-pass to each revision arm under the [frozen protocol](STUDY.md). Repairs use the one draft that failed tests. Losses use the six drafts that passed. The elapsed column adds all participant stages a route would need, including the draft and any reviewer. It excludes local checking. These hypothetical routes share work, so their times cannot be summed.

| Route | Codex passes | Claude passes | Repairs | Losses | Participant seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| D · draft | 4/4 | 2/4 | — | — | 49.128 |
| R · retry without feedback | 4/4 | 3/4 | 1/1 | 0/6 | 87.751 |
| S · full same-tool review | 4/4 | 3/4 | 1/1 | 0/6 | 121.779 |
| SF · checked same-tool review | 4/4 | 3/4 | 1/1 | 0/6 | 119.789 |
| X · full cross-tool review | 4/4 | 3/4 | 1/1 | 0/6 | 121.896 |
| XF · checked cross-tool review | 4/4 | 3/4 | 1/1 | 0/6 | 121.790 |

The primary XF minus X difference was **0 percentage points**. Each route passed 7/8 scheduled pairs, or 7/7 executable pairs. Neither direction had an exclusive pass. All four task differences were zero. The 12.5-point improvement over D also occurred in the no-feedback arm. No significance test, interval, ranking or equivalence claim is warranted.

Each of seven actual cross-tool pairs and seven same-tool pairs had identical prompt hashes within the pair. In two of the 14 pairs, Codex returned different code on the workout task despite identical inputs. Both versions passed in each pair. This illustrates ordinary variation under repeated generation. The other 12 pairs returned identical programs. No claim was withheld, so a comparison of forwarded and withheld claims is unavailable.

### Which revisions actually changed code?

Each letter represents one exact three-module program within a task, identified by its SHA-256. Letters restart for each task. Cells with a letter passed unless marked as failed.

| Task | Writer | Draft D | Retry R | Same S | Checked SF | Cross X | Checked XF |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Events | Codex | A | A | A | A | A | A |
| Events | Claude | Invalid | Blocked | Blocked | Blocked | Blocked | Blocked |
| Credits | Codex | A | A | A | A | A | A |
| Credits | Claude | B | B | B | B | B | B |
| Dependencies | Codex | A | A | A | A | A | A |
| Dependencies | Claude | **B failed** | C | C | C | C | C |
| Workouts | Codex | A | B | C | D | E | F |
| Workouts | Claude | A | A | A | A | A | A |

All five dependency repairs produced the **same program**. Both workout drafts also matched exactly. Codex then produced five distinct passing alternatives to that workout draft.

### Did the filter run?

A [separate scripted control](evidence/v05-scripted-controls.json) after collection challenged the same filter with 13 deliberate faults. For each faulty program, a mixed list contained an incorrect expectation, a reproducible error and a passing example. The filter retained only the reproducible example in all 13 lists. On the corresponding correct programs it retained none. These authored checks show that the implementation can change a list. They are excluded from all pilot counts and provide no estimate of how often actual reviewers make weak claims.

## Review, isolation and replay

The owner authorized a [blind AI audit](review/independent.md) for exploration. The reviewer recorded ten predictions before opening solutions, had seen aggregate qualification results and belongs to the same model family as one participant. All predictions matched. No human review is claimed. The protocol, code and tests were committed at `293b764` before the first session. The original schedule used seed 17. This was an exploratory freeze, without external preregistration.

The CLI sessions used empty temporary working directories, restricted settings and text-only inputs. Submitted Python ran exclusively inside disposable WASI guests. Only the three source modules and interpreter library were mounted read-only. The trusted host passed inputs and compared results outside the guest. Expected answers and private test code never entered the guest. Each guest had 128 MiB of linear memory, a fuel budget and a 20-second wall limit. [Admission](evidence/v05-admission.json) passed 13 isolation and resource checks, 48,171 retained reference cases and all 13 deliberately faulty programs. These probes test specific controls. The in-guest mutation check shares an interpreter with submitted code and does not prove resistance to a deliberately deceptive implementation.

A second process rebuilt the case banks and rescored all 12 distinct programs in fresh guests. **All 143,486 output comparisons per pass produced matching score records** across the two runs. This count includes repeated calls in the visible and regression suites. The filter decisions also matched. The replay used the same platform and checker implementation. An independent audit script checked session uniqueness, order, caps, prompt reconstruction, raw receipts, pairing and blocked dependencies. Scoring waited for every slot in its task to close.

## Usage and cost

The operator's existing Claude and ChatGPT subscriptions were used. The operator confirmed that paid overage was disabled on both before collection and saw no credit usage afterwards. **No extra spending was observed.** No API key, paid fallback, purchase or reset was used. Provider invoices and underlying request counts are unavailable. Billed charges are recorded as unknown.

| Tool | Sessions | Combined CLI seconds | Input counter | Output counter |
| --- | ---: | ---: | ---: | ---: |
| Codex 0.177.4 · GPT-6.2 Sol selected | 31 | 189.026 | 208,892 | 3,067 |
| Claude Code 2.1.347 · Sonnet 5.5 reported | 26 | 115.864 | 52 | 9,604 |

Both were set to low effort. Codex did not independently report the served model snapshot. Counters follow each CLI’s own definitions. Claude separately reported 49,274 cache-creation and 33,482 cache-read input tokens. Codex reported 12,800 cached input tokens. Do not compare the input columns directly. Claude’s API-equivalent estimate was about $0.297, separate from any billing evidence. Actual combined participant time was 304.890 seconds. The longest session lasted 12.604 seconds against a 300-second cap. Local scoring took 85.118 seconds. The total elapsed window was 10 minutes 18 seconds including supervision and checks.

The shared Codex usage meter stayed above the stop setting throughout collection. The stop setting was 45% remaining, leaving a buffer above the requested 40%. All 220 recorded readings for dispatched sessions showed unchanged credits and an allowance above the stop setting. Every call had pre- and post-checks. In 34 calls the logs establish an intermediate reading entirely inside the command interval. In 19 short calls all intermediate timestamps fell after exit. Four are ambiguous at one-second resolution. The operator added an earlier poll from block three. The shared, rounded readings do not isolate pilot consumption or establish continuous enforcement inside every short call.

## Reproduce the evidence

Run the first command from the project root with standard Python. It recalculates the [paired analysis](evidence/v05-analysis.json) from the exported scorecard. The other commands use private captures or the pinned local guest. None calls a provider.

```sh
python3 -B analyze.py docs/pilot-plan.json --scores docs/evidence/v05-scorecard.csv
.venv/bin/python3 -B verify_pilot.py
.venv/bin/python3 -B replay_pilot.py
.venv/bin/python3 -B filter_controls.py | cmp - docs/evidence/v05-scripted-controls.json
```

The [build notes](BUILD.md) describe the runtime. The [ledger](evidence/v05-ledger.json) omits raw prompts, replies, account identifiers and session IDs. Only the operator with the sealed local capture can repeat the raw-file checks. The archived proposal, scripted demonstration and disposable four-session handoff remain separate.

Vansh set the study scope and limits and authorized the exploratory review exception. The project was developed collaboratively with AI assistance. Codex implemented and operated the runner, coordinated the separate AI audit, verified the results and drafted this report. Codex and Claude Code supplied participant outputs.
