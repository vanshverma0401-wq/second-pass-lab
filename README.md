# Second Pass Lab

[![tests](https://github.com/vanshverma0401-wq/second-pass-lab/actions/workflows/tests.yml/badge.svg)](https://github.com/vanshverma0401-wq/second-pass-lab/actions/workflows/tests.yml)

**When should a coding agent act on another agent's review?**
Second Pass Lab is a research harness that lets Claude Code and Codex review each other's programs, checks every review claim by running it, and compares what happens when the writer receives all claims, only the claims that reproduced, or no feedback at all.

**Status: v1.0.0, exploratory research.** The harness, the protocols, the redacted evidence and the analysis code are complete and reproducible. The main question is still open, and this page says exactly why. This is the [public edition](docs/PUBLIC-EDITION.md) of the study: unused test material and account details are withheld, and their fingerprints are published instead.

## The finding so far

Across **253 live sessions** and two two-hour offline trials, **checking the feedback almost never changed it.** On these tasks every reviewer claim that could be run was confirmed, except one claim on an ambiguous parser requirement, so the filter had almost nothing to remove. When the filter was fed deliberately false advice, it blocked all of it (13 of 13 scripted controls and 12 of 12 false reversals).

That is not evidence that filtering has no effect. The feedback delivered under the two policies was almost identical, so there was too little variation to estimate one. The cause is clear: the harness reproduced the recorded outcomes and rejected the constructed incorrect claims, but short, well-specified tasks produced a ceiling, with no natural bad advice to filter. Whether filtering helps a live writer when a review mixes a real defect with a plausible wrong suggestion is the next experiment, not a result claimed here.

## How one comparison runs

```mermaid
flowchart LR
    T["Task brief and<br/>visible tests"] --> D["Draft<br/>(one tool writes)"]
    D --> R["Review<br/>(the other tool, fresh session,<br/>up to three runnable claims)"]
    R --> C{"Independent check:<br/>reference agrees with the claim<br/>and the draft fails it twice"}
    C -->|"every claim"| A["Revision with<br/>all claims"]
    C -->|"reproduced claims only"| V["Revision with<br/>confirmed claims"]
    D --> N["Retry with<br/>no feedback"]
    A --> H["Hidden tests in an<br/>isolated WASI guest"]
    V --> H
    N --> H
```

Each claim is a concrete input with an expected output, never free text that gets executed. The same draft and the same review feed both revision routes, so the only thing that differs is which claims were delivered. Submitted programs run only inside a bounded WebAssembly guest with no network, a memory cap and a time limit. Protocols, schedules and stop rules were frozen in a local commit before each live run.

![The offline demo: one frozen draft, two review findings, one forwarded and one withheld, and the test outcome of each route](docs/assets/demo.png)

*The bundled offline demo (`demo/report.html`). Its three examples are scripted to show the mechanism and contain no model measurements.*

## Results

| Stage | What ran | What happened | What it does not show |
| --- | --- | --- | --- |
| [Supervised handoff](docs/HANDOFF.md) | 4 live sessions, both directions | Both drafts passed all 10 checks and both reviews were correctly empty | No faulty draft, so no detection or filtering |
| [First pilot](docs/PILOT-RESULTS.md) | 57 live sessions on 4 synthetic tasks (7 more blocked by one malformed reply) | Checking changed **0 of 14** reviews. Twelve were empty. Two claims named the same real bug, and the retry with no feedback fixed it too | Whether withholding a claim helps or hurts |
| [Harder round](docs/hard/RESULTS.md) | 64 live sessions on 4 harder tasks | All 8 drafts passed, all 16 reviews were empty, all 40 revisions kept the draft | Anything about filtering: there was nothing to filter |
| [Blinded review](docs/blind/RESULTS.md) | 64 live reviews of 16 seeded faults and 16 matched controls | Both reviewers demonstrated **16 of 16** faults with **0 of 16** false alarms. All 32 examples reproduced | A ranking of the tools. Short programs produced a ceiling |
| [Historical fixes](docs/natural/RESULTS.md) | 64 live reviews of 16 real fixes from six open-source Python projects | Both reviewers demonstrated all 16 fixes. Both also flagged the same 2 corrected versions. Those four flags were three reproducible discrepancies with our own task brief, supported by a separate check, and one expectation the brief left ambiguous | False-alarm rates. The code is public and may be familiar to the models |
| [Parser repair trial](docs/repair/protocol.md) | Offline, 3,981,312 program and input evaluations | Filtering changed **1 of 8** patch choices, with no difference on the primary inputs. On a secondary compatibility check, failures for that one choice were 56,808 with confirmed claims and 248,832 with all claims | Live writers. A fixed search chose among hand-written patches |
| [Cross-project decisions](docs/crosscheck/RESULTS.md) | Offline, 14 fix pairs, 56 saved reviews, 5,596,416 evaluations | All 33 claims were confirmed. Checking changed **0 of 56** decisions and blocked **12 of 12** deliberately false reversals | Live writers. The decisions were between published versions |

Sessions include drafts, reviews and revisions, so 253 sessions are far fewer than 253 independent problems. The pilot and the harder round each rest on four tasks.

## Try it in two minutes

You need Python 3.12 or later and nothing else. There are no packages to install, no accounts and no model calls.

```sh
python3 -B -m unittest discover -s tests          # 180 tests
python3 -B demo.py run --out run-01               # rebuild the demo
cmp demo/report.json run-01/report.json           # no output means identical bytes
python3 -B -m repair.quick                        # replay the start of the parser repair trial
python3 -B -m public_edition                      # check the published fingerprints against this copy
```

Then open `run-01/report.html` in a browser. Some tests are skipped away from the original machine because they need macOS isolation, the locally built WebAssembly guest or the private list of withheld task names. The count is printed at the end of the run.

## Recompute the published results

These commands rebuild each analysis from the redacted evidence in this repository and check its internal consistency (pairing, prompt hashes, totals).

```sh
python3 -B analyze.py docs/pilot-plan.json --scores docs/evidence/v05-scorecard.csv   # first pilot
python3 -B analyze.py docs/hard/plan.json --scores docs/hard/v06-scorecard.csv        # harder round
python3 -B analyze_blind.py                                                           # blinded review
python3 -B verify_handoff.py docs/evidence/v04-supervised.json                        # supervised handoff
python3 -B -m unittest tests.test_natural tests.test_crosscheck -v                    # historical fixes and decisions
python3 -B -m repair.quick --full                                                     # parser repair trial, all 3,981,312 evaluations
```

The last command reruns the whole parser repair trial in an ordinary Python process, in about two minutes, and compares every total with the published table. It rebuilds the ten parser programs from the bundled python-dotenv snapshots and the hand-written patches, checks each against the fingerprint frozen before the trial, and runs the trial's own generated inputs. It does not repeat the step that chose a patch from the saved reviews, because those reviews stay private. The choices are recorded in [docs/repair/quick-check.json](docs/repair/quick-check.json).

## What you cannot rerun from this repository

Being direct about this matters more than looking complete.

- **The live sessions.** They need your own Claude Code and Codex access, the pinned command-line versions (Claude Code 2.1.347, and Codex CLI 0.177.4 or 0.178.0-alpha.5 for the historical stage), and macOS, because the session adapter relies on the macOS sandbox. Model behaviour also changes over time, so a rerun is a new measurement.
- **The cross-project trial, and both offline trials inside the original sandbox.** Each ran for two hours on the original machine with a pinned CPython WebAssembly guest and local copies of the historical repositories. The audited totals and decision tables are published here, and the parser repair trial can be replayed in full outside the sandbox (see above). The build steps for the guest are in [docs/BUILD.md](docs/BUILD.md).
- **Raw replies and prompts.** The repository holds redacted ledgers with hashes, scorecards and analyses. Raw model replies, usage logs and account data are not published, except the four one-line replies of the supervised handoff, which are its result.
- **The second review waves.** Thirty-two qualified task pairs that no reviewer saw are withheld so that they stay unseen. What is published for them is fingerprints and qualification status: each withheld program's SHA-256, that it passes the visible examples, and that the faulty version fails at least one hidden example. The entries for the withheld historical fixes also keep the fingerprints of the task definition, both source versions and both prompts, the number of visible and hidden examples, and the positions of the hidden examples the original version fails. No program, fault description, project commit, task name, failing input or per-suite failure count is published.

## Limits

- This is exploratory work. Protocols were written before each run but nothing was preregistered, and no result here is a confirmatory test.
- The four live-stage protocols were committed to the private development history before their runs, and the reports cite those commits. The two offline protocols were written before their runs but were never committed, so only file times and the hashes each run locked at its start support their timing. None of this can be checked from this repository alone.
- The samples are small and related: four tasks per development round, sixteen matched pairs in four families, sixteen fixes from six projects.
- The check relies on a trusted reference for each task. Ordinary code review rarely has one.
- The study compares two tools as configured on 15 December 2026. It does not isolate the models behind them and does not rank them.
- The tasks, checks and reports were designed with AI assistance, and the independent task audits were done by an AI reader. **Independent human review is still pending.**
- Every task published here has been seen by the reviewers and is development material. The 32 pairs that no reviewer saw are held back as unseen test material, with their fingerprints in [docs/PUBLIC-EDITION.md](docs/PUBLIC-EDITION.md). They are few and come from the same task families, so a confirmatory study still needs new tasks and a plan fixed in advance.

## Where things are

| Path | Contents |
| --- | --- |
| [docs/technical-report.md](docs/technical-report.md) | The full write-up: question, design, each stage, limits and related work ([PDF](docs/technical-report.pdf)) |
| [docs/STUDY.md](docs/STUDY.md) and `docs/*/protocol.md` | The protocol for each stage. Three have account details removed, as listed in the public-edition notes |
| [docs/PUBLIC-EDITION.md](docs/PUBLIC-EDITION.md) | What this public edition withholds, the fingerprints it publishes instead, and how the evidence still verifies |
| [public_edition.py](public_edition.py) | Checks the published file hashes and stage configuration fingerprints against this copy and the evidence |
| [docs/evidence](docs/evidence), [docs/hard](docs/hard), [docs/blind](docs/blind), [docs/natural](docs/natural), [docs/crosscheck](docs/crosscheck), [docs/repair](docs/repair) | Redacted ledgers, scorecards, schedules and analyses for each stage |
| `pilot/`, `hard/`, `blind/`, `natural/`, `repair/`, `crosscheck/` | Task packages, controllers, scoring and audits for each stage |
| `coordinator.py`, `run_store.py`, `schedule.py`, `pilot_wasi.py` | The resumable coordinator, the run store, the scheduler and the isolated executor |
| [docs/HISTORY.md](docs/HISTORY.md) | The dated delivery plan and front page as they stood during the work, including the older offline commands |
| [third_party/](third_party) | Licence texts of the six open-source projects and the four python-dotenv parser snapshots used by the repair replay |
| [ROADMAP.md](ROADMAP.md) | What comes next |

Most files are byte-identical to the frozen study copy. The ones that differ are listed with the SHA-256 of both versions in [docs/public-edition.json](docs/public-edition.json), and the hash checks in the tests run against that list.

## Credit and AI assistance

This project was developed collaboratively with AI assistance. Vansh Verma set the research question and the product goal, fixed the spending and privacy limits, asked for the harder experiments and directed each next step. AI assistants designed and implemented the harness, ran the experiments, analysed the results and drafted the reports under that direction. Claude Code and Codex were also the two tools being studied. [CONTRIBUTIONS.md](CONTRIBUTIONS.md) has the detail.

The historical tasks are based on public fixes in Boltons, more-itertools, humanize, python-semver, packaging and python-dotenv. Their licence texts are in [third_party/licenses](third_party/licenses). The only upstream source included is four snapshots of one python-dotenv file, used by the repair replay. See [THIRD_PARTY.md](THIRD_PARTY.md).

## Licence and citation

MIT licence, see [LICENSE](LICENSE). To cite this work, use [CITATION.cff](CITATION.cff).
