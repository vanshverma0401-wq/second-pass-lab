"""Historical configuration parser regressions. No environment files are loaded."""
REPO = "theskumar/python-dotenv"
BRIEF = """Input is configuration text (a JSON string, 1 to 6 nonblank lines with no trailing line break). Lines use CR, LF or CRLF. Return rows [key,value,lineNumber,error] in order. Line numbers start at 1. Text can begin with one Unicode byte order mark which is not part of the first key. Each record consists of an ASCII word key, equals sign and an unquoted value of ASCII letters, digits, spaces, tabs and #. Ignore surrounding horizontal whitespace. A # preceded by horizontal whitespace starts a comment. Keep other # characters and internal whitespace. A malformed line of the form word colon space word yields [null,originalLineIncludingItsTerminator,lineNumber,true] and parsing continues at the next line. Valid assignments have error=false."""
ADAPTER = """from io import StringIO
from pkg.parser import parse_stream

def solve(case):
    return [[r.key, r.value, r.original.line, r.error] for r in parse_stream(StringIO(case))]
"""


def fixture(name, commit, case, result, note, brief=BRIEF, legacy=False):
    files = {"pkg/parser.py": "src/dotenv/parser.py"}
    if legacy:
        files["pkg/compat.py"] = "src/dotenv/compat.py"
    return dict(name=name, commit=commit, files=files, adapter=(ADAPTER.replace("r.value,", "r.original.string if r.error else r.value,") if name=="records" else ADAPTER),
                brief=brief, visible=[["width=3\nstep=red", [["width","3",1,False],["step","red",2,False]]]],
                hidden=[[case,result]], evidence=note)


CASES = [
    fixture("records", "bad5771ce54fd643538f177aab1465e4375e2039", "x: bad\r\ny=ok",
            [[None,"x: bad\r\n",1,True],["y","ok",2,False]], "tests/test_parser.py malformed line recovery"),
    fixture("first", "bca6644d9aedbe287b792b756b3ae3d650cd0d3a", "\ufeffblue=1",
            [["blue","1",1,False]], "tests/test_parser.py initial Unicode marker",
            BRIEF.split("A # preceded")[0]+" Values contain only letters and digits. All assignments have error=false."),
]
