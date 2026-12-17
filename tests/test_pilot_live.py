from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import pilot_live as live
from run_store import open_run


def gate():
    return dict(utcSeconds=time.time(), used=54, remaining=46, permitted=True, creditsUnchanged=True)


class PilotTests(unittest.TestCase):
    def test_refuse_stale_low_or_unknown_usage(self):
        live.check_budget(gate())
        for change in (dict(used=55, remaining=45), dict(utcSeconds=0), dict(creditsUnchanged=False),
                       dict(used=99, remaining=1), dict(permitted=False), dict(remaining=100)):
            with self.assertRaises(ValueError):
                live.check_budget(gate() | change)

    def test_claim_routing(self):
        case = {"jobs": {"a": []}, "completed":[]}
        item = dict(args=[case], expected={"waves":[["a"]], "unresolved":[]}, claim="A job is ready.")
        review = [dict(item, expected={}), item]
        with patch.object(live.pilot_wasi, "evaluate", return_value=[{}]) as run:
            self.assertEqual(live.filter_claims("pilot-002", {}, review), ([item], ["unsupported","reproduced"]))
            self.assertEqual(run.call_count, 2)
        with patch.object(live.pilot_wasi, "evaluate", side_effect=[[{}], [item["expected"]]]):
            self.assertEqual(live.filter_claims("pilot-002", {}, [item]), ([], ["unstable"]))

    def test_failure_blocks_only_dependents(self):
        plan = live.build_schedule()["jobs"]
        self.assertEqual(live.compose(plan[2], {plan[0]["job_id"]: {"state":"invalid"}}), (None,None,None))

    def test_full_scripted_plan_and_resume(self):
        plan = live.build_schedule()
        def fake(stack, prompt, *args):
            text = "[]" if prompt.startswith("Review ") else "{}"
            return dict(status="done", text=text, reason="completed", usage=None, elapsed_ms=10)
        with TemporaryDirectory() as tmp, chdir(tmp), patch.object(live.pilot_provider, "run_provider", side_effect=fake) as provider, \
                patch.object(live, "score", return_value=dict(outcome="fail")) as score, \
                patch.object(live.shutil, "which", return_value="exe"):
            binary = Path("exe")
            binary.write_bytes(b"fake")
            config = {"plan":plan}
            with patch.dict(live.BINARIES, dict.fromkeys(live.BINARIES, live.sha(b"fake"))):
                with open_run("run-fake",config,False) as (store, history):
                    data = {}
                    for pos, job in enumerate(plan["jobs"]):
                        data[job["job_id"]] = live.dispatch(store,job,pos,data,gate(),binary)
                with open_run("run-fake",config,True) as (store, history):
                    self.assertEqual(data, live.load_records(store,history))
                    rows = [r for d in data.values() if d["kind"]=="score" for r in d["scoring"]["rows"]]
                    live.analyze.validate(plan,rows)
                    self.assertEqual(len(rows),48)
            self.assertEqual(provider.call_count,64)
            self.assertEqual(score.call_count,4)
