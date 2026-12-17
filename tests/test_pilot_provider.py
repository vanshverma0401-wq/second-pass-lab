"""Offline only. No CLI lookup, account access, network, or external process."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import signal
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import pilot_provider as p


def claude_reply():
    return dict(subtype="success", is_error=False, num_turns=1, subagent_stats={"spawned": 0},
                usage=dict(input_tokens=3, output_tokens=8, server_tool_use={"web_search_requests": 0}),
                modelUsage={"claude-sonnet-5-5": {}}, total_cost_usd=0.0007, result='{"answer": 3}')


def codex_events():
    return [{"type": "thread.started", "thread_id": "private-id"}, {"type": "turn.started"},
            {"type": "item.completed", "item": {"type": "reasoning", "text": "private"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "answer"}},
            {"type": "turn.completed", "usage": {"input_tokens": 8, "output_tokens": 2}}]


def stream(events):
    return b"\n".join(json.dumps(e).encode() for e in events)


class Provider(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "out"
        self.out.mkdir(mode=0o700)
        self.stop = self.root / "STOP"
        self.binary = self.root / "placeholder"
        self.binary.touch()
        self.auth = dict(loggedIn=True, authMethod="claude.ai", subscriptionType="test-plan",
                         apiProvider="firstParty", apiKeySource=None, email="private")
        for mock in (patch.object(p, "TEMP_ROOT", self.root), patch.object(Path, "home", return_value=self.root),
                     patch.object(p, "PLAN", "test-plan"),
                     patch.object(p.shutil, "which", return_value=str(self.binary))):
            mock.start()
            self.addCleanup(mock.stop)

    def session(self, stack="claude", run=None, version=None):
        if stack == "codex":
            version = version or b"codex-cli 0.177.4"
            auth = p._Run("done", stderr=b"Logged in using ChatGPT\n")
            run = run or p._Run("done", stream(codex_events()))
        else:
            version = version or b"2.1.347 (Claude Code)"
            auth = p._Run("done", json.dumps(self.auth).encode())
            run = run or p._Run("done", json.dumps(claude_reply()).encode(), b"private", 115)
        with patch.object(p, "_execute", side_effect=[p._Run("done", version), auth, run]) as call:
            result = p.run_provider(stack, "prompt", "system", self.out, self.binary, self.stop)
        self.calls = [c.args for c in call.call_args_list]
        self.assertNotIn("private", json.dumps(result))
        return result

    def test_claude(self):
        result = self.session()
        self.assertEqual((result["status"], result["elapsed_ms"], result["api_equivalent_usd"]),
                         ("done", 115, 0.0007))
        self.assertEqual(result["usage"], {"input_tokens": 3, "output_tokens": 8})
        self.assertEqual((self.out / "stderr.txt").read_bytes(), b"private")
        self.assertEqual((self.out / "response.json").stat().st_mode & 0o777, 0o400)
        cmd, env, cwd, stop, prompt, cap = self.calls[2]
        self.assertEqual((prompt, cap, stop), (b"prompt", 300, self.stop))
        self.assertEqual(env["CLAUDE_CODE_MAX_OUTPUT_TOKENS"], "8192")
        self.assertNotIn("ANTHROPIC_API_KEY", env)
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "")
        self.assertFalse(cwd.exists())

    def test_codex(self):
        result = self.session("codex")
        self.assertEqual((result["text"], result["model"]), ("answer", "gpt-6.2-sol"))
        self.assertNotIn("--strict-config", self.calls[1][0])
        cmd, env, *_ = self.calls[2]
        for arg in ("--strict-config", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                    'model_reasoning_effort="low"', "read-only", 'web_search="disabled"'):
            self.assertIn(arg, cmd)
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertFalse(Path(env["CODEX_HOME"]).exists())

    def test_stop_version_and_account(self):
        self.stop.touch()
        self.assertEqual(self.session()["status"], "stopped")
        self.assertFalse(self.calls)
        self.stop.unlink()
        self.assertEqual(self.session(version=b"unrecognized")["reason"], "version")
        self.assertEqual(len(self.calls), 1)
        for key, bad in [("loggedIn", 1), ("subscriptionType", "other"),
                         ("apiProvider", "other"), ("apiKeySource", "env"), ("authMethod", "other")]:
            with patch.dict(self.auth, {key: bad}):
                self.assertEqual(self.session()["status"], "unavailable")
                self.assertEqual(len(self.calls), 2)
        self.assertFalse(list(self.out.iterdir()))

    def test_partial_timeout_recorded_without_retry(self):
        result = self.session(run=p._Run("timeout", b"partial", b"", 300000))
        self.assertEqual((result["status"], result["text"]), ("timeout", None))
        self.assertEqual((self.out / "response.json").read_bytes(), b"partial")
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(self.session()["reason"], "configuration")
        self.assertFalse(self.calls)

    def test_reject_invalid_sessions(self):
        for extra in [dict(is_error=True), dict(num_turns=2), dict(subagent_stats={"spawned": 1}),
                      dict(usage={"server_tool_use": {"web_search_requests": 1}}),
                      dict(modelUsage={"other": {}}), dict(result="é" * 32769)]:
            with self.assertRaises(ValueError):
                p._parse("claude", json.dumps({**claude_reply(), **extra}).encode())
        events = codex_events()
        for event in [events[3], events[1], {"type": "error"},
                      {"type": "item.started", "item": {"type": "command_execution"}}]:
            with self.assertRaises(ValueError):
                p._parse("codex", stream(events[:-1] + [event, events[-1]]))
        events[-1].pop("usage")
        self.assertIsNone(p._parse("codex", stream(events))["usage"])

    def test_pipe_capture_and_truncation(self):
        # Exercise the real selector with local pipe pairs and a simulated process.
        for limit in (5, 6):
            with ExitStack() as stack:
                def pipe():
                    read, write = os.pipe()
                    return (stack.enter_context(os.fdopen(read, "rb", buffering=0)),
                            stack.enter_context(os.fdopen(write, "wb", buffering=0)))

                proc = MagicMock(pid=12345, returncode=None)
                source, proc.stdin = pipe()
                proc.stdout, output = pipe()
                proc.stderr, error = pipe()
                output.write(b"answer")
                output.close()
                error.close()

                def complete():
                    proc.returncode = 0
                    return 0

                proc.poll.side_effect = complete
                stack.enter_context(patch.object(p, "STDOUT_LIMIT", limit))
                popen = stack.enter_context(patch.object(p.subprocess, "Popen"))
                popen.return_value.__enter__.return_value = proc
                kill = stack.enter_context(patch.object(p.os, "killpg"))
                run = p._execute(["fake"], {}, self.root, self.stop, b"input", seconds=1)
                self.assertEqual(run.stdout, b"answer"[:limit])
                if limit == 5:
                    self.assertEqual(run.reason, "output_limit")
                    kill.assert_called_once_with(proc.pid, signal.SIGKILL)
                else:
                    self.assertEqual(run.reason, "done")
                    self.assertEqual(source.read(), b"input")
                    kill.assert_not_called()

    def test_deadline_and_stop_kill_entire_group(self):
        for reason in ("timeout", "stopped"):
            proc = MagicMock(pid=12345, returncode=None)
            with patch.object(p.subprocess, "Popen") as popen, patch.object(p.os, "killpg") as kill, \
                    patch.object(p.time, "monotonic", side_effect=[0, 301, 301]), \
                    patch.object(p.os.path, "lexists", side_effect=[False, reason == "stopped"]), \
                    patch.object(p.selectors, "DefaultSelector"):
                popen.return_value.__enter__.return_value = proc
                run = p._execute(["fake"], {}, self.root, self.stop, seconds=300)
                self.assertEqual(run.reason, reason)
                self.assertTrue(popen.call_args.kwargs["start_new_session"])
                kill.assert_called_once_with(proc.pid, signal.SIGKILL)
                proc.wait.assert_called_once()
