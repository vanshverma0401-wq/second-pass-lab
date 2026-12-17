# Independent AI review of the four repair contracts

On 15 December 2026 a separate AI reviewer read the repository instructions, README, build plan and [contracts](contracts.json). The reviewer calculated [eight predictions](predictions.json) by hand and reported their file digest to the coordinator before opening the task modules. No predictions changed after inspection. Human review remains open.

| File at the time of prediction | SHA-256 |
| --- | --- |
| contracts.json | `c7a7c648bfce9db68220d75bd5292647ec9085c2c87c9b9f76b5e63a3f35ef5a` |
| predictions.json | `78bde11adf2809e3048979fd425357f83f5843868a9731b28fab33d080a94945` |

## Why these outcomes follow

The numbers below follow the order of cases in each prediction pair.

| Task | Case | Calculation |
| --- | --- | --- |
| calendarflow | 1 | At tick 2, Y protects the one spare light and blocks W. At tick 3, H releases its light. Y now ties X at priority 2 and wins on age. Its second option fits, leaving one microphone free. |
| calendarflow | 2 | F, A and Z start in row order. A and F finish in ID order, then B and D expire. Only X and Z can still be cancelled. K precedes J in input order and takes all three resources. |
| matching | 1 | Slots 0 and 2 conflict. Assigning slots 0 and 1 would cost only 3 but give both jobs risk 1. Slots 1 and 2 cost 6 and give both risk 0. Either ordering wins and the last job always skips. |
| matching | 2 | Each of three jobs can skip while the other two exchange slots. All six plans share one depot and give each assigned job risk 1. Every job can use either slot or skip, giving mask 7. |
| parcel | 1 | The two 500 g lines split 3 cents as 2 and 1 in take order. Send 5 gets one returned unit and pays 2 cents since 2.5 rounds down. The final return crosses lots and leaves one unit of lot 7 on send 9 at 1 cent. |
| parcel | 2 | The later revision-9 row for ID 8 wins. ID 2 is void. Back 9 misses before send 7 ships three units at zero cents and misses two. The next return supplies send 1, whose 1.5 cents rounds up to 2. |
| transit | 1 | The zero-fare pass on line 2 survives the switch to line 3 and covers departure 5. It expires at 6, so the last ride adds 3 to the 2 paid on line 3. The two identical rides give distinct paths. |
| transit | 2 | Both approaches to stop 2 reach the fare cap by ride 3. The earlier departure on another line would require a three-minute transfer. Both feasible paths tie despite different ride counts. Only ride 3 is mandatory. |

## Checks and findings

All four titles and briefs matched the snapshot at inspection. All eight hand predictions passed the individual validators and matched the host oracles exactly. The 12 visible cases and 32 regression cases also validated and agreed with the oracles. Comparing deep copies before and after checks showed no input mutation. Only the eight predictions were blind.

The original transit generator could produce an invalid input. Its first draw with Python's `random.Random(43496)` included `[1,3,19,21,1,7]`. A chain of five two-minute rides and four two-minute gaps can reach minute 21 from minute 3. The contract and validator both require arrival by minute 20. After I reported the seed, the coordinator bounded arrivals and added direct input validation to the transit oracle. I verified that the same seed now produces `[1,3,19,20,1,7]`, that the full draw validates and that all 52 cases still pass. The contract and predictions stayed unchanged.

I found no conflicting expected outputs or unresolved ranking rules. The shared participant instructions in [public_bundle](../../hard/suites.py) cover input preservation and independent calls for all four tasks. This review covered host-side checks and source inspection. It did not execute guest solutions, assess task difficulty with participants or establish correctness for every legal input.
