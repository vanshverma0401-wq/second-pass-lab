---
title: "Second Pass Lab: does checking a code review change what a coding agent should act on?"
subtitle: "Technical report · version 1.0.0 · 16 December 2026"
author: "Vansh Verma. Developed collaboratively with AI assistance (see Contributions)."
---

## Summary

When one coding agent reviews another agent's program, the writer can act on every claim in the review or only on the claims that an independent check can reproduce. Second Pass Lab is a harness for comparing those two policies, and a retry with no feedback, on the same frozen draft.

Seven exploratory stages ran on 15 and 16 December 2026: 253 live sessions with Claude Code and Codex, and two offline trials of two hours each. **Checking the feedback almost never changed it.** Every reviewer claim that could be executed was confirmed, except one claim on an ambiguous parser requirement that a later independent check did not confirm. The two policies therefore delivered almost the same feedback, and the delivered feedback varied too little to estimate what filtering does. When the check was given deliberately false advice it rejected all of it.

The contribution of version 1.0 is therefore a working, replayable harness and a clearly bounded non-result. The study does not show that filtering has no effect. It shows that these short, well-specified tasks did not produce the wrong advice the filter exists to catch, so the effect could not be measured. Whether filtering helps a live writer is still an open question.

## 1. Question

A review can help a writer repair a defect. It can also talk a writer out of correct code. A filter that forwards only reproduced claims might prevent the second outcome, and it might also discard a useful warning whose example happens to be weak. The study asks:

> For a given writer, frozen draft and independent review, how does forwarding only the reproduced claims change the chance that the revision passes the full test suite?

The object of study is each tool as configured (command-line client, model selection, effort setting), not the model weights behind it.

## 2. Design

**Routes.** For each task and each writer, one draft is frozen. Fresh sessions of both tools review it. Six candidates are then scored.

| Route | Feedback delivered | Purpose |
| --- | --- | --- |
| D | None | The draft itself |
| R | Empty list | A second attempt with no review, which controls for simply having another turn |
| S / SF | Review by the same tool: all claims / reproduced claims | Same-tool comparison |
| X / XF | Review by the other tool: all claims / reproduced claims | **The primary comparison is XF minus X** |

Paired routes share the same raw review, the same revision prompt and the same limits. Only the delivered list differs.

**Claims.** A review is a JSON list of at most three claims. Each claim is a concrete input, an expected output and one sentence. Reviewer text is never executed.

**The check.** A claim is forwarded only if a trusted reference agrees with the expected output and the draft returns the same different result twice in fresh, isolated runs. Unsupported, passing, unstable and timed-out examples are logged separately and withheld.

**Isolation.** Submitted programs run only inside a WebAssembly (WASI) guest with read-only modules, no network, a 128 MiB memory limit, a fuel budget and a 20-second limit per batch. Expected answers and comparisons stay on the host. Thirteen isolation and resource probes passed before each development round.

**Freezing and stopping.** For the four live stages, the protocol, schedule and stop rule were committed to the development repository before the run they govern. The two offline analyses (the parser repair trial and the cross-project decisions) were handled differently: each protocol was written before its run and each run locked its plan and source hashes when it started, but neither protocol was committed, so file times and those locked hashes are the only record of the order. Extensions from 64 to 128 sessions were allowed only if a rule written in advance was met. None was. Malformed replies are terminal and are never reissued.

**Operating limits.** Sessions ran one at a time, one text-only turn each, with tools disabled and low effort, on existing subscriptions with no additional spending. A usage floor stopped collection if reached.

## 3. Stages and results

### 3.1 Supervised handoff (4 sessions)

A disposable exercise to prove that a draft can pass from one tool to the other and the review can be verified locally. Both drafts passed 10 of 10 checks and both reviews were correctly empty. It measures nothing about detection.

### 3.2 First pilot (57 sessions, four synthetic tasks)

Of 64 planned slots, 57 reached a provider. One draft broke the output format, which blocked seven dependent sessions. Checking changed **0 of 14** reviews: twelve were empty, and the two claims described the same real ordering bug in one draft. All five revisions of that draft repaired it, including the retry with no review. The primary XF minus X difference was 0 percentage points. A second process rescored all 12 distinct programs and matched on 143,486 output comparisons per pass.

### 3.3 Harder round (64 sessions, four harder tasks)

The tasks were made harder to provoke failures and review claims. Instead, all eight drafts passed, all 16 reviews were empty and all 40 revisions returned the draft unchanged. Reviews and revisions took about 71 percent of participant time and changed no code. No pair met the extension rule.

### 3.4 Blinded review (64 sessions, 16 matched pairs)

To test detection directly, each reviewer saw 16 programs with one seeded fault and 16 matched controls, without labels.

| Reviewer | Faults demonstrated | False alarms on controls | Invalid reviews |
| --- | ---: | ---: | ---: |
| Claude Code | 16/16 | 0/16 | 0/32 |
| Codex | 16/16 | 0/16 | 0/32 |

All 32 submitted examples reproduced, and none matched an input from the qualification bank. One fault failed only a single hidden input out of 2,184, and both reviewers still produced a working counterexample. This is a ceiling effect on short programs with explicit contracts, not a ranking.

### 3.5 Historical fixes (64 sessions, 16 pairs from six projects)

Each pair is a published correctness fix and its parent revision from Boltons, more-itertools, humanize, python-semver, packaging or python-dotenv. Both reviewers demonstrated all 16 fixes. Both also flagged the same two corrected revisions. Inspection showed that three of those four flags were reproducible discrepancies between this study's own task brief and behaviour shared by both revisions, which a follow-up of 16,384 evaluations supported independently. The fourth rested on an expectation that the brief left ambiguous. The lesson is methodological: a published fix is not a complete reference answer, and a flag on a fixed version is not automatically a false alarm.

### 3.6 Parser repair trial (offline, 3,981,312 evaluations)

An independently written interpreter checked the nine claims in the eight saved reviews of the two parser tasks. It confirmed eight and abstained on one, where the brief was ambiguous. A deterministic search then chose among the same hand-written patches given all claims, confirmed claims or none.

Filtering changed **one of eight** choices. On the primary inputs the failure counts were identical. On a secondary compatibility check outside the primary scope, the choice made with all claims failed 248,832 inputs and the choice made with confirmed claims failed 56,808. In that one case, forwarding an unconfirmed claim led the search to an overcorrection. No model wrote these patches, and the evaluations repeat a small set of choices. The evaluation is deterministic, and a replay outside the original sandbox reproduces every recorded count (Section 6).

### 3.7 Cross-project patch decisions (offline, 5,596,416 evaluations)

For the 14 non-parser pairs, each of 56 saved reviews could keep the current version or switch to the other historical version.

| Rule | Accepted the published fix (28 reviews of earlier code) | Accepted a reversal (28 reviews of corrected code) | Accepted a deliberately false reversal (12 controls) |
| --- | ---: | ---: | ---: |
| Keep current code | 0 | 0 | 0 |
| Use all claims | 28 | 0 | 12 |
| Use confirmed claims | 28 | 0 | 0 |
| Also screen for regressions | 28 | 0 | 0 |

All 33 claims were confirmed, so checking changed **0 of 56** real decisions. The controls show that the gate works when the advice is wrong by construction. They say nothing about how often real reviews are wrong. Across 1,041 blocks, 2,798,208 matched input occurrences were scored on both revisions: 902,002 were failures corrected by the published fixes and none was a new failure.

## 4. What the stages show together

1. **The harness does what it claims.** Sessions are sequential, replayable and accounted for, including failures. The scored results of each stage were reproduced by a separate process on the same machine.
2. **The check rejected the constructed errors.** It withheld the wrong examples in 13 of 13 scripted lists and blocked 12 of 12 false reversals.
3. **Natural reviews on these tasks were confirmed, with one ambiguous exception.** Under each stage's own rule, checking removed no claim from 14 pilot reviews, 16 harder-round reviews, 64 blinded reviews or 64 historical reviews. The later independent parser check withheld one claim, on an ambiguous requirement.
4. **Review and revision were often wasted effort.** When drafts already passed, the extra stages cost time and changed nothing.
5. **The one divergence was on an ambiguous requirement.** That is where the next experiment should look: reviews that mix a real defect with a plausible wrong suggestion.

## 5. Limits

- **Exploratory.** Nothing was preregistered. The live-stage protocols were frozen in local commits that are not part of this public repository, and the two offline protocols were never committed, so the order of freezing and running cannot be verified from outside.
- **Few independent units.** Four tasks per development round, sixteen pairs in four related families, sixteen fixes from six projects. Sessions, candidates and evaluations are repeated measures and are not independent trials.
- **Ceiling effects.** The tasks were too easy or too well specified to produce wrong review claims, which is the condition the filter is meant for.
- **A reference solution is assumed.** The check needs a trusted oracle. Ordinary code review does not have one.
- **AI-assisted throughout.** AI assistants designed the tasks and checks and wrote the reports, and the task audits were done by an AI reader from the same model family as one participant. No independent human has reviewed the materials.
- **Tools, not models.** Results describe two tool configurations on 15 December 2026. The Codex event stream did not identify the served model snapshot.
- **Possible familiarity.** The historical code is public and may have been seen in training.
- **Costs are partly unknown.** Subscription billing was not itemised. Usage checks observed no extra spending but cannot verify invoices.

## 6. Reproducibility

With Python 3.12 and no other dependency, a reader can run the 180 unit tests (16 of them skip where they need macOS isolation, the locally built WebAssembly guest or the private list of withheld task names, and a 17th skips outside a Git checkout), rebuild the offline demo byte for byte, and recompute the pilot, harder-round and blinded analyses from the redacted evidence. A reader can also replay the whole parser repair trial in an ordinary Python process: the ten parser programs are rebuilt from bundled python-dotenv snapshots, checked against the fingerprints frozen before the trial, and run on the trial's own generated inputs. All 3,981,312 evaluations match the recorded totals, and the first 16 blocks match the frozen record output for output. The replay reproduces how each candidate patch scored. Which patch each feedback route selected is taken from the recorded decisions in `docs/repair/quick-check.json`, because that selection used the saved reviews, which stay private. The exact commands are in the README.

A reader cannot rerun the live sessions or the cross-project trial from this repository. Those need the readers' own tool access, pinned client versions, macOS and a locally built WebAssembly guest, and a rerun of the live sessions would be a new measurement. Raw model replies, prompts, usage logs and account data are not published. The ledgers carry hashes of them. The one exception is the supervised handoff, whose four one-line replies are its result.

**Public edition.** This repository withholds two things that the frozen study copy contains: the 32 qualified task pairs that no reviewer saw, together with the records that would let them be rebuilt, which are kept as unseen test material; and subscription plan names, sign-in details and usage-meter readings. Fingerprints, the stop rule and pass or fail values are published in their place. The withheld pairs come from the same task families as the published ones, so they are unseen but not independent material. `docs/PUBLIC-EDITION.md` lists every changed file and every stage configuration with the SHA-256 of the frozen and the public version, and `python3 -B -m public_edition` checks them. No result, score, count or timing was changed.

## 7. Related work

Xiang et al. (2026) compare same-model and cross-model review between Claude and Codex on programming tasks and find that the effect depends on direction; their reviewers could not execute tests. Song et al. (2026) propose a verifier that separates real defects from false alarms in LLM code review. Wang et al. (2026) close the loop between a reviewer agent and a revising agent on repository changes. Qiu and Gill (2026) add a critic that challenges a review before the author edits. Olausson et al. (2024) give a cost-aware baseline for self-repair, and Chen et al. (2026) show that more agent-written tests do not necessarily resolve more issues.

This study's comparison is narrower: it holds the draft and the review fixed, changes only which claims are delivered, and measures both repairs gained and working solutions lost. These sources motivate the design. A wider literature search is needed before any claim of novelty.

- Xiang, Zhang, Zhang and Xu (2026). [Cross-Model LLM Code Review: Should you use Claude to review Codex or vice versa?](https://arxiv.org/abs/2607.21656)
- Song, Haque, Somasundaram, Turner, Zhu and Zhao (2026). [CIVER: Causal Intervention Verification for Reliable Code Review](https://arxiv.org/abs/2610.36010)
- Wang et al. (2026). [SWE-Review: Closing the Loop on Issue Resolution with Agentic Code Review](https://arxiv.org/abs/2607.06065)
- Qiu and Gill (2026). [Adversarial Review: Structured Disagreement for Grounded Agentic Code Review](https://arxiv.org/abs/2608.18167)
- Olausson, Inala, Wang, Gao and Solar-Lezama (2024). Is Self-Repair a Silver Bullet for Code Generation? ICLR 2024.
- Chen et al. (2026). [Rethinking the Value of Agent-Generated Tests for LLM-Based Software Engineering Agents](https://arxiv.org/abs/2602.07900)

## Contributions

Vansh Verma set the research question and product goal, fixed the spending and privacy limits, authorized each run, asked for the harder experiments and decided each next step. AI assistants (ChatGPT and Codex) designed and implemented the harness, operated the runs, analysed the results and drafted the stage reports. Claude Code and Codex were the participants. Claude prepared this report and the version 1.0 packaging from the stage records and independently reran the tests and published analyses on Linux. Details are in `CONTRIBUTIONS.md`.
