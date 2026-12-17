# Independent AI review of the matched programs

On 15 December 2026 a separate AI reviewer compared the four generators in [blind](../../blind/) with the [task contracts](../hard/contracts.json) and reference sources. The reviewer could see both variants and their labels. Human review remains open.

**Program identity.** Reconstructing the source strings from literals and replacements produced 64 distinct three-file programs, 16 per task. All 192 module texts parsed. The SHA-256 of the sorted program fingerprints, one lowercase hex digest per line with a final LF, was `15911934c570b063a2b8eb31f6c19ed0563a70591fdbb4b7d7f46e2cd76737b0`.

**Matching and blinding.** Each of the 32 pairs shares its refactoring and differs in one file. Each edit appeared to target one rule. For example, rounding the parcel balance changes half-cent cases, while sorting booking cancellations changes log order. I found no second independent defect, embedded fault name, hint comment or consistent stylistic marker of the assigned label. Similar source across pairs could reveal differences if a reviewer saw multiple versions. The controller's labels and pair metadata must stay private.

**Allocation.** The [schedule logic](../../blind/fixtures.py) shuffles eight blocks of 16 assignments. Each block includes both variants for all four tasks, each assigned once to Claude and once to Codex by identical program hash. Each wave has 64 planned assignments, split evenly across stacks and labels. The two waves cover different edits.

This offline source review involved no participant access, program execution or provider calls. It checks the planned allocation. Actual delivery, runtime qualification and correctness across all valid inputs remain outside its scope.
