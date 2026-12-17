# python-dotenv parser snapshots

Four unmodified copies of `src/dotenv/parser.py` from [python-dotenv](https://github.com/theskumar/python-dotenv), used by the portable replay of the parser repair trial (`python3 -B -m repair.quick`). They are the two revisions on each side of the two fixes the trial studied.

| Folder | python-dotenv commit |
| --- | --- |
| `first-before/` | `68ea2d10dd8e97e6dea67c32742085f27729e3fe` |
| `first-after/` | `bca6644d9aedbe287b792b756b3ae3d650cd0d3a` |
| `records-before/` | `0b2880591780a426b0551436f47a17e7a76d954f` |
| `records-after/` | `bad5771ce54fd643538f177aab1465e4375e2039` |

Copyright (c) 2014, Saurabh Kumar (python-dotenv), 2013, Ted Tieken (django-dotenv-rw), 2013, Jacob Kaplan-Moss (django-dotenv). Distributed under the BSD 3-Clause licence in [LICENSE](LICENSE). The replay checks each file against the fingerprint recorded when the trial was frozen, so an edited copy is refused.
