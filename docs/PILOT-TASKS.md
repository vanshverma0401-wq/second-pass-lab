# Four exploratory pilot tasks

All four synthetic Python packages have passed [development checks](V03.md). The [exploratory pilot](PILOT-RESULTS.md) used a [blind AI audit](review/independent.md) with owner approval. [Human review](TASK-REVIEW.md) is pending. The [contracts](CONTRACTS.md) define the exact input bounds and outputs. The three demo exercises and the separate handoff example are excluded. Keep this design sheet outside participant workspaces.

## pilot-001 · Merge event histories

**Domain and modules.** A replay exporter combines offline edit histories. Use `events.py` for records, `merge.py` for conflict resolution and `export.py` for the requested page.

**Contract.** Each unsorted record has a string ID, integer revision, integer tick, payload and deletion flag. Equal ID and revision imply identical records. Across all sources the highest revision per ID wins. Exclude deleted winners. Return surviving records whose ticks fall in the half-open interval `[start, end)`, ordered by tick then ID ascending. Compare strings lexicographically. Inputs are immutable. All times are integer ticks.

**Private evaluation.** Cover conflict resolution, ordering, deletion and range selection together. Verify invariance under source permutation and repeated delivery. Build an independent oracle by enumerating IDs and scanning all records for each winner. Mutate winner selection, exclusion order and the interval boundary separately.

## pilot-002 · Dependency readiness

**Domain and modules.** A local build planner dispatches work in rounds. Use `graph.py` for dependency records, `planner.py` for readiness and `report.py` for the result.

**Contract.** Given a mapping of string job IDs to prerequisite lists and a subset of completed job IDs, return ordered waves and a sorted list of unresolved jobs. All prerequisites name known jobs. Repeated edges count once. Completed jobs are already satisfied and never scheduled. Each wave contains every outstanding job whose prerequisites were satisfied **before** the wave, sorted by ID. Complete the entire wave and repeat until no job is ready. Cycles are allowed.

**Private evaluation.** Check parallelism, unresolved dependencies, completion handling and order invariance. The independent checker asks whether each job can finish within a given number of rounds, reducing the limit for every prerequisite. A separate test enumerates nonempty ready subsets on small graphs and checks the earliest round and unresolved complement. Mutations cover readiness timing, duplicate edges, later-wave sorting and blocked jobs.

## pilot-003 · Expiring synthetic credits

**Domain and modules.** A simulation allocates fictional compute units. Use `journal.py` for input records, `allocator.py` for consumption and `statement.py` for reporting.

**Contract.** Process unsorted grants and requests through integer tick `T` inclusive. IDs are globally unique strings and quantities are positive integers. Grants are valid from issue tick inclusive until expiry tick exclusive. At each tick, make grants available before requests. Process requests by ascending ID. A request consumes units from the earliest expiry first, breaking ties by grant ID. Reject a request in full if available units fall short. Return ordered request decisions and remaining positive balances by active grant ID at `T`.

**Private evaluation.** Exercise time ordering, tie resolution, atomic rejection and residual balances. Check conservation across consumption, expiration and remaining units. Use a bounded oracle that tracks each unit separately. Mutate event precedence, allocation priority and rollback behavior.

## pilot-004 · Workout unit conversion

**Domain and modules.** A training log summarizes mixed-unit sets. Use `records.py` for parsing, `units.py` for conversion and `summary.py` for grouping and display.

**Contract.** Each set has a workout ID, exercise ID, positive decimal weight string, unit (`kg` or `lb`) and positive integer repetitions. Group by workout and exercise. Sum weight times repetitions in kilograms using exactly `1 lb = 0.45359237 kg`. Convert each group total to the requested display unit, round once to two decimal places with half ties rounded up, and emit decimal strings with exactly two fractional digits. Sort rows by workout ID then exercise ID. Return no rows for empty input.

**Private evaluation.** Cover grouping, precision, both conversion directions and row-order independence. Check invariance under splitting a set while preserving total repetitions. Use exact rational arithmetic and integer quotient/remainder rounding in the oracle. Mutate conversion direction, rounding stage and grouping keys.

## Standard admission criteria for future tasks

1. Have a task author prepare a small faulty base revision, an unambiguous public brief and visible tests. Give an independent evaluator only the contract to develop the oracle and private suite. Use synthetic inputs throughout.
2. Have a second person audit the contract, expected outputs and mutants. Require the base to fail a private check, a reference repair to pass both suites and every retained non-equivalent mutant to fail at least one private check. Resolve ambiguities before freezing.
3. Record hashes for the brief, base, suites, reference, oracle and environment. Give participants only the frozen public bundle and the inputs allowed for their assigned stage. Keep the evaluator files and repository history outside their workspaces.
4. Lock all candidate patches for a task before isolated scoring. Never send private failures back into the trial. Use these four tasks to test feasibility and refine the protocol. Reserve fresh tasks for any later confirmatory study.
