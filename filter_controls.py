"""Post-pilot software controls. No participant, no natural feedback, no study outcomes."""
import json

from pilot.checks import cases, oracle
from pilot.feedback import validate_review
from pilot.mutants import variants
from pilot.packages import MODULES, encode, source
from pilot_live import filter_claims
from pilot_wasi import evaluate


def run():
    """Exercise a mixed review for each known fault, plus a clean control."""
    results = {}
    for task in MODULES:
        ref = source(task, reference=True)
        inputs = cases(task, 0, 0)
        truth = [oracle(task, x) for x in inputs]
        for label, mutant in variants(task,ref).items():
            actual = evaluate(task, mutant, inputs)
            bad = next(i for i, answer in enumerate(actual) if encode(answer) != encode(truth[i]))
            good = next(i for i, answer in enumerate(actual) if encode(answer) == encode(truth[i]))
            mixed = [
                dict(claim="The reported answer is the correct output on the failing input.",
                     args=[inputs[bad]], expected=actual[bad]),
                dict(claim="The implementation violates the contract on this input.",
                     args=[inputs[bad]], expected=truth[bad]),
                dict(claim="A second input also demonstrates the problem.",
                     args=[inputs[good]], expected=truth[good]),
            ]
            validate_review(task, mixed)
            kept, reasons = filter_claims(task,mutant,mixed)
            clean, control = filter_claims(task,ref,mixed)
            if (kept != mixed[1:2] or reasons != ["unsupported","reproduced","passing"]
                    or clean or control != ["unsupported","passing","passing"]):
                raise ValueError(task+"/"+label)
            results[task+"/"+label] = dict(positive=bad+1,negative=good+1,
                                           mutant=reasons,reference=control)
    return dict(status="scripted controls only, excluded from the pilot", results=results)


if __name__ == "__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
