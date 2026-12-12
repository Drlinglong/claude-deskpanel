"""Run from the panel root with python -B -m unittest discover -s agents."""

from datetime import date
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

from collect.agents import AgentWatcher, _claude_usage, _codex_usage


ROOT = Path(__file__).resolve().parent


class HookScriptsTest(unittest.TestCase):
    def test_temporary_home(self):
        home = ROOT / f".test-home-{uuid4().hex}"
        home.mkdir()
        self.addCleanup(self.cleanup_home, home)
        codex_home = home / "custom-codex"
        env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(codex_home))
        env["PYTHONIOENCODING"] = "utf-8"
        paths = (home / ".claude" / "settings.json", codex_home / "hooks.json")
        existing = {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo existing"}]}
        baseline = {"keep": "中文", "hooks": {"PreToolUse": [existing]}}
        original = (json.dumps(baseline, ensure_ascii=False, indent=4) + "\n").encode()
        for path in paths:
            path.parent.mkdir()
            path.write_bytes(original)

        def script(action, *args):
            return subprocess.run(
                [sys.executable, "-B", str(ROOT / f"{action}-hooks.py"), *args],
                env=env, check=True, capture_output=True, encoding="utf-8",
            ).stdout

        dry = script("install", "--dry-run")
        self.assertEqual(dry.count("+++ "), 2)
        self.assertIn("#turzx-panel", dry)
        self.assertEqual([p.read_bytes() for p in paths], [original, original])
        self.assertEqual(list(home.rglob("*.bak-turzx-*")), [])

        script("install")
        installed = [path.read_bytes() for path in paths]
        for agent, path, raw in zip(("claude", "codex"), paths, installed):
            data = json.loads(raw)
            self.assertEqual(data["keep"], "中文")
            self.assertEqual(data["hooks"]["PreToolUse"][0], existing)
            self.assertEqual("Notification" in data["hooks"], agent == "claude")
            backup, = path.parent.glob("*.bak-turzx-*")
            self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(script("install", "--dry-run").count("(no changes)"), 2)
        script("install")
        self.assertEqual([path.read_bytes() for path in paths], installed)

        merged = json.loads(installed[0])
        sibling = {"type": "command", "command": "echo sibling"}
        merged["hooks"]["PreToolUse"][-1]["hooks"].append(sibling)
        paths[0].write_text(json.dumps(merged), encoding="utf-8")
        mixed = paths[0].read_bytes()
        self.assertIn("echo sibling", script("uninstall", "--dry-run"))
        self.assertEqual([path.read_bytes() for path in paths], [mixed, installed[1]])

        script("uninstall")
        self.assertEqual(json.loads(paths[1].read_bytes()), baseline)
        baseline["hooks"]["PreToolUse"].append({"hooks": [sibling]})
        self.assertEqual(json.loads(paths[0].read_bytes()), baseline)
        for path in paths:
            self.assertEqual(len(list(path.parent.glob("*.bak-turzx-*"))), 2)
        self.assertEqual(script("uninstall", "--dry-run").count("(no changes)"), 2)

    @staticmethod
    def cleanup_home(home):
        if home.resolve().parent == ROOT and home.name.startswith(".test-home-"):
            shutil.rmtree(home)


class WatcherTest(unittest.TestCase):
    def setUp(self):
        self.watcher = AgentWatcher(poll_usage=False)
        self.watcher.start()
        self.addCleanup(self.watcher.stop)

    def send(self, agent, event, session="s1", **fields):
        return subprocess.run(
            [
                "curl.exe" if os.name == "nt" else "curl", "-q", "-sS", "--noproxy", "*",
                "--max-time", "1", "-o", os.devnull, "-w", "%{http_code}",
                "--data-binary", "@-", f"http://127.0.0.1:47391/hook/{agent}",
            ],
            input=json.dumps({"session_id": session, "hook_event_name": event, **fields}),
            text=True, capture_output=True, check=True,
        ).stdout

    def state(self, agent, state, tool=None, sessions=1):
        snap = self.watcher.snapshot()
        item = snap[agent]
        self.assertEqual((item["state"], item["tool"], item["sessions"]), (state, tool, sessions))
        return snap["focus"]

    def test_states_and_focus(self):
        self.assertIsNone(self.state("claude", "offline", sessions=0))
        self.assertEqual(self.send("claude", "SessionStart"), "204")
        self.state("claude", "idle")
        self.send("claude", "UserPromptSubmit")
        self.state("claude", "working")
        self.send("claude", "PreToolUse", tool_name="Bash", tool_use_id="t1")
        self.send("claude", "PreToolUse", tool_name="Read", tool_use_id="t2")
        self.state("claude", "working", "Read")
        self.send("claude", "PostToolUse", tool_name="Read", tool_use_id="t2")
        self.state("claude", "working", "Bash")
        self.send("claude", "PermissionRequest", tool_name="Bash")
        self.state("claude", "waiting", "Bash")
        self.send("codex", "UserPromptSubmit")
        self.assertEqual(self.state("codex", "working"), "claude")
        self.send("claude", "PostToolUseFailure", tool_name="Bash", tool_use_id="t1")
        self.state("claude", "working")
        self.send("claude", "Stop")
        self.assertEqual(self.state("claude", "idle"), "codex")
        self.send("claude", "Notification", notification_type="agent_needs_input")
        self.send("claude", "SessionStart", "s2")
        self.assertEqual(self.state("claude", "waiting", sessions=2), "claude")
        self.send("claude", "SessionEnd")
        self.state("claude", "idle")
        self.send("claude", "SessionEnd", "s2")
        self.state("claude", "offline", sessions=0)
        self.send("claude", "PostToolUse", "s2", tool_name="Bash")
        self.state("claude", "offline", sessions=0)
        self.send("codex", "Interrupt")
        self.assertEqual(self.state("codex", "idle"), "codex")
        with patch("collect.agents._SESSION_TTL", 0):
            self.send("codex", "UserPromptSubmit")
            self.assertIsNone(self.state("codex", "offline", sessions=0))
        self.assertEqual(self.send("wrong", "Stop"), "404")
        self.assertEqual(self.send("claude", "Stop", ""), "400")
        self.watcher.stop()
        self.watcher.start()


class QuotaTest(unittest.TestCase):
    def test_zero_and_missing(self):
        today = date.today().isoformat()
        claude = _claude_usage({
            "rate_limits_available": True,
            "rate_limits": {"five_hour": {"utilization": 0, "resets_at": "2026-12-11T04:00:00Z"}},
        })
        self.assertEqual(claude["five_hour_pct"], 0)
        self.assertEqual(claude["five_hour_resets"], 1796961600)
        limits = {"rateLimitsByLimitId": {"codex": {
            "primary": {"usedPercent": 0, "windowDurationMins": 300, "resetsAt": 1796961600},
            "secondary": {"usedPercent": 10, "windowDurationMins": 10080},
        }}}
        usage = _codex_usage(limits, {"dailyUsageBuckets": [{"startDate": today, "tokens": 0}]}, today)
        self.assertEqual(usage["five_hour_pct"], 0)
        self.assertEqual(usage["seven_day_pct"], 10)
        self.assertEqual(usage["tokens_today"], 0)
        self.assertIsNone(_codex_usage(limits, {}, today).get("tokens_today"))
