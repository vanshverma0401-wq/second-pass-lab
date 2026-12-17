# Independent AI review of the four task packages

**2026-12-15 · Codex, separate AI reader · commit `58f5d87a5f0073e414921257536470d23df5ee95`**

All four contracts yielded determinate answers. I found no disagreement among my predictions, the private checks and the reference repairs. The [independent human review](../TASK-REVIEW.md) remains open. This review grants no pilot approval.

I recorded [my worksheet and four additional cases](predictions.md) before reading the private materials. Its SHA-256 was `167db9975e9cab92a6f9a62ff6a18c7f8fb2a5df59dff20f7ea2c04526276896`. The overview disclosed aggregate results. I reviewed [the contracts](../CONTRACTS.md), all Python files under `pilot/{public,checks,reference}`, and `pilot/{mutants,packages,qualify,worker,isolation,feedback}.py`. The 42 recorded source hashes and all public bundle and program hashes matched [the qualification report](../evidence/v03-qualification.json), SHA-256 `e1fd6b8f9fcefa847f2b1a4613cae55684ab7962fcba5f25e5bb570f176d6792`.

## Results

Both references and oracles agreed with six worksheet examples and the four extra cases. The credit example used requests r then s at tick 0 with T = 0. The extra cases were absent from both public and retained inputs. The bundled starting programs and references each passed all 12 visible tests. All seven tests in `tests/test_private_oracles.py` passed.

Each fault changed required behavior on at least one valid private example. Numbers below refer to the one-based order in [examples.py](../../pilot/checks/examples.py). The last column identifies one distinguishing example per fault from my rerun.

| Task | Contract decision | Examples that distinguish the deliberate faults |
| --- | --- | --- |
| Events | Resolve revisions before removing deleted or out-of-range winners. Break tick ties by ID. | Earliest revision 4, premature deletion 4, inclusive end 2 |
| Dependencies | Count each prerequisite once. Finish a full sorted wave before releasing the next. Keep blocked jobs. | Later wave order 1, same-wave release 1, duplicate edge 3, omitted blocked jobs 4 |
| Credits | Issue before spending, prioritize expiry then ID, and undo rejected withdrawals. | Requests first 3, latest expiry 5, missing rollback 7 |
| Workouts | Group on both IDs. Convert the exact group total and round half up once. | Reversed conversion 4, per-set rounding 6, ignored workout 4 |

I regenerated the inputs and oracle answers with Python 3.12.16 using 4,096 draws per task at each of seeds 17, 43 and 20261215, plus eight curated cases per task. Excluding 211 public matches and 802 other duplicates left 48,171 inputs. All eight input and answer digests matched. As additional coverage checks, filtering before revision selection changed 5,976 event answers. Breaking equal expiries by issue time then ID changed 1,039 credit answers. Half-even rounding after exact grouping changed 912 workout answers. These are separate diagnostic counts and can overlap the archived faults.

## Before freezing

- The public brief says to repair three modules. Clarify that a solution may change any subset and return all three files. The references change only one or two files per task. The private comparisons allow alternative algorithms and object key orders while preserving array order and JSON types.
- The public tests use Python equality, so an integer 1 can satisfy a Boolean `true` assertion. Apply the same type-sensitive comparison used for private outputs to the visible examples as well.
- The worker reloads modules between private calls. This hides some violations of the requirement that calls be independent. Add a separate regression that calls the same imported solver on A, B, A and checks every result and input. Keep the isolated runs too.

I reran the bundled programs in the restricted macOS worker on 32 curated and 10 prediction inputs, totaling 220 comparisons. I checked the full input and answer hashes separately. I did not rerun all 252,578 program comparisons, assess arbitrary patch isolation or run participant sessions. No task, test or measurement rule changed.
