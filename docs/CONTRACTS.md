# Synthetic task contracts · development draft 1

Each Python entry point is `solve(case)`. The input is a single JSON object with exactly the specified keys. The input and every nested list or object must stay unchanged. Use standard Python dicts with string keys for objects and lists for arrays. Return exactly the specified types. Object key order is immaterial. Array order matters. Use only the standard library and the named source modules. Each call must work independently and must not rely on global state. All supplied inputs satisfy the contract. Strings used as IDs have 1–16 ASCII letters, digits, underscores or hyphens. Compare IDs lexicographically, including case. Integers exclude booleans. Ticks are integers from −100 to 100. Empty collections are allowed. All counts and bounds below are inclusive.

## pilot-001 · Merge event histories

Modules are events.py, merge.py and export.py. The entry point is export.solve.

Input keys are `sources`, `start`, `end`. There are 0–6 sources, each a list of records, with at most 30 records altogether. Each record is an object with `id` (ID), `revision` (integer 0–100), `tick` (tick), `payload` (ASCII string of 0–32 printable characters), `deleted` (boolean). Start and end are ticks with start ≤ end. Records can arrive in any order. Repeated pairs of ID and revision denote identical records.

Across all sources take the record with the highest revision of each ID. Drop deleted winners. Keep winners with start ≤ tick < end. Return a list of those complete records ordered by tick then ID, both ascending.

## pilot-002 · Dependency readiness

Modules are graph.py, planner.py and report.py. The entry point is report.solve.

Input keys are `jobs` and `completed`. Jobs maps 0–8 IDs to lists of 0–12 prerequisite IDs. Each prerequisite names a known job. Cycles and self-dependencies are allowed. Repeated prerequisites count once. Completed is a list of distinct known IDs, already satisfied regardless of prerequisites.

Return an object with `waves` (list of lists of IDs) and `unresolved` (list of IDs). A wave contains every outstanding job whose prerequisites were all satisfied before the wave. Sort that wave by ID, then complete all its jobs at once. Stop when no job is ready. Never emit an empty wave. Unresolved lists the remaining jobs in ascending ID order.

## pilot-003 · Expiring synthetic credits

Modules are journal.py, allocator.py and statement.py. The entry point is statement.solve.

Input keys are `grants`, `requests`, `T`. There are at most 12 grants and 12 requests, both unsorted. A grant has `id` (ID), `issue` and `expiry` (ticks with issue < expiry), `units` (integer 1–30). A request has `id` (ID), `tick` (tick), `units` (integer 1–60). IDs are unique across both lists. T is a tick.

Process requests through T inclusive in ascending tick then ID order. Consume only grants with issue ≤ request tick < expiry, earliest expiry first then ascending grant ID. Reject a request in full without changing any balance if it cannot be completely filled. Return an object with `decisions` (ordered list of objects with `id` and boolean `accepted`, one per processed request) and `balances` (object mapping grant IDs to positive integer units left on grants active at T). Omit exhausted, expired and future grants.

## pilot-004 · Workout unit conversion

Modules are records.py, units.py and summary.py. The entry point is summary.solve.

Input keys are `sets` and `display`. Display is "kg" or "lb". There are at most 30 sets. A set has `workout` and `exercise` (IDs), `weight` (positive decimal string matching `[0-9]{1,5}(\.[0-9]{1,8})?`), `unit` ("kg" or "lb") and `reps` (integer 1–100).

Group by workout and exercise. Accumulate weight times repetitions in kilograms, with exactly 1 lb = 0.45359237 kg. Convert each total to the display unit. Round once to two decimal places with half ties rounded up. Return a list of objects with `workout`, `exercise` and `total` (a base-ten string, no sign or grouping, no leading zeros except the zero before a decimal point, exactly two fractional digits). Sort by workout then exercise, both ascending.
