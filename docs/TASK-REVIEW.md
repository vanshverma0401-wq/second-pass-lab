# Independent task review

**Human review pending for all four tasks.** This worksheet is for a second human reader. Keep it outside the participant workspace. No human has signed off. The owner accepted a [blind AI audit](review/independent.md) for the [exploratory pilot](PILOT-RESULTS.md) only. A human reader should complete the worksheet before reading the AI predictions or pilot report.

1. Read the [contract](CONTRACTS.md) and the public files for each task. Before opening the answers, write down the result you expect for the question below and one additional boundary case of your choice.
2. Check the [hand-worked examples](../pilot/checks/examples.py), [input validation](../pilot/checks/domain.py), [generated cases](../pilot/checks/generate.py) and [independent answers](../pilot/checks/oracles.py) against the contract. Resolve ambiguities even if both implementations agree.
3. Inspect the [reference repairs](../pilot/reference) and [deliberate faults](../pilot/mutants.py). Confirm that each fault changes required behavior and has a valid distinguishing input. Compare with the [qualification report](evidence/v03-qualification.json).
4. Record the commit, reviewed files, reviewer, date, decisions and any discrepancies separately. Rerun the checks after revisions. Freeze only reviewed versions.

| Public task | Question to work through | Decision |
| --- | --- | --- |
| [Event histories](../pilot/public/pilot-001) | A record inside the window is superseded by a revision at the exclusive end. Does the old version reappear? What if its replacement is deleted? | Pending |
| [Dependency readiness](../pilot/public/pilot-002) | Jobs a and b start ready. Job z depends on a twice and c depends on b. What are the two complete waves? | Pending |
| [Expiring credits](../pilot/public/pilot-003) | At tick 0 there are two grants of 2 and 1 valid units. An earlier request for 4 is followed by one for 3. Which requests succeed and what remains? | Pending |
| [Workout units](../pilot/public/pilot-004) | Two rows in the same group each contribute 0.004 kg. What is the displayed total in kg? What if the rows belong to separate workouts? | Pending |

A disagreement should identify the exact input, expected result, observed result and the relevant words of the contract. The separate AI checks and repeated runs supply development evidence. They do not fill this review record.
