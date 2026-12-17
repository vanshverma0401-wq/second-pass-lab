# Both reviewers caught all 16 seeded faults

**15 December 2026 · 64 sequential reviews · Closed at the first decision**

Claude and Codex each reviewed the same 32 synthetic programs. Each tool provided a working counterexample for every altered program and returned an empty list for every matched control. All 32 reported examples reproduced. Checking the claims would have left the feedback unchanged.

| Reviewer | Verified detections | Missed faults | False alarms | Invalid reviews |
| --- | ---: | ---: | ---: | ---: |
| Claude Code · Sonnet 5.5 | 16/16 | 0/16 | 0/16 | 0/32 |
| Codex · GPT-6.2 Sol | 16/16 | 0/16 | 0/16 | 0/32 |

The [protocol](protocol.md) fixed two possible reasons for extending to 128 sessions. Checking had to remove at least one claim, or the reviewers had to disagree on at least two matched pairs. The observed counts were **zero and zero**. The reserved 16 pairs received no live reviews. A fresh scoring process reproduced the complete [ledger](v07-wave1.json) byte for byte before the decision was recorded.

## How hard were the faults?

Every version passed all three visible examples. The 16 live controls also matched the reference on all 2,184 hidden inputs per task. Among altered programs, the number of inputs exposing the change varied substantially. Each reviewer caught all four faults in each family.

| Family | Hidden failures for each of the four altered programs, in pair order |
| --- | --- |
| Studio bookings | 258 · 683 · 286 · 405 |
| Depot dispatch | 9 · 189 · 420 · 1 |
| Parcel refunds | 117 · 1,885 · 101 · 1,311 |
| Transit fares | 81 · 318 · 17 · 105 |

A follow-up check compared the submitted input hashes with every qualification input in the same family. **All 32 examples were distinct, and none matched a bank input.** Both tools found different ways to exhibit each fault. Frequency in this finite bank does not measure how hard a fault is to spot by reading source.

### A dispatch bug that failed one hidden input

The dispatch contract prioritizes the number of higher-tier jobs before considering lower tiers or risk. The program represents those counts as digits of a single score. The faulty version sets the base using the number of distinct depots. With two slots at one depot, it uses base two. Two low-priority jobs can then tie one medium-priority job, letting the risk comparison overturn the required priority.

Here is a separate illustrative case constructed and checked after scoring. It is excluded from the reported counts.

```json
{
  "setup": [0],
  "slots": [0, 0],
  "jobs": [
    [1, 0, [[0, 2, 2]]],
    [0, 1, [[0, 0, 0]]],
    [0, 1, [[1, 0, 0]]]
  ],
  "exclude": [],
  "budget": 2
}
```

The reference and control chose the single medium-priority job with counts `[0, 1, 0]`. The altered program chose the lower-risk bundle with counts `[0, 0, 2]`. Both alternatives fit the budget. Using the number of slots plus one as the base preserves the intended ranking.

## Design and scope

The team developed this exploratory study with AI assistance. AI agents built the synthetic variants, checked their allocation, supervised collection and tested the evidence. A separate [AI reviewer](independent.md) inspected both versions of each pair. Human review remains pending. Only the live reviewers were blinded. They saw one three-file program at a time with the contract and examples. Each ran in a fresh text-only session at low effort. The operator held the labels.

The full bank comprises 32 pairs. Qualifying all 64 programs on 2,187 cases each yielded 139,968 comparisons, plus a separate stability check for each fault. A review counted as a detection only when its stated answer matched the contract, the target returned a different result twice in isolation, and the matched control agreed with the contract. The scorer checked executable evidence. It did not grade every word of each explanation.

The 64 sessions cover **16 matched pairs in four related task families**. These short programs and explicit contracts produced a ceiling effect. The study cannot rank the tools on general code review. It measured detection only, with no revision stage. Whether checking prevents harmful edits remains open. A useful next test would use natural mistakes in longer, unfamiliar changes with independently established expected behavior.

## Execution and limits

Collection ran from 13:13:14 to 13:28:17 IST, about 15 minutes. All 64 session identifiers were unique. No sessions overlapped, no prompt required a retry and all reviews parsed directly. Claude Code 2.1.347 used 380.24 seconds of provider time and Codex CLI 0.177.4 used 299.95 seconds. These descriptive times include different client overheads.

The operator checked the existing Claude and ChatGPT subscriptions. Paid overage was off on both before and after collection. The 332 Codex observations included readings before, during and after each turn. Every reading stayed above the 45% stop setting and the requested 40% floor. These shared meters may include other activity. There was no detected credit use or extra spending. The receipts do not verify final invoices.

## Reproduction

The [pair table](v07-pairs.csv), [redacted ledger](v07-wave1.json), [admission results](admission.json) and [schedule](schedule.json) can be checked offline. The design and scoring sources were frozen at local commit `82e05f6`. From the repository root, run the following in the project Python environment.

```sh
python3 -B analyze_blind.py
python3 -B -m unittest tests.test_blind tests.test_blind_evidence -v
```

The first command checks the published row assignments, prompt hashes, verdicts, example overlap, totals and CSV. Raw replies, usage logs and account data are excluded. On the original host only, the two commands below verify the private captures and repeat the isolated claim checks without contacting either provider.

```sh
python3 -B -m blind.verify
python3 -B -m blind.verify replay
```
