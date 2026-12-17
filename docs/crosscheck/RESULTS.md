# Does checking feedback change which patches we accept?

**16 December 2026 · Second Pass Lab v0.11 · Offline exploratory study**

**Checking changed none of 56 decisions based on saved reviews.** Every one of the 33 claims reproduced and matched the independently implemented task rules. The other 28 reviews were empty. Filtering had no incorrect claim to remove. A separate test with deliberately false advice showed that the checker could reject it in all 12 eligible cases. The benefit for live writers remains unknown.

## What happened to the code

The experiment covered all 14 non-parser pairs from the [previous review](../natural/RESULTS.md), spanning Boltons, more-itertools, humanize, packaging and python-semver. Each decision could keep the current version or switch to the other historical revision. No model wrote a new patch. The [parser trial](../repair/protocol.md) used a different search over hand-authored changes and remains separate.

| Rule | Accepted published fix, 28 reviews of earlier code | Accepted reversal, 28 reviews of corrected code | Accepted deliberately false reversal, 12 separate controls |
| --- | ---: | ---: | ---: |
| Keep current code | 0 | 0 | 0 |
| Use all claims | 28 | 0 | 12 |
| Use confirmed claims | 28 | 0 | 0 |
| Also screen for regressions | 28 | 0 | 0 |

The two reviewers saw the same 14 pairs. Both supplied useful examples on the earlier revisions. The screened route tested 64 separate probes per pair before deciding. It changed no verified decision. For the controls, we deliberately asked for the old wrong answer on the corrected version. Two pairs had only an exception available for this purpose and were excluded. These controls show how the rule behaves when fed an error by design. They cannot estimate how often actual reviews contain errors.

**Example.** For a patch release of version `0.0.0+ci`, the old implementation returned `0.0.0`. The task says to ignore build metadata, so the patch number should advance. The historical fix returned `0.0.1`. The same change corrected 8,319 generated input occurrences for this task. Both ways of forwarding actual feedback selected it.

## How much testing took place

Each of 1,041 blocks gave both revisions the same 192 inputs per task. The total was **5,596,416 program–input evaluations**, covering 2,798,208 matched input occurrences. Inputs were generated to stress boundary behavior. Measurements can repeat across blocks. The second column below counts each distinct task and encoded input once.

| Earlier → later | Distinct task inputs | All occurrences |
| --- | ---: | ---: |
| Failure corrected | 758,965 | 902,002 |
| Passed both versions | 1,520,325 | 1,896,206 |
| Newly failed | 0 | 0 |
| Failed both versions | 0 | 0 |
| Total | 2,279,290 | 2,798,208 |

The gains belong to the published fixes. These counts describe the scope of testing and do not increase the number of distinct fixes. They imply neither general correctness nor an improvement caused by filtering.

## Verification and limits

Evaluation ran from 12:05:34 to 14:05:41 IST on December 16. Measured sequential evaluation time was 7,204.219 seconds, excluding preparation, checkpoint overhead and audit. The study used local historical snapshots and archived responses with one isolated WASI execution at a time. Zero live participant sessions and zero additional provider spend. No credits or resets were requested.

A fresh process reproduced the decisions, checked the block chain and totals, and reran blocks 0, 520 and 1040 exactly. Alternate calculations agreed on all 2,798,208 expected outputs. The audit found no overlap with the screening, qualification or review inputs under canonical JSON equality. Both calculations came from the same AI-assisted development process. Independent human review is pending.

**Next question.** Can a writer preserve a correct change when a review contains both a genuine defect and a plausible incorrect suggestion? Compare the same starting draft with all, verified or no feedback. First separate natural disagreements from deliberately mixed controls and check expected behavior independently. Require different delivered advice before expanding the live comparison. No live run is queued.

[Protocol](protocol.md) · [Audited data](results.json) · [Decision logic](../../crosscheck/decisions.py) · [Audit code](../../crosscheck/audit.py)

Run `python3 -B -m unittest discover -s tests -p 'test_crosscheck.py' -v` for the portable checks. On the original host with the project environment and private receipts, `python3 -B -m crosscheck.audit` rechecks the completed run offline. It requires the original historical repositories, captures and block files.
