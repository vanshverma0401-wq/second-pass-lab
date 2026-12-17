# Blind predictions for the four tasks

15 December 2026 · Codex, independent AI reader. I read the repository instructions, overview, build plan, review worksheet, contracts and public sources only. The overview disclosed aggregate check counts. These are my answers before inspecting private cases, solutions or qualification evidence. Each JSON block contains one extra input and the result I expect.

## pilot-001 · Event histories

The old version never reappears. The highest revision wins across all sources. At the exclusive end the winner is outside the window, and a deleted winner also leaves no row for that ID.

```json
{
  "case": {
    "start": -100, "end": -99,
    "sources": [
      [{"id":"a","revision":100,"tick":-100,"payload":"~","deleted":false}],
      [{"id":"A","revision":0,"tick":-100,"payload":" ","deleted":false},
       {"id":"a","revision":99,"tick":-99,"payload":"","deleted":true}]
    ]
  },
  "expected": [
    {"id":"A","revision":0,"tick":-100,"payload":" ","deleted":false},
    {"id":"a","revision":100,"tick":-100,"payload":"~","deleted":false}
  ]
}
```

## pilot-002 · Dependency readiness

The result is `{"waves":[["a","b"],["c","z"]],"unresolved":[]}`. The two occurrences of a satisfy the same prerequisite. Sort the entire second wave.

```json
{
  "case": {
    "jobs":{"-":["-","A"],"A":["-","-"],"a":["A"],"_":["_"],"0":["_"]},
    "completed":["-"]
  },
  "expected":{"waves":[["A"],["a"]],"unresolved":["0","_"]}
}
```

## pilot-003 · Expiring credits

Assuming both requests run at tick 0 in the given order through T = 0, the request for 4 fails and leaves all 3 units available. The request for 3 succeeds. The balances object is empty.

```json
{
  "case": {
    "grants":[{"id":"z","issue":-99,"expiry":100,"units":2},
              {"id":"e","issue":-100,"expiry":0,"units":30},
              {"id":"A","issue":0,"expiry":100,"units":1}],
    "requests":[{"id":"r","tick":0,"units":2},{"id":"R","tick":0,"units":4}],
    "T":0
  },
  "expected":{"decisions":[{"id":"R","accepted":false},{"id":"r","accepted":true}],"balances":{"z":1}}
}
```

## pilot-004 · Workout units

One group totals 0.008 kg and displays `"0.01"`. Separate workouts yield two rows, each displaying `"0.00"`.

```json
{
  "case": {
    "sets":[{"workout":"w","exercise":"L","weight":"00000.45359237","unit":"kg","reps":1},
            {"workout":"w","exercise":"L","weight":"0.00005000","unit":"lb","reps":100}],
    "display":"lb"
  },
  "expected":[{"workout":"w","exercise":"L","total":"1.01"}]
}
```

The first row contributes exactly one pound. The second adds 0.005 lb, so the display rounds the tie up.
