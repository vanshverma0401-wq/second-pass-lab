"""One externally supervised text session. The caller owns authorization and usage gates."""
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import selectors
import shutil
import signal
import subprocess
import tempfile
import time

from run_store import freeze

TIME_LIMIT = 300
STDOUT_LIMIT = 2 * 1024 * 1024
STDERR_LIMIT = TEXT_LIMIT = 64 * 1024
TEMP_ROOT = "/private/tmp"
VERSIONS = {"codex": "0.177.4", "claude": "2.1.347"}
MODELS = {"codex": "gpt-6.2-sol", "claude": "claude-sonnet-5-5"}
PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
# Public edition: the subscription plan the adapter requires is a local setting, not part of the code.
PLAN = os.environ.get("SPL_CLAUDE_PLAN")
CODEX_PROFILE = """(version 1)
(allow default)
(deny file-read* file-write* (subpath "/Users"))
(allow file-read-metadata (literal "/Users") (literal (param "HOME")) (literal (param "CODEXHOME")))
(allow file-read* (literal (param "CODEXAUTH")))
(deny process-exec (require-not (literal (param "BIN"))))
"""
DISABLE = """shell_tool shell_snapshot apps plugins hooks memories multi_agent
image_generation browser_use in_app_browser browser_use_external view_image
skill_mcp_dependency_install""".split()


@dataclass
class _Run:
    reason: str
    stdout: bytes = b""
    stderr: bytes = b""
    elapsed_ms: int = 0


def _execute(command, env, cwd, stop_file, data=b"", seconds=10):
    """Bound both pipe directions and the wait after EOF. Never retry a process."""
    if os.path.lexists(stop_file):
        return _Run("stopped")
    lease = stop_file.with_name("supervisor.lease")
    supervised = lease.exists()
    start = time.monotonic()
    deadline = start + seconds
    out, err = bytearray(), bytearray()
    pending = memoryview(data)
    reason = "exit"
    with subprocess.Popen(command, env=env, cwd=cwd, start_new_session=True,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, close_fds=True) as proc:
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout, selectors.EVENT_READ, (out, STDOUT_LIMIT))
                sel.register(proc.stderr, selectors.EVENT_READ, (err, STDERR_LIMIT))
                if pending:
                    os.set_blocking(proc.stdin.fileno(), False)
                    sel.register(proc.stdin, selectors.EVENT_WRITE)
                else:
                    proc.stdin.close()
                while True:
                    remaining = deadline - time.monotonic()
                    if (os.path.lexists(stop_file) or (supervised and
                            (not lease.is_file() or not -3 <= time.time() - lease.stat().st_mtime <= 25))):
                        reason = "stopped"
                        break
                    if remaining <= 0:
                        reason = "timeout"
                        break
                    if not sel.get_map() and proc.poll() is not None:
                        reason = "done" if proc.returncode == 0 else "exit"
                        break
                    for key, _ in sel.select(min(0.1, remaining)):
                        if key.fileobj is proc.stdin:
                            try:
                                pending = pending[os.write(key.fd, pending[:8192]):]
                            except BlockingIOError:
                                continue
                            if not pending:
                                sel.unregister(key.fd)
                                proc.stdin.close()
                            continue
                        buf, limit = key.data
                        part = os.read(key.fd, min(8192, limit + 1 - len(buf)))
                        if not part:
                            sel.unregister(key.fd)
                        elif len(buf) + len(part) > limit:
                            buf.extend(part[:limit - len(buf)])
                            raise OverflowError
                        else:
                            buf.extend(part)
        except OverflowError:
            reason = "output_limit"
        except OSError:
            reason = "pipe_error"
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
    return _Run(reason, bytes(out), bytes(err), round(1000 * (time.monotonic() - start)))


def _commands(stack, folder, system, claude_bin):
    env = dict(PATH=PATH, LANG="en_US.UTF-8")
    home = Path.home()
    if stack == "claude":
        flags = [str(claude_bin.resolve(strict=True)), "--safe-mode", "--restricted",
                 "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
                 "--no-chrome", "--tools", "", "--permission-mode", "dontAsk"]
        env.update(HOME=str(home), DISABLE_AUTOUPDATER="1",
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_DISABLE_CLAUDE_MDS="1",
                   CLAUDE_CODE_MAX_OUTPUT_TOKENS="8192", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")
        command = flags + ["-p", "--no-session-persistence", "--prompt-suggestions", "false",
                           "--model", "sonnet", "--effort", "low", "--output-format", "json",
                           "--system-prompt", system]
        return env, flags + ["--version"], flags + ["auth", "status", "--json"], command

    binary = shutil.which("codex")
    if not binary:
        raise FileNotFoundError
    binary = str(Path(binary).resolve(strict=True))
    isolated = folder / "env"
    cfg = isolated / ".codex"
    cfg.mkdir(mode=0o700, parents=True)
    (isolated / "tmp").mkdir(mode=0o700)
    auth = home / ".codex" / "auth.json"
    (cfg / "auth.json").symlink_to(auth)
    instruction = isolated / "instructions.txt"
    instruction.write_text(system, encoding="utf-8")
    env.update(HOME=str(isolated), CODEX_HOME=str(cfg), TMPDIR=str(isolated / "tmp"), TERM="dumb")
    base = ["/usr/bin/sandbox-exec", f"-DHOME={home}", f"-DCODEXHOME={auth.parent}",
            f"-DCODEXAUTH={auth}", f"-DBIN={binary}", "-p", CODEX_PROFILE, binary]
    flags = base + ["--no-daemon", "--ask-for-approval", "never", "--sandbox", "read-only"]
    for name in DISABLE:
        flags.extend(["--disable", name])
    for setting in ('forced_login_method="chatgpt"', 'web_search="disabled"', 'project_doc_max_bytes=0',
                    'model_reasoning_effort="low"', 'model_provider="openai"', 'model="gpt-6.2-sol"',
                    'history.persistence="none"', 'analytics.enabled=false', 'feedback.enabled=false',
                    'check_for_update_on_startup=false'):
        flags.extend(["-c", setting])
    command = flags + ["--strict-config", "-c", "model_instructions_file=" + json.dumps(str(instruction)),
                       "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
                       "--skip-git-repo-check", "--color", "never", "--json", "-"]
    return env, base + ["--version"], flags + ["login", "status"], command


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def _json(data):
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique)


def _authorized(stack, check):
    if stack == "codex":
        return b"Logged in using ChatGPT" in (check.stdout + b"\n" + check.stderr).splitlines()
    status = _json(check.stdout)
    return (status["loggedIn"] is True and status["authMethod"] == "claude.ai"
            and PLAN is not None and status["subscriptionType"] == PLAN and status["apiProvider"] == "firstParty"
            and status.get("apiKeySource") is None)


def _parse(stack, stdout):
    cost = None
    if stack == "codex":
        events = [_json(line) for line in stdout.splitlines() if line.strip()]
        if events and events[0]["type"] == "thread.started":
            events = events[1:]
        if not events or events[0]["type"] != "turn.started" or events[-1]["type"] != "turn.completed":
            raise ValueError
        answers = []
        for event in events[1:-1]:
            if (event["type"] not in ("item.started", "item.updated", "item.completed")
                    or event["item"]["type"] not in ("reasoning", "agent_message")):
                raise ValueError
            if event["type"] == "item.completed" and event["item"]["type"] == "agent_message":
                answers.append(event["item"]["text"])
        answer, = answers
        raw = events[-1].get("usage")
        fields = ("cached_input_tokens", "cache_write_input_tokens", "reasoning_output_tokens")
    else:
        reply = _json(stdout)
        raw = reply["usage"]
        spawned = reply["subagent_stats"]["spawned"]
        tool_counts = raw["server_tool_use"].values()
        if (reply["is_error"] is not False or reply["subtype"] != "success"
                or type(reply["num_turns"]) is not int or reply["num_turns"] != 1
                or type(spawned) is not int or spawned != 0 or raw.get("fallback_credit") is not None
                or any(type(n) is not int or n != 0 for n in tool_counts)
                or list(reply["modelUsage"].keys()) != [MODELS["claude"]]):
            raise ValueError
        answer = reply["result"]
        cost = reply.get("total_cost_usd")
        if cost is not None and (type(cost) not in (float, int) or not math.isfinite(cost) or cost < 0):
            raise ValueError
        fields = ("cache_read_input_tokens", "cache_creation_input_tokens")
    if type(answer) is not str or not answer.strip() or len(answer.encode()) > TEXT_LIMIT:
        raise ValueError
    usage = {}
    if raw is not None:
        for key in ("input_tokens", "output_tokens", *fields):
            value = raw.get(key)
            if value is not None:
                if type(value) is not int or value < 0:
                    raise ValueError
                usage[key] = value
    return dict(text=answer, usage=usage or None, api_equivalent_usd=cost)


def run_provider(stack, prompt, system, output_dir, claude_bin, stop_file):
    """Run one session after local checks. Account data never enters the receipt or logs."""
    result = dict(status="unavailable", reason="preflight", text=None, usage=None, model=MODELS.get(stack),
                  version=None, elapsed_ms=0, api_equivalent_usd=None)
    try:
        if os.path.lexists(stop_file):
            return dict(result, status="stopped", reason="stopped")
        if (stack not in VERSIONS or output_dir.is_symlink() or output_dir.stat().st_mode & 0o077
                or any(output_dir.iterdir())):
            return dict(result, reason="configuration")
        with tempfile.TemporaryDirectory(dir=TEMP_ROOT, prefix="spl-text-") as temp:
            folder = Path(temp)
            cwd = folder / "prompt"
            cwd.mkdir(mode=0o700)
            env, version_cmd, auth_cmd, command = _commands(stack, folder, system, claude_bin)
            version = _execute(version_cmd, env, cwd, stop_file)
            if version.reason == "stopped":
                return dict(result, status="stopped", reason="stopped")
            expected = VERSIONS[stack]
            banner = f"codex-cli {expected}" if stack == "codex" else f"{expected} (Claude Code)"
            if version.reason != "done" or version.stdout.strip() != banner.encode():
                return dict(result, reason="version")
            result["version"] = expected
            check = _execute(auth_cmd, env, cwd, stop_file)
            if check.reason == "stopped":
                return dict(result, status="stopped", reason="stopped")
            if check.reason != "done" or not _authorized(stack, check) or any(cwd.iterdir()):
                return dict(result, reason="account")
            del check
            run = _execute(command, env, cwd, stop_file, prompt.encode(), TIME_LIMIT)
            result.update(status="invalid", elapsed_ms=run.elapsed_ms, reason="capture")
            freeze(output_dir / "response.json", run.stdout)
            freeze(output_dir / "stderr.txt", run.stderr)
            if run.reason in ("stopped", "timeout"):
                return dict(result, status=run.reason, reason=run.reason)
            if run.reason != "done":
                return dict(result, reason=run.reason)
            if any(cwd.iterdir()):
                return dict(result, reason="workspace_changed")
            result["reason"] = "response"
            parsed = _parse(stack, run.stdout)
        return dict(result, status="done", reason="completed", **parsed)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        return result
