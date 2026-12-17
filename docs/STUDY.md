# Study protocol · exploratory 0.2 · 15 December 2026

This protocol freezes a four-task feasibility pilot before its first session. It is not preregistered. The three scripted examples and the [four-session development handoff](HANDOFF.md) are permanently excluded. All material is synthetic. These four tasks are reserved for exploration.

## Dated amendment for this pilot only

On 15 December 2026 the project owner authorized the [blind AI review](review/independent.md) in place of a second human reader for this pilot. The [human review](TASK-REVIEW.md) remains pending. The AI reader committed predictions before reading the answer keys, knew the aggregate qualification results and shares a model family with a participant. Recheck the task design with an independent human before confirmatory work.

The owner authorized up to 64 fresh, sequential sessions on the two existing subscriptions with $0 extra spending. Stop before Codex reaches 40% **remaining**. Require more than 45% remaining across reported windows, ordinary usage available and unchanged credits. Check before, during and after each session. Stop on missing telemetry or a billing or identity concern. No paid fallback or automatic retries. A shared meter may lag. The 300-second limit applies to each participant command. The budget covers one text turn per slot with tools disabled. Underlying request counts and billed amounts may be unknown. CLI price estimates are recorded separately.

Use Codex CLI 0.177.4 with GPT-6.2 Sol selected and Claude Code 2.1.347 with Sonnet 5.5 checked on return, both at low effort. The Codex event stream may omit the served snapshot. Freeze [instructions and decoder](../pilot_io.py), [adapter](../pilot_provider.py), [schedule](pilot-plan.json), checks and environment before dispatch. Each writer supplies complete replacements for any subset of the three modules. Omitted files inherit the base on draft and the frozen draft on revision. A malformed answer is terminal. Pause on provider or infrastructure failures. Never reissue an ambiguous call.

Use [bounded WASI execution](../pilot_wasi.py) for every submitted program. Apply exact typed JSON comparisons outside the guest to all suites. Check the three visible and eight regression inputs in both orders with repeated calls per suite. Run the remaining private inputs in frozen order in batches of at most 512. Compare final inputs to their original serialization inside the guest. Candidate exceptions fail a suite, and timeouts are distinct. Withhold claims on candidate errors. Reuse identical module sets within a task by digest, then repeat scoring in a separate process. Preserve separate arm records even with identical prompts or patches.

## Main question and mechanism

For a given writer, frozen draft and independent review by the other tool, how does passing on only reproduced findings change the probability that the revision passes the entire test suite within budget?

The filter could save working code from an incorrect complaint. It could also reject an important warning because the reviewer’s example is weak. Rejecting more comments alone does not establish better review quality. A reduction in both regressions and repairs is possible. The target of study is the whole coding tool and its configuration. Results do not isolate model weights.

## Before collecting data

1. Freeze the allowed behavior, input bounds, complete observable output, independent checking rule, public tests, private tests, base tree and environment. Use a trusted oracle for the examples. Where a function mutates state, include the final state in the live task's output. The demonstration checks only the return value for its inventory comment.
2. Have a second reader audit the task and the private checks against the public contract. Confirm the reference passes, the base fails at least one private test and intentional non-equivalent mutants are distinguished. Keep equivalent solutions valid. Flag tasks whose requirements cannot be independently checked.
3. Use a placeholder label until the real model snapshot, tool build, effort setting, tool permissions and limits have been measured and recorded. Pin versions where possible. Record execution date and configuration changes. Freeze both the template prompts and the postprocessor. Do not pool different versions silently.
4. Record the planned task IDs, seed, maximum time, tool allowance, model usage ceiling and spending limit. The example schedule uses seed 17 and 300 seconds per session. The dated amendment fixes these settings for the live pilot.
5. Use a disposable non-study example to calibrate time, billing and limits before the pilot. Stop if usage or identity cannot be bounded. Keep independent copies of public tasks free from histories, custom agent hooks and parent instructions. Test for leakage with unique canary text excluded from all participant inputs.

## Allocation

One independent task is a block. The two configured writers each create one draft, then fresh reviewer sessions from both tools inspect each draft. The writer never receives a reviewer name. Use the same visible tests, permitted actions, external timer and revision prompt. Randomize task order and the order of jobs within the draft, review and revision stages. Keep scoring outcomes hidden from the agents.

| Arm | Source of feedback | Candidate |
| --- | --- | --- |
| D | None | Initial draft, scored unchanged |
| R | Empty list | Independent second attempt on that draft |
| S | Same tool in a fresh session | One revision with the full parsed review |
| SF | Same review as S | One revision with the verified subset |
| X | Other tool in a fresh session | One revision with the full parsed review |
| XF | Same review as X | One revision with the verified subset |

S and SF share the same frozen raw review hash. X and XF share another. Keep the original reviewer text and order unchanged within a subset. Supply no verdict badges or filter metadata. If the subset is empty, still allow a new revision with the same empty list as R. Keep equivalent outputs in the data, including no-change patches. Even when routes receive identical inputs, the two revisions may diverge because generation is stochastic. Report that subgroup to reveal noise.

Each task has two drafting sessions, four review sessions and ten revision sessions. That gives 16 sessions and 12 candidates. Four fresh tasks give 64 planned sessions, 48 candidate records and four independent task blocks. The JSON contains one additional local scoring marker per block. A five-minute per-session limit allows at most 320 scheduled session minutes, excluding setup, verification, queueing and scoring. Actual requests, tokens and prices require measurement. These are equal session ceilings for paired routes. Compute and dollar cost may still differ.

## Feedback selection

- Require a JSON array of zero to three distinct claims. Validate required fields, input domain and size before either branch. Limit the array to 16 KiB and each sentence to 500 characters. Reject extra keys and non-finite numbers. Never execute reviewer text. Record a malformed review as invalid and block both dependent arms. A valid empty review continues.
- Compare the proposed result with an independently implemented task oracle. Run only typed input data against two fresh copies of the frozen draft. Forward the original claim only if the reference agrees with the expected value and the draft gives the same incorrect observable result twice. Log unsupported, unstable, timed-out and passing examples separately. Unexpected infrastructure failure pauses the block.
- Never include a hidden test, secret answer, checker diagnostic or extra model opinion in the forwarded list. Each route changes only the delivered list. Isolate the reference checker from the held-out evaluation suite. Oracle matching is a strong assumption. Ordinary repository reviews may lack such a checker.
- Production extension for later study: use a public invariant or a contract check where a full reference solution is unavailable. Record its scope. Evaluate this separately from the reference-assisted pilot.

## Outcome and analysis

Lock all 12 candidate records before scoring any branch for that task. A pass requires a valid, in-scope patch within limits that passes public, private and regression suites. Predeclare equality rules for full state and any tolerances. Record test failure, timeout, malformed output and upstream block separately. Use no hidden-feedback retries.

For task t and writer w, let Y(t,w,a) equal 1 on pass and 0 on any other terminal outcome. Calculate

    d(t) = [(Y(t,codex,XF) - Y(t,codex,X))
          + (Y(t,claude,XF) - Y(t,claude,X))] / 2
    Primary effect in percentage points = 100 × mean over tasks of d(t)

Report the two writer directions separately. The primary contrast is XF minus X. Secondary descriptive contrasts include SF minus S, X minus S, X minus R and XF minus D. The no-feedback retry has no reviewer cost. It controls for another writer turn. D is a cheaper baseline. Do not describe these as equal-total-compute comparisons.

For each arm report the number of final passes, non-pass to pass transitions, pass to non-pass transitions, and discordant X versus XF pairs. Distinguish a newly broken test from an operational failure. Estimate repair rate only among drafts that failed tests and regression rate only among passing drafts. State the denominators and flag undefined rates. Separately audit true and false claims in a blinded sample from both forwarded and withheld sets. A raw-only pass does not establish that a particular comment caused it.

Keep a session ledger with run and job identifiers, timestamps, tool and model versions, prompt digest, base digest, exact draft and raw-review digests, filtered list digest, final candidate digest, test bundle digest, per-suite status, limit reasons, elapsed time, model requests, input/output tokens, billed charges, checker CPU time and human interventions. Mark unknown costs as unknown. Charge shared draft and review once in actual pilot spending. For hypothetical deployment per route, include all stages that route requires. Avoid adding shared experimental costs twice.

### Scorecard contract

The included analysis script consumes a compact export of the ledger. Its four-task blank template is docs/scorecard.csv. No outcomes are imputed for unrun jobs. The script checks data completeness and matching digests, not the authenticity of the underlying artifacts.

| Column | Accepted value |
| --- | --- |
| task_id | Exact ID in the saved plan |
| writer | codex or claude |
| arm | D, R, S, SF, X or XF |
| draft_sha256 | Lowercase SHA-256 of one frozen draft per task and writer |
| review_sha256 | Empty for D and R. Hash the original raw review, before filtering, for the other arms |
| outcome | pass, fail, timeout, invalid or blocked |

If no artifact was produced, hash the immutable terminal failure receipt for the missing draft or review. Use that same hash for dependent blocked rows and mark the source status in the full ledger. Never hash a substitute patch. Record a provider outage separately, pause new dispatches, preserve attempted calls and classify the block as incomplete until all jobs are accounted for. Never silently drop a hard task.

### Scaling rule

This pilot tests feasibility, with no significance claim. Require complete paired records, a clean isolation audit, stable rescoring, bounded spend and at least one observed difference between delivered feedback lists before attempting a larger study. If filtering never changes what arrives, revise the task design on development cases and document the change first.

Use a separate development sample to estimate paired variance across tasks. Define a smallest useful gain and the desired interval width before collecting confirmatory data. For an initial precision calculation under independent tasks, n ≈ (1.96 × SD of d / desired half-width in proportions)². Simulate or account for clustering, expected failures and limited budgets. Do not size a definitive study using four tasks alone. Freeze the hypotheses, exclusions and sample size in a dated protocol before evaluating fresh tasks.

For independent tasks, resample whole tasks while keeping both writers and every route together. The helper suppresses the exploratory interval below 20 tasks or with no observed variation. This threshold is only a display convention. It is not a power calculation. For related problems resample independent repository or task-family clusters and report cluster counts. Repeated seeds are nested observations. If there are too few independent units, report descriptive counts and uncertainty limits.

## Risks and extensions

- A reference function gives a strong advantage. The primary result applies to testable contracts. Replicate separately using invariants without a complete solution.
- Shorter feedback could change focus independently of the evidence. Compare a random subset matched on count or token length in a later trial.
- Easy tasks can produce almost no disagreements. Use pilot diagnostics to identify ceiling effects without selecting the held-out tasks based on agent results.
- A single pair of tools confounds workflow and model capability. Treat model-only replication with a shared adapter and equal tool access as a separate research question.
- A useful null or negative result identifies when a stricter rule misses legitimate defects or when costs exceed the measured benefit. Preserve those cases in the report.
