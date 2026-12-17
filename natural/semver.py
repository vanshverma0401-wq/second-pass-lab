"""Historical fixes to version parsing, comparison, release selection and indexing."""

REPO = "python-semver/python-semver"

_VERSION = (
    "Each version is a string of at most 64 characters. It consists of major.minor.patch, "
    "optionally followed by '-' and a prerelease, then optionally '+' and a build. The three "
    "core fields are unsigned decimal integers without leading zeros. Each suffix is a nonempty "
    "dot-separated list of identifiers, each either such an integer or a nonempty sequence "
    "of letters. All characters are ASCII. "
)
_FILES = {"pkg/version.py": "src/semver/version.py", "pkg/_types.py": "src/semver/_types.py"}
_PROPERTIES = ["major", "minor", "patch", "prerelease", "build"]

CASES = [
    {
        "name": "version-precedence",
        "commit": "e1a633cc445ba63a9fbf23b679994d5fa0554cf7",
        "files": {"lib.py": "semver.py"},
        "adapter": "from lib import compare\n\ndef solve(case):\n    return compare(*case)\n",
        "brief": (
            "Input is a JSON array [left, right] of valid versions. " + _VERSION +
            "Return the integer -1, 0 or 1 according as left ranks below, equal to or above right. "
            "Compare the core triples numerically from left to right. At equal core, a release "
            "outranks a prerelease. Compare prerelease identifiers in order, with numbers ordered "
            "numerically, letters ordered lexicographically by ASCII, and numbers below letters. "
            "If one list is a proper prefix, the longer list wins. Ignore build metadata."
        ),
        "visible": [[["1.10.0", "1.9.8"], 1], [["2.1.7-beta.2", "2.1.7-beta.12"], -1]],
        "hidden": [[["3.2.1-rc.7", "3.2.1-rc.dev"], -1], [["8.1.0-beta", "8.1.0-8"], 1]],
        "evidence": "tests.py::test_should_get_less, test_should_get_greater and test_prerelease_order",
        "focus": ["parse", "compare", "cmp"],
    },
    {
        "name": "release-selection",
        "commit": "4e09ef0e4c94314731f960d4ce763a2da2e096f1",
        "files": _FILES.copy(),
        "adapter": (
            "from pkg.version import Version\n\ndef solve(case):\n"
            "    version, part = case\n    return str(Version.parse(version).next_version(part))\n"
        ),
        "brief": (
            "Input is a JSON array [version, part] with a valid version and a string part chosen "
            "from 'major', 'minor' and 'patch'. " + _VERSION +
            "Return the next release as a major.minor.patch string with no suffixes. Ignore builds. "
            "If a prerelease exists and every core field to the right of the requested part is zero "
            "(including when there are no fields to its right), finalize that core unchanged. Otherwise "
            "add one to the requested part, preserve fields to its left and zero fields to its right."
        ),
        "visible": [[["3.1.8", "minor"], "3.2.0"], [["2.5.0-beta.4", "patch"], "2.5.0"]],
        "hidden": [[["5.3.6+ci.2", "patch"], "5.3.7"], [["7.0.0+dev", "major"], "8.0.0"]],
        "evidence": "tests/test_parsing.py::test_next_version_with_versioninfo",
        "focus": [
            "__init__", "parse", "next_version", "bump_major", "bump_minor", "bump_patch",
            "replace", "to_dict", "__str__", *_PROPERTIES,
        ],
    },
]
