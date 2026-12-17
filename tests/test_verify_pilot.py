"""Inert, synthetic receipts only. No run lock, model, scorer or guest."""
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import analyze
import pilot_live as live
from pilot.packages import public_bundle, sha
from run_store import Store, canonical, freeze
from schedule import build_schedule
import verify_pilot as audit


def stamp(second):
    return datetime.fromtimestamp(second, tz=timezone.utc).isoformat()


def envelope(stack, session, answer):
    tokens = {"input_tokens": 10, "output_tokens": 5}
    if stack == "codex":
        events = [dict(type="thread.started", thread_id=session), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(type="agent_message", text=answer)),
                  dict(type="turn.completed", usage=tokens)]
        return b"\n".join(map(canonical, events))
    return canonical(dict(session_id=session, result=answer, subtype="success", is_error=False,
                          usage=dict(tokens, server_tool_use={}), subagent_stats={"spawned": 0},
                          num_turns=1, modelUsage={audit.provider.MODELS["claude"]: {}}))


def make_scores(records):
    rows = analyze.blank({"task_order": ["pilot-001"]})
    details = {}
    for row in rows:
        prefix = "pilot-001/" + row["writer"] + "/"
        arm = row["arm"]
        row["draft_sha256"] = live.paired_digest(records[prefix + "D"])
        if arm not in ("D", "R"):
            row["review_sha256"] = live.paired_digest(records[prefix + "review-" + arm[0]])
        state = records[prefix + arm]["state"]
        if state != "done":
            detail = dict(outcome=state)
        else:
            totals = dict(visible=6, regression=16, private=12287)
            detail = dict(visible=True, regression=True, private=True, outcome="pass",
                          totals=totals, checked=totals.copy(), mismatches=dict.fromkeys(totals, 0))
        details[prefix + arm] = detail
        row["outcome"] = detail["outcome"]
    return dict(rows=rows, details=details, distinct_patches=1)


class AuditTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "inputs").mkdir()
        self.store = Store(root, None)
        self.config = dict(plan=build_schedule(tasks=1), sources={"fake": "frozen"},
                           qualification=live.REPORT_SHA256)
        freeze(root / "snapshot.json", canonical(self.config))
        snapshot = patch.object(live, "snapshot", return_value=self.config)
        snapshot.start()
        self.addCleanup(snapshot.stop)
        self.records = {}
        for position, job in enumerate(self.config["plan"]["jobs"]):
            time = 100 + 20 * position
            role, key, stack = job["kind"], job["job_id"], job["stack"]
            record = dict(job_id=key, kind=role, position=position, stack=stack, state="done",
                          reason="completed", usage=None, billed_usd=None, elapsed_ms=0,
                          started=stamp(time), finished=stamp(time+10))
            inputs = {k: live.fingerprint(self.records[k]) for k in job["depends_on"]}
            inputs["public"] = live.fingerprint(public_bundle("pilot-001"))
            if role == "score":
                record.update(cpu_ms=1, scoring=make_scores(self.records))
                inputs["qualification"] = live.REPORT_SHA256
            else:
                message, draft, feedback = live.compose(job, self.records)
                if message is None:
                    record.update(state="blocked", reason="upstream")
                else:
                    inputs["prompt"] = self.store.put("inputs", message.encode())
                    inputs["system"] = sha(audit.pilot_io.SYSTEM.encode())
                    record["prompt_sha256"] = inputs["prompt"]
                    if feedback is not None:
                        record.update(delivered_count=len(feedback),
                                      delivered_sha256=live.fingerprint(feedback))
                    self.capture(record, draft, time)
            limits = dict(seconds=job["seconds_cap"], maximum_extra_usd=0, minimum_remaining=45)
            record["request"] = dict(id=key, task="pilot-001", role=role,
                                     input_digests=inputs, limits=limits)
            self.records[key] = json.loads(canonical(record))
        self.first = next(iter(self.records.values()))
        self.scoring = self.records["pilot-001/score"]["scoring"]

    def capture(self, record, draft, time):
        pos, stack, role = record["position"], record["stack"], record["kind"]
        folder = self.store.root / f"slot-{pos:03d}"
        folder.mkdir(mode=0o700)
        samples = [dict(utcSeconds=time+i, used=20, remaining=80, creditsUnchanged=True, permitted=True)
                   for i in (0, 5, 10)]
        freeze(self.store.root / f"usage-{pos:03d}.json", canonical(samples))
        text = "{}"
        if role == "review":
            example = dict(args=[dict(sources=[], start=0, end=1)], expected=[], claim="One.")
            items = [example, dict(example, claim="Two.")]
            text = canonical(items).decode()
            record.update(filtered=items[1:], decisions=["passing", "reproduced"], cpu_ms=0,
                          filtered_sha256=live.fingerprint(items[1:]), value=items)
        elif role == "draft" and stack == "claude":
            text = "bad schema"
            record.update(state="invalid", reason="schema")
        else:
            value = audit.pilot_io.parse("pilot-001", role, text, draft)
            record.update(value=value, candidate_sha256=live.fingerprint(value))
        raw = envelope(stack, f"private-id-{pos}", text)
        freeze(folder / "response.json", raw)
        freeze(folder / "stderr.txt", b"")
        record.update(folder=folder.name, gate=samples[0], command_start=stamp(time+1),
                      command_end=stamp(time+9), elapsed_ms=7500,
                      raw={"response.json": sha(raw), "stderr.txt": sha(b"")},
                      model=audit.provider.MODELS[stack], version=audit.provider.VERSIONS[stack],
                      reply_sha256=sha(text.encode()), usage={"input_tokens": 10, "output_tokens": 5},
                      api_equivalent_usd=None)

    def verify(self):
        return audit.verify(self.store, self.records, self.config)

    def test_complete_and_partial_aggregate_only(self):
        result = self.verify()
        self.assertTrue(result["complete"])
        self.assertEqual(result["unique_sessions"], 9)
        self.assertEqual(result["outcomes"], {"invalid": 1, "blocked": 5, "pass": 6})
        self.assertEqual(result["commands_with_full_sample_second_inside"], 9)
        for secret in ("private-id", "bad schema", "Two.", "pilot-001"):
            self.assertNotIn(secret, json.dumps(result))
        self.records.pop("pilot-001/score")
        self.assertFalse(self.verify()["complete"])

    def test_configuration_and_dependency_links(self):
        with patch.object(live, "snapshot", return_value={}):
            with self.assertRaisesRegex(ValueError, "configuration"):
                self.verify()
        self.records["pilot-001/score"]["request"]["input_digests"].pop("pilot-001/codex/D")
        with self.assertRaisesRegex(ValueError, "request mismatch"):
            self.verify()

    def test_claim_routing_and_blocked_paths(self):
        blocked = self.records["pilot-001/claude/X"]
        blocked["command_end"] = blocked["finished"]
        with self.assertRaisesRegex(ValueError, "blocked"):
            self.verify()
        del blocked["command_end"]
        self.records["pilot-001/codex/XF"]["delivered_count"] = 2
        with self.assertRaisesRegex(ValueError, "feedback"):
            self.verify()

    def test_changed_review_subset(self):
        self.records["pilot-001/codex/review-S"]["decisions"].reverse()
        with self.assertRaisesRegex(ValueError, "filtered"):
            self.verify()

    def test_disallow_falsely_declared_invalid_schema(self):
        record = self.records["pilot-001/claude/D"]
        raw = envelope("claude", "other", "{}")
        original = audit.read_private
        record["raw"]["response.json"] = sha(raw)
        record["reply_sha256"] = sha(b"{}")
        def modified(path):
            if path == self.store.root / record["folder"] / "response.json":
                return raw
            return original(path)
        with patch.object(audit, "read_private", side_effect=modified):
            with self.assertRaisesRegex(ValueError, "parsed result"):
                self.verify()

    def test_session_reuse_and_capture_integrity(self):
        with self.assertRaisesRegex(ValueError, "repeated"):
            audit._response(self.store.root, self.first, {"private-id-0"})
        for change in (dict(elapsed_ms=300001), dict(usage={}), dict(prompt_sha256="0"*64),
                       dict(raw={}), dict(model="different")):
            with patch.dict(self.first, change), self.assertRaises(ValueError):
                self.verify()

    def test_monitoring_floor_credits_and_order(self):
        path = self.store.root / "usage-000.json"
        for change in (dict(used=55, remaining=45), dict(creditsUnchanged=False),
                       dict(utcSeconds=200), dict(utcSeconds=1.5), dict(permitted=False)):
            samples = json.loads(audit.read_private(path))
            samples[1].update(change)
            with patch.object(audit, "read_private", return_value=canonical(samples)):
                with self.assertRaises(ValueError):
                    audit._monitor(self.store.root, self.first, 101, 109)

    def test_missing_and_late_poll_evidence(self):
        samples = json.loads(audit.read_private(self.store.root / "usage-000.json"))
        with patch.object(audit, "read_private", return_value=canonical(samples[:1] + samples[-1:])):
            with self.assertRaisesRegex(ValueError, "missing"):
                audit._monitor(self.store.root, self.first, 101, 109)
        with patch.object(audit, "read_private", return_value=canonical(samples)):
            with self.assertRaisesRegex(ValueError, "pre/post"):
                audit._monitor(self.store.root, self.first, 101, 112)
            evidence = audit._monitor(self.store.root, self.first, 101, 104.5)
            self.assertTrue(evidence["after"])
            self.assertFalse(evidence["inside"])

    def test_overlap_and_scoring_barrier(self):
        self.records["pilot-001/score"]["started"] = self.first["started"]
        with self.assertRaisesRegex(ValueError, "overlapping"):
            self.verify()

    def test_reject_consistently_changed_pair_or_outcome(self):
        selected = [r for r in self.scoring["rows"] if r["writer"] == "codex" and r["arm"] in ("X", "XF")]
        for row in selected:
            row["review_sha256"] = "f"*64
        with self.assertRaisesRegex(ValueError, "locked"):
            self.verify()
        for row in selected:
            row["review_sha256"] = self.records["pilot-001/codex/review-X"]["reply_sha256"]
        self.scoring["details"]["pilot-001/codex/D"]["mismatches"]["visible"] = 1
        with self.assertRaisesRegex(ValueError, "suite flag"):
            self.verify()
