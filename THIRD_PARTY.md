# Third-party projects

The historical stage of this study builds tasks around public fixes in six open-source Python projects. Each task records the project, the commit of the fix and the path of the affected module, together with a task brief, an adapter and examples written for this study. Some examples were adapted from upstream behaviour and tests, so the licence text of each project is included under [third_party/licenses](third_party/licenses) and its terms apply to that adapted material.

**Upstream source code in this repository.** Only four unmodified snapshots of one file, `src/dotenv/parser.py` from python-dotenv, under [third_party/python-dotenv](third_party/python-dotenv) with their commit identifiers and the BSD 3-Clause licence. The portable replay of the parser repair trial needs them. No other upstream source is included. Running the historical stage end to end requires your own clones of the projects at the recorded commits.

| Project | Licence | Licence text | Used for |
| --- | --- | --- | --- |
| [Boltons](https://github.com/mahmoud/boltons) | BSD 3-Clause | [boltons-LICENSE](third_party/licenses/boltons-LICENSE) | Historical fix tasks |
| [more-itertools](https://github.com/more-itertools/more-itertools) | MIT | [more-itertools-LICENSE](third_party/licenses/more-itertools-LICENSE) | Historical fix tasks |
| [humanize](https://github.com/python-humanize/humanize) | MIT | [humanize-LICENCE](third_party/licenses/humanize-LICENCE) | Historical fix tasks |
| [python-semver](https://github.com/python-semver/python-semver) | BSD 3-Clause | [before April 2024](third_party/licenses/python-semver-LICENSE.txt), [from April 2024](third_party/licenses/python-semver-LICENSE-2024.txt) | Historical fix tasks |
| [packaging](https://github.com/pypa/packaging) | Apache-2.0 or BSD 2-Clause | [packaging-LICENSE](third_party/licenses/packaging-LICENSE), [Apache](third_party/licenses/packaging-LICENSE.APACHE), [BSD](third_party/licenses/packaging-LICENSE.BSD) | Historical fix tasks |
| [python-dotenv](https://github.com/theskumar/python-dotenv) | BSD 3-Clause | [python-dotenv-LICENSE](third_party/licenses/python-dotenv-LICENSE) | Historical fix tasks, the parser repair trial and its bundled snapshots |

Each licence text was copied on 16 December 2026 from the project's repository at a commit this study used. python-semver changed one line of its licence in April 2024, replacing a placeholder with the name of its organization. The study used revisions from before and after that change, so both texts are included.

The exact commits of the 16 reviewed fixes are listed in [docs/natural/admission.json](docs/natural/admission.json) and in the task files under `natural/`. The 16 fixes that no reviewer saw are withheld and appear there as fingerprints only.

Second Pass Lab is not affiliated with or endorsed by these projects, and nothing in this study is a statement about their quality. Four review flags on two corrected python-dotenv revisions are explained in [docs/natural/RESULTS.md](docs/natural/RESULTS.md): three were reproducible discrepancies with this study's own task brief, and one rested on an expectation the brief left ambiguous. None of them is a finding about python-dotenv.

## Tools studied

Claude Code (Anthropic) and Codex CLI (OpenAI) were used as study participants through their own official command-line clients. This project is independent research. It is not affiliated with, sponsored by or endorsed by either company, and it does not rank the two tools. Product names belong to their owners.

## Runtime

The isolated executor runs submitted programs in a CPython build for WebAssembly (WASI) under Wasmtime. Neither is distributed here. [docs/BUILD.md](docs/BUILD.md) describes how the guest was pinned and built.
