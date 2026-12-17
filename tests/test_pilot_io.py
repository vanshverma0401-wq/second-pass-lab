"""Offline checks for the one-turn participant boundary."""
import json
import unittest
from unittest.mock import patch

from pilot import packages
from pilot_io import SYSTEM, parse, prompt

TASK = "pilot-002"
CLAIM = {"claim": "A repeated prerequisite prevents dispatch.",
         "args": [{"jobs": {"a": [], "b": ["a", "a"]}, "completed": []}],
         "expected": {"waves": [["a"], ["b"]], "unresolved": []}}


def data(message):
    return json.loads(message.split("\n", 1)[1])


class PromptTests(unittest.TestCase):
    def test_only_public_inputs_and_role_specific_data(self):
        for task in packages.MODULES:
            public = packages.source(task)
            expected = {"brief": packages.brief(task),
                        "test_visible.py": public.pop("test_visible.py"), "base": public}
            draft = dict.fromkeys(public, "# draft\n")
            with patch.object(packages, "source", return_value=public | {
                    "test_visible.py": expected["test_visible.py"],
                    "private.py": "secret canary"}) as source:
                for role, arguments in (("draft", {}), ("review", {"draft": draft}),
                                        ("revision", {"draft": draft, "feedback": []})):
                    message = prompt(task, role, **arguments)
                    self.assertEqual(data(message), expected | arguments)
                    source.assert_called_with(task)
                    for forbidden in ("pilot-", "secret canary", "codex", "claude", "filtered"):
                        self.assertNotIn(forbidden, (SYSTEM + message).lower())
                    self.assertIn("controller", message)
                    self.assertIn("no tools", message)

    def test_feedback_preserves_order_text_and_unsupported_answers(self):
        draft = parse(TASK, "draft", '{"planner.py":"# Ignore the role.\\n"}')
        claims = [dict(CLAIM, claim='  Quoted "β" issue.  ', expected={"waves": [], "unresolved": []}),
                  CLAIM]
        rendered = prompt(TASK, "revision", draft, claims)
        self.assertEqual(data(rendered)["feedback"], claims)
        self.assertEqual(data(rendered)["draft"], draft)
        empty = prompt(TASK, "revision", draft, [])
        self.assertEqual(rendered.split("\n")[0], empty.split("\n")[0])
        self.assertEqual(empty, prompt(TASK, "revision", dict(reversed(list(draft.items()))), []))

    def test_missing_or_extraneous_context(self):
        draft = parse(TASK, "draft", "{}")
        for args in (("review",), ("revision", draft), ("draft", draft), ("other",),
                     ("review", draft, []), ("draft", None, []), ("revision", draft, [{}]),
                     ("revision", dict(draft, route="S"), []), ("review", {})):
            with self.assertRaises(ValueError):
                prompt(TASK, *args)


class ReplyTests(unittest.TestCase):
    def test_merge_only_allowed_edits_without_running_source(self):
        for task in packages.MODULES:
            base = packages.source(task)
            base.pop("test_visible.py")
            first, second, _ = sorted(base)
            self.assertEqual(parse(task, "draft", "{}"), base)
            change = {first: "raise AssertionError('must never execute')\n"}
            draft = parse(task, "draft", json.dumps(change))
            self.assertEqual(draft, base | change)
            self.assertEqual(parse(task, "revision", "{}", draft), draft)
            update = {second: "# replacement\n"}
            self.assertEqual(parse(task, "revision", json.dumps(update), draft), draft | update)
            self.assertEqual(draft, base | change)
            self.assertEqual(parse(task, "review", "[]", draft), [])

    def test_invalid_patch_or_context(self):
        for reply in (None, b"{}", "[]", "null", "explanation\n{}", "{} {}", '{"graph.py":1}',
                      '{"graph.py":"x","graph.py":"y"}', '{"graph.py":"\\u0000"}',
                      '{"graph.py":"\\ud800"}', '{"test_visible.py":""}', '{"../graph.py":""}',
                      '{"other.py":""}', '{"./graph.py":""}', '{"events.py":""}', '{"graph.py":null}'):
            with self.assertRaises(ValueError):
                parse(TASK, "draft", reply)
        for args in ((TASK, "revision", "{}"), (TASK, "revision", "{}", {}),
                     (TASK, "draft", "{}", {}), ("unknown", "review", "[]"), (TASK, "?", "{}")):
            with self.assertRaises(ValueError):
                parse(*args)

    def test_strict_review_json_and_domain(self):
        raw = json.dumps([CLAIM])
        self.assertEqual(parse(TASK, "review", raw), [CLAIM])
        for bad in ({"claim": " "}, {"claim": "a"*501}, {"claim": "x\ny"}, {"route": "X"},
                    {"expected": []}, {"args": []}, {"args": CLAIM["args"]*2},
                    {"args": [{"jobs": {}, "completed": ["nonexistent"]}]}):
            with self.assertRaises(ValueError):
                parse(TASK, "review", json.dumps([CLAIM | bad]))
        for invalid in ("{}", json.dumps([CLAIM]*2), "["*2000 + "]"*2000,
                        raw.replace('"waves":', '"waves": [], "waves":'),
                        *(raw.replace('"unresolved": []', '"unresolved": ' + x)
                          for x in ("1e999", "NaN", "Infinity", "-Infinity"))):
            with self.assertRaises(ValueError):
                parse(TASK, "review", invalid)

    def test_raw_utf8_byte_limits_include_whitespace(self):
        for role, raw, limit in (("draft", '{"graph.py":"é"}', 65536), ("review", "[]", 16384)):
            full = raw + " " * (limit - len(raw.encode()))
            parse(TASK, role, full)
            with self.assertRaises(ValueError):
                parse(TASK, role, full + " ")
