"""Exercise the schedule via its public CLI, without importing any agent SDK."""

import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "schedule.py"


def schedule(*args):
    return subprocess.check_output([sys.executable, str(SCRIPT), *args], text=True)


class ScheduleTests(unittest.TestCase):
    def test_reproducible_and_randomized(self):
        original = schedule("--tasks", "4", "--seed", "17")
        self.assertEqual(original, schedule("--tasks", "4", "--seed", "17"))
        first = json.loads(original)
        variants = [json.loads(schedule("--seed", str(s))) for s in range(8)]
        self.assertEqual(first["mode"], "plan_only")
        self.assertEqual(first["summary"], {
            "tasks": 4, "agent_sessions": 64, "candidate_patches": 48,
            "scoring_markers": 4, "seconds_cap_per_session": 300,
        })
        self.assertTrue(any(first["task_order"] != v["task_order"] for v in variants))
        for kind in ("draft", "review", "revision"):
            def order(plan):
                return [j["job_id"] for j in plan["jobs"]
                        if j["kind"] == kind and j["task_id"] == "pilot-001"]
            for variant in variants:
                self.assertCountEqual(order(first), order(variant))
            self.assertTrue(any(order(first) != order(v) for v in variants))

    def test_barriers_and_dependencies(self):
        plan = json.loads(schedule("--tasks", "7", "--seconds", "90"))
        jobs = plan["jobs"]
        self.assertCountEqual(plan["task_order"], [f"pilot-{n:03d}" for n in range(1, 8)])
        self.assertEqual(len(jobs), 119)
        self.assertEqual(len({j["job_id"] for j in jobs}), len(jobs))
        self.assertEqual(len({j["output"]["artifact_id"] for j in jobs}), len(jobs))
        for i, task in enumerate(plan["task_order"]):
            group = jobs[17*i:17*(i+1)]
            self.assertTrue(all(j["task_id"] == task for j in group))
            self.assertEqual([j["kind"] for j in group],
                             ["draft"] * 2 + ["review"] * 4 + ["revision"] * 10 + ["score"])
            seen = set()
            for job in group[:-1]:
                self.assertTrue(set(job["depends_on"]) <= seen)
                self.assertTrue(job["fresh_session"])
                self.assertEqual(job["seconds_cap"], 90)
                self.assertNotIn("hidden_tests", job["inputs"])
                seen.add(job["job_id"])
            marker = group[-1]
            self.assertFalse(marker["fresh_session"])
            self.assertEqual(set(marker["depends_on"]), seen)
            self.assertIn("hidden_tests", marker["inputs"])
            self.assertCountEqual(marker["inputs"]["patches"],
                                  [j["output"]["artifact_id"] for j in group if j["route"]])

    def test_review_pairing_and_frozen_inputs(self):
        jobs = json.loads(schedule("--tasks", "1"))["jobs"]
        for writer in ("codex", "claude"):
            own = [j for j in jobs if j["writer"] == writer]
            self.assertEqual(len(own), 8)
            routes = {j["route"]: j for j in own if j["route"]}
            self.assertEqual(set(routes), {"D", "R", "S", "SF", "X", "XF"})
            self.assertTrue(all(j["stack"] == writer for j in routes.values()))
            draft = routes["D"]
            self.assertFalse(draft["depends_on"])
            self.assertNotIn("feedback", routes["R"]["inputs"])
            self.assertEqual(routes["R"]["depends_on"], [draft["job_id"]])
            for job in own:
                if job != draft:
                    self.assertEqual(job["inputs"]["draft"], draft["output"]["artifact_id"])
            reviews = {j["job_id"]: j for j in own if j["kind"] == "review"}
            self.assertEqual(len(reviews), 2)
            for family in ("S", "X"):
                review = reviews[routes[family]["review_id"]]
                self.assertEqual(review["stack"] == writer, family == "S")
                self.assertEqual(review["depends_on"], [draft["job_id"]])
                for suffix, view in (("", "raw"), ("F", "filtered")):
                    revision = routes[family + suffix]
                    self.assertEqual(revision["review_id"], review["job_id"])
                    self.assertCountEqual(revision["depends_on"], [draft["job_id"], review["job_id"]])
                    self.assertEqual(revision["inputs"]["feedback"],
                                     {"source": review["output"]["artifact_id"], "view": view})

    def test_reject_nonpositive_limits(self):
        for args in (("--tasks", "0"), ("--seconds", "-3")):
            result = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
