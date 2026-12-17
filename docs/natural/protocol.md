# Historical Python reviews · v0.8 collection and v0.9 evaluation

Protocol 0.5, 15 December 2026. Exploratory, AI-assisted and participant-blinded. Human review pending. The question is whether fresh reviewers can supply counterexamples that separate a historical behavior from the published fix. No revisions, rankings or causal claims about repair.

## Selection

We sampled 32 distinct non-security correctness fixes from six public Python projects by availability of regression evidence, portability to an isolated Python interpreter and a bounded input contract. Each pair uses the fix and its first parent. See the [manifest with upstream links](admission.json) and [allocation](schedule.json). The fixed revision must pass every manually specified example. Both revisions must pass visible examples and the parent must fail a hidden check. These cases adapt the documented intent and tests. They do not prove general correctness. The full modules run in WASI. For unrelated utility initialization only, two tasks get a constant guest host name and one gets inert compression imports.

Only one normalized excerpt, the same adapter and contract, and shared examples reach the participant. We remove comments, documentation, history, project identifiers and unrelated definitions where feasible. Reviewers may recognize APIs. Public history may have been in training data. No claim of absence of contamination. No private projects, upstream test files, changed-line markers or other revision accompany a review.

## Allocation and outcomes

Seed 15122026 assigns half of each project's fixes to each wave. Each four-pair block shuffles both revisions and both reviewers. Plan 64 fresh turns first and up to 64 more on new fixes. No scoring before the wave closes or a safety halt. No retries or imputation. The reviewer returns zero to two claims with JSON inputs and expected results. An invalid response remains separate.

Run every proposed input twice on each full revision in fresh guests. A historical witness requires different stable outputs with the expected value matching the fix when reviewing the parent. Count at most one detection per review. A passing example already returns its proposed value on the reviewed revision, so checking would remove it. Other discrepancies are outside the demonstrated fix and need adjudication. In particular a flag on a fixed revision is not automatically a false positive. Unstable or failed executions are unresolved. Compare typed JSON, including number representation. The automatic metric is differential execution. Check domain and interpretation separately, recording any caveats without altering the decision rule.

Continue after 64 only if a fresh offline replay agrees and at least one passing claim would be removed or at least two distinct pairs disagree in parent detection or fixed-revision flagging. Invalid and unresolved comparisons cannot create a disagreement. Report partial results separately if quota stops the run. Only complete pairs support paired comparisons. The maximum is 128. No repeated testing for significance.

## Controls

Use the operator's existing Claude and ChatGPT subscriptions only, zero extra USD, with paid overage off. No API keys, purchases, resets or fallback. Use one supervised text session at a time, no tools, low effort and a 300 second inference cap. Check CLI authentication each time. Codex CLI changed to 0.178.0-alpha.5 since the synthetic cohort. Keep that cohort separate. Check Codex before, during and after both tools, and stop on any reading at or below 45% remaining, loss of monitoring, changed balance, provider failure or unknown account. The five-point buffer protects the 40% user floor. Usage can lag. Provider receipts do not verify the final invoice.
