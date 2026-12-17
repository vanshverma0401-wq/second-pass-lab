"""Executed by the restricted interpreter. No private tests or expected answers."""
import importlib
from copy import deepcopy
import json
import os
import resource
import sys
import unittest

resource.setrlimit(resource.RLIMIT_CPU, (8, 8))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
sys.path.insert(0, os.getcwd())


def check_json(value):
    if type(value) is dict:
        for key, child in value.items():
            if type(key) is not str:
                raise ValueError("non-string object key")
            check_json(child)
    elif type(value) is list:
        for child in value:
            check_json(child)
    elif type(value) not in (bool, int, str, type(None)):
        raise ValueError("non-contract result type")


def encode(value):
    check_json(value)
    return json.dumps(value, allow_nan=False, ensure_ascii=True, separators=(",", ":"))


def solve_all(modules, cases):
    for case in cases:
        # Reload the authored task modules between inputs. The interpreter is
        # shared within one batch only for these bundled development programs.
        for name in modules:
            sys.modules.pop(name, None)
        solve = importlib.import_module(modules[-1]).solve
        before = encode(case)
        result = solve(case)
        if encode(case) != before:
            raise ValueError("candidate mutated input")
        yield result


if __name__ == "__main__":
    request = json.load(sys.stdin)
    if request["visible"]:
        target = importlib.import_module(request["modules"][-1])
        original = target.solve
        public_cases = []

        def record(case):
            public_cases.append(deepcopy(case))
            before = encode(case)
            result = original(case)
            if encode(case) != before:
                raise ValueError("candidate mutated input")
            check_json(result)
            return result

        target.solve = record
        suite = unittest.defaultTestLoader.loadTestsFromName("test_visible")
        outcome = unittest.TextTestRunner(verbosity=0).run(suite)
        if not public_cases or not outcome.testsRun or outcome.skipped or not outcome.wasSuccessful():
            raise ValueError("visible suite incomplete or failing")
        print(encode({"passed": outcome.testsRun, "cases": public_cases}))
    else:
        for result in solve_all(request["modules"], request["cases"]):
            print(encode(result))
