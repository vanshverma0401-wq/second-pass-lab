# What a historical fix can miss

**15 December 2026 · 64 sequential reviews · 32 historical pairs prepared · 16 pairs reviewed**

Both tools demonstrated all 16 historical changes. Both also flagged the same two fixed revisions. Those flags exposed a limitation of using a published fix as a reference answer. A program can implement the published fix and still disagree with a different part of our task description.

| Observed outcome | Claude Code | Codex |
| --- | ---: | ---: |
| Original revisions with at least one example demonstrating the fix | 16/16 | 16/16 |
| Fixed revisions flagged | 2/16 | 2/16 |
| Examples demonstrating a change between versions | 17 | 20 |
| Other examples where the stated answer differed from both versions | 2 | 3 |
| Examples already passing on the reviewed code | 0 | 0 |
| Invalid reviews | 0 | 0 |

The [protocol](protocol.md) required at least one already-passing example or a difference in detection or fixed-version flags on two or more pairs. Neither occurred. A separate process reproduced the [ledger](wave1.json) byte for byte. The recorded decision closed collection at 64. The remaining 16 pairs were checked offline only. Counts of examples were secondary and multiple examples can cover one defect.

## Why four flags do not establish four false alarms

The two affected pairs concern [initial text markers](https://github.com/theskumar/python-dotenv/commit/bca6644d9aedbe287b792b756b3ae3d650cd0d3a) and [recovery after malformed lines](https://github.com/theskumar/python-dotenv/commit/bad5771ce54fd643538f177aab1465e4375e2039). We inspected all five examples outside the targeted changes after scoring.

- Four reports, including three on fixed revisions, used an assignment such as `export = red`. Our brief permits a word as a key and surrounding whitespace. Both revisions can treat that word as a directive instead. These are reproducible discrepancies with our brief. That alone does not establish an upstream bug.
- The remaining report, on a fixed revision, expected an empty value from `a=# x`. Our brief mentioned a broad character set and then restricted values to letters and digits. It gave no clear rule supporting this example. Treat this as a specification problem and exclude it from any interpretation of false alarms. The frozen raw flag count stays unchanged.

**Follow-up stress test.** We ran the same 4,096 generated strings on each of four historical snapshots, for 16,384 evaluations. On each snapshot all 448 assignments using the lowercase key `export` with whitespace before the equals sign disagreed with the simple assignment rule. All 3,648 other inputs agreed. This targeted check was designed after seeing the reports. It does not estimate prevalence. [Results](parser-check.json) · [Generator](../../check_public_parser.py)

## Evidence and limits

The [manifest](admission.json) links each fix and its first parent to the task and regression evidence. We adapted examples from upstream behavior and tests. Across the 32 pairs, both versions passed 56 visible examples. Each original failed at least one of the 62 hidden examples across the bank and every fixed version passed its assigned checks. In total there were 236 qualification evaluations. The [schedule](schedule.json) balanced projects within each wave.

The first wave used four fixes each from [Boltons](https://github.com/mahmoud/boltons) and [more-itertools](https://github.com/more-itertools/more-itertools), and two each from [humanize](https://github.com/python-humanize/humanize), [python-semver](https://github.com/python-semver/python-semver), [packaging](https://github.com/pypa/packaging) and [python-dotenv](https://github.com/theskumar/python-dotenv). The AI-assisted team prepared and checked the cases. Reviewers saw selected code excerpts and a focused task contract, without a diff, repository access or the paired revision. Public code may be familiar from training. Project identifiers were masked where feasible. Human review is pending. This exploratory exercise measured reproduction of historical changes, with no writer revision or evidence of a general ranking.

Live collection ran from 15:57:02 to 16:07:38 IST. All 64 sessions were distinct, sequential and audited. All 294 Codex usage readings, with at least one in each command, stayed above the stop setting. The conservative stop was 45% remaining and the user floor was 40%. Authentication used the operator's existing Claude and ChatGPT subscriptions. Paid overage was disabled on both at preflight. The observed credit balance was unchanged. No extra spending was observed. Receipts do not establish invoice totals.

## Verification

The protocol and dispatch files were frozen in local commit `1c14e47`. With the project Python environment, run `python3 -B -m unittest tests.test_natural -v` for the redacted evidence. On the collection host, `python3 -B -m natural.verify replay` checks the private captures and reruns the examples, and `python3 -B check_public_parser.py` regenerates the follow-up results. All three commands are offline. The original public Git histories, account details and raw captures are outside version control.

Next, separate claims into demonstrated historical changes, independently supported discrepancies shared across revisions, ambiguous requirements and disproved claims. A revision experiment needs an independent assessment of the second category before deciding what to withhold.
