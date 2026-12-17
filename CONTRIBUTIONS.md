# Who did what

Second Pass Lab was developed collaboratively with AI assistance. This page separates direction from implementation so that nobody has to guess.

## Vansh Verma

- Set the research question (when should one coding agent act on another's review) and the product goal behind it.
- Fixed the limits the work ran under: existing subscriptions only, no extra spending, a usage floor that stopped collection early if reached, sequential sessions, and privacy rules for what may leave the machine.
- Authorized each live run and each conditional extension, and authorized a blind AI audit in place of a second human reader for the exploratory rounds.
- Asked for the harder experiments after the first pilot produced nothing to filter, and directed the move toward historical fixes, the offline trials and, later, joint agent work.
- Decided what to do next after each stage.

## AI assistants

- **ChatGPT and Codex** helped design the experiments and implemented the harness: the coordinator, scheduler, run store, isolated executor, task packages, scoring, audits and tests. Codex operated the live runs and the offline trials, verified the evidence and drafted the protocols and result reports.
- **A separate Codex reader** audited the task packages and recorded blind predictions before seeing the solutions.
- **Claude Code and Codex** were the two participants. Their drafts, reviews and revisions are the data.
- **Claude** prepared the v1.0 packaging (README, technical report, roadmap, notices and the test workflow) from the existing records and reran the test suite and the published analyses independently on Linux with Python 3.12. Claude also prepared the public edition (withholding the unused task pairs and the account details, and listing every changed file) and wrote the portable replay of the parser repair trial.
- **Codex** reviewed the release candidate before publication. Its findings on commit metadata, account details, unused test material, licence notices, one inaccurate sentence about protocol commits and the missing portable replay were addressed in this edition.

## What has not happened

- No independent human has reviewed the tasks, the hidden checks or the reports.
- No result has been peer reviewed, preregistered or externally replicated.
- No line of this repository should be read as code written by hand without AI assistance.
