# Supervised development handoff

**15 December 2026 · Both directions completed · Four of four authorized sessions used**

Claude Code and Codex independently proposed the same edit to `sizes.json`. Both set the largest small group to 5. Groups of 1–5 were classified as small and 6–10 as large. Both drafts passed all ten checks. Each reviewer correctly returned `{"counterexample":null}`.

This exercise shows that a draft can pass from one tool to the other and the resulting review can be verified locally. Neither reviewer received a faulty draft, so this exercise cannot measure defect detection, repairs, regressions or the effect of filtering feedback. The four pilot tasks stayed separate. The pilot scorecard remains empty.

## Sessions in execution order

| Slot | Participant | Observed result | Elapsed |
| --- | --- | --- | ---: |
| 03 | Claude Code draft | Proposed `{"path":"sizes.json","small_through":5}` | 1.788 s |
| 04 | Codex review | Correctly found no counterexample to 03 | 4.015 s |
| 01 | Codex draft | Independently proposed the same edit | 4.958 s |
| 02 | Claude Code review | Correctly found no counterexample to 01 | 1.835 s |

The four one-turn sessions took 12.596 seconds of combined process time, excluding login, setup and checks. The last three took 10.808 seconds. Slot IDs describe the planned pairs. The Claude draft ran first because its subscription was verified first. The sessions ran sequentially with no retries. I/O was bounded and the operator applied an external 60-second timeout per process. The operator verified four distinct session identifiers in the private responses. No files were created in the task directories.

Each new session used an empty working directory outside the project. The task text was identical for both writers. The controller validated each actual draft and generated its paired review prompt. Both reviews received the same text because the drafts matched byte for byte. The only permitted output was a small JSON edit or a review object. No returned code was executed.

## Subscription checks

**No extra spending was observed.** Account controls and usage checks were read-only. No purchases, resets, API keys or paid fallback were used for these runs. The CLIs did not report invoice amounts. Their charge fields therefore remain null in the [session record](evidence/v04-supervised.json).

- Claude Code used a temporary signed Anthropic CLI 2.1.347 with the operator's existing subscription. The existing 2.1.6 installation was unchanged. Paid overage was off. The CLI reported Claude Sonnet 5.5 for both sessions. Its combined API-equivalent estimate was $0.006136. This is a list-price calculation, separate from subscription billing. See [Anthropic’s cost documentation](https://code.claude.com/docs/en/costs).
- Codex CLI 0.177.4 authenticated with ChatGPT. GPT-6.2 Sol was explicitly selected from the available models. The returned event stream did not independently identify the model snapshot. Paid overage was off. The account showed no recorded credit use after both Codex turns. See [OpenAI’s credit rules](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-plus-and-pro-plans).
- After the first Claude draft, the operator was authorized to proceed one session at a time under a 40% cutoff. The operator interpreted that as 40% used and set an earlier stop at 38% used. A fresh account check was required before each start, with further polling and a final check. All nine recorded checks for those three sessions passed the stop rule and showed an unchanged credit balance. A later check after the runs also passed, with the same credit balance. The meter is shared and rounded. These checks cannot measure the exact fraction consumed by an individual request or enforce a provider-side cap.

Both tools used low effort. The Claude sessions used safe and restricted modes, disabled tools and custom settings, no connectors, and no saved conversation. Codex ran in ephemeral read-only mode with separate temporary configuration, restricted file access and shell, browser, apps, plugins, hooks and memory disabled. Each Codex response contained a single assistant message with no tool events. The test covers this disposable JSON exercise only. Untrusted code execution and the proposed 64-session study remain outside this authorization.

## Recheck without a model call

```sh
python3 -B verify_handoff.py docs/evidence/v04-supervised.json
```

The [checker](../verify_handoff.py) reconstructs each prompt, checks answer hashes, matches reviews to actual drafts and scores every size. It also checks timestamps, the 60-second cap, non-overlap, and the recorded usage checks for the last three sessions. It cannot independently authenticate the billing statements or provider identity. Raw responses stay outside Git.

## Rehearsal

```sh
python3 -B handoff.py run-dev-a
python3 -B handoff.py run-dev-b
diff -r run-dev-a run-dev-b
```

The [rehearsal](../handoff.py) writes a prompt for each role and a [receipt](evidence/v04-rehearsal.json). The two executions matched byte for byte. The example classifies groups of 1–10 people. A group of 5 is small and 6 is large. The scripted writer proposes 6 as the inclusive cutoff. The scripted reviewer identifies the error at size 6. The [tests](../tests/test_handoff.py) check all 400 combinations of threshold, input size and reported classifications plus malformed replies, invalid paths, duplicates, size limits, elapsed time and missing budget information.

The offline rehearsal has no live dispatch function. Its deliberately wrong cutoff is excluded from the supervised record.
