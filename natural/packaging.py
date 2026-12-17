"""Historical release-selection regressions with documented behavior."""
REPO = "pypa/packaging"
MODULES = ("specifiers", "version", "utils", "tags", "_manylinux", "_musllinux", "_elffile", "_structures")
COMMON = """Versions are valid public Python package versions. Restrict numbers to 0..99 and release tuples to 1..5 components. """
FOCUS = ["Specifier", "_coerce_version", "_public_version", "_base_version", "_version_split",
         "_version_join", "_is_not_suffix", "_pad_version", "_pep440_filter_prereleases",
         "canonicalize_version", "_canonicalize_version", "_cmpkey", "_parse_letter_version",
         "_parse_local_version", "InvalidVersion", "InvalidSpecifier"]


def item(name, commit, brief, visible, hidden, note, expression, group=False, structures=True):
    files = {f"pkg/{m}.py":f"src/packaging/{m}.py" for m in MODULES if structures or m!="_structures"}
    return dict(name=name, commit=commit, files=files, brief=COMMON+brief, visible=[visible],
                hidden=[hidden], evidence="tests/test_specifiers.py "+note,
                focus=FOCUS+(["SpecifierSet"] if group else []),
                adapter="from pkg.specifiers import Specifier, SpecifierSet\n\ndef solve(case):\n    return "+expression+"\n")


CASES = [
    item("prefix", "c52d2b30465ace6d11f54c01b6ea30419a94b5ef",
         "Input is [prefix,candidate] of two numeric release strings optionally preceded by a decimal epoch and !. Return whether candidate matches the release prefix. Epochs default to zero and must agree. Missing trailing release components have value zero. Ignore extra candidate components.",
         [["1.2","1.2.3"],True], [["3!2.0.0.0","3!2.0"],True], "long epoch wildcard",
         'Specifier("=="+case[0]+".*").contains(case[1])'),
    item("select", "63af696867fd7ffd209c168fd600364aa4f9e4c7",
         "Input [constraint,versions,pre] consists of a string (empty for unrestricted or >= followed by a numeric dotted release), a list of 1..8 dotted release strings optionally ending in aN or bN, and a boolean. Return a list of the original zero-based indices of matching releases, preserving order and duplicates. Allow alpha and beta releases only if pre is true. They sort below the corresponding final release. Compare numeric components with implicit trailing zeros.",
         [[">=2",["1.2","2.1"],True],[1]], [["",["1.2a1","2.3"],False],[1]], "test_empty_specifierset_filter_with_key",
         'list(SpecifierSet(case[0]).filter(list(range(len(case[1]))), key=lambda i: case[1][i], prereleases=case[2]))', True),
]
