# Roadmap

Version 1.0.0 closes the exploratory phase: a working harness, seven recorded stages and an honest non-result: the delivered feedback varied too little to estimate what filtering does. The work below is ordered by how directly it answers the open question. Nothing here is a result, and none of it is scheduled until it is designed and frozen.

## 1. A live comparison that can produce different feedback

Give a live writer the same starting draft three ways: with all review claims, with confirmed claims only, and with none. Measure genuine repairs, new regressions, regressions prevented, repairs missed because a true claim was held back, abstentions, time and the cost of checking. Admit a task only when the delivered feedback actually differs between routes, because the first two rounds showed that identical feedback teaches nothing about filtering.

## 2. Reviews that mix a real defect with a plausible wrong suggestion

Every natural claim so far was confirmed, with one ambiguous exception, so the filter was only tested on deliberately false advice. The next task set needs reviews where a true finding and a tempting wrong one arrive together. Keep naturally occurring disagreements separate from deliberately mixed controls, and establish the expected behaviour independently before any model sees the task.

## 3. Independent human review and new held-out tasks

All task audits so far were done by an AI reader. Before any confirmatory claim, a person who did not build the tasks should review the contracts and hidden checks. Every published task is development material. Thirty-two qualified pairs that no reviewer saw are held back, with their fingerprints in [docs/PUBLIC-EDITION.md](docs/PUBLIC-EDITION.md), and can serve as a first unseen wave. They come from the same task families as the published pairs, so they are unseen but not independent. A confirmatory study still needs a larger unpublished task set with sampling, exclusions and precision fixed in advance.

## 4. A portable replay of the cross-project trial

The parser repair trial now replays in full on any machine (`python3 -B -m repair.quick --full`). The cross-project trial still needs the original machine, a locally built WebAssembly guest and local copies of five historical repositories. The same kind of replay for it, and a rebuild of the guest from pinned sources on Linux, would let anyone check every published total.

## 5. Checking without a reference solution

The filter relies on a trusted reference for each task, which ordinary code review does not have. Study weaker checks, such as public invariants or contract tests, and report their scope separately from the reference-assisted results.

## Later, and separate from the study: team mode

A proposed product direction, not part of the controlled research. The user sets goals, permissions, budget and acceptance criteria, and the two agents plan together, divide work, ask each other for counterexamples and debug the same issue. It would be evaluated against the strongest single agent at an equal budget. None of this is built.

The dated plan that guided versions 0.1 to 0.11 is kept in [docs/HISTORY.md](docs/HISTORY.md).
