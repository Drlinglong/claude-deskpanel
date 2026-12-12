from datetime import datetime, timedelta
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image

import paneld


class FakeClock:
    def __init__(self):
        self.now = 1000.0
        self.wall = datetime(2026, 12, 12, 12)
        self.sleeps = []

    def monotonic(self):
        return self.now

    def perf_counter(self):
        return self.now

    def time(self):
        return self.wall

    def localtime(self, wall):
        return wall.timetuple()

    def advance(self, seconds):
        self.now += seconds
        self.wall += timedelta(seconds=seconds)

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.advance(seconds)


class FakePanel:
    def __init__(self, clock):
        self.clock = clock
        self.calls = []

    def stop_video(self):
        self.calls.append(("stop", self.clock.monotonic()))

    def play(self, path, *, loop):
        self.calls.append(("play", path, loop))
        return "play_video_success"

    def records(self, raw):
        self.calls.append(("repaint",))
        return "needReSend:0|renderCnt:1"


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.triggers = {}
        trigger_dir = Mock()
        trigger_dir.glob.side_effect = lambda _: list(self.triggers.values())
        self.enterContext(patch.object(paneld, "time", self.clock))
        self.enterContext(patch.object(paneld, "TRIGGER_DIR", trigger_dir))
        self.choose = self.enterContext(patch.object(paneld.random, "choice", side_effect=lambda actions: actions[0]))
        self.interval = self.enterContext(patch.object(paneld.random, "uniform", return_value=15))
        self.daemon = paneld.Daemon(None, Event())
        self.daemon.panel = FakePanel(self.clock)
        self.agent_state = {"agents": {"claude": {"state": "idle"}, "codex": {"state": "idle"}}}
        self.enterContext(patch.object(self.daemon.state, "read", side_effect=lambda *_: self.agent_state))
        self.layer = Image.new("RGBA", (paneld.W, paneld.H))
        self.pixels = paneld.native_pixels(self.layer)

    def scene(self, *actions, key=(1, 120, 240)):
        scene = paneld.Scene("corp", Path("idle.mp4"), "idle.mp4", None, key=key, actions=tuple(
            paneld.Action(name, Path(name + ".mp4"), name + ".mp4", 24, trigger)
            for name, trigger in actions
        ), idle_min=10, idle_max=20)
        self.settings = paneld.Settings(scene, 60, Path("state.json"))
        self.daemon.active_scene = scene
        self.daemon.play_started = self.clock.now

    def step(self):
        return self.daemon.actions_step(self.settings, self.layer, self.pixels)

    def near_key(self):
        self.daemon.play_started = self.clock.now - 4.5

    def finish(self):
        self.clock.advance(1)
        self.assertTrue(self.step())
        self.assertIsNone(self.daemon.action)

    def touch(self, name):
        self.triggers[name] = SimpleNamespace(name="trigger-" + name, unlink=lambda: self.triggers.pop(name))

    def test_manual_selection_avoids_repeat_and_resolves_exact_name_first(self):
        self.scene(("wave", "done"), ("nod", "done"), ("approval", "idle"), ("look", "approval"))
        self.touch("unknown")
        for trigger, expected in (("done", "wave"), ("done", "nod"), ("wave", "wave"),
                                  ("approval", "approval"), ("done", "nod")):
            with self.subTest(trigger=trigger, expected=expected):
                self.touch(trigger)
                self.near_key()
                self.assertTrue(self.step())
                self.assertEqual(self.daemon.action.name, expected)
                self.finish()
        self.assertEqual(self.triggers, {})
        self.assertEqual([act.name for act in self.choose.call_args_list[0].args[0]], ["wave", "nod"])
        self.clock.wall = self.clock.wall.replace(hour=1)
        self.agent_state["agents"]["claude"]["state"] = "working"
        self.touch("idle")
        self.near_key()
        self.assertTrue(self.step())
        self.assertEqual(self.daemon.action.name, "approval")

    def test_approval_edges_are_observed_during_playback(self):
        self.scene(("look", "approval"))
        self.near_key()
        self.agent_state["agents"]["claude"]["state"] = "waiting"
        self.assertTrue(self.step())
        self.agent_state["agents"]["codex"]["state"] = "waiting"
        self.assertFalse(self.step())
        self.assertFalse(self.step())
        self.assertEqual(list(self.daemon.pending), ["approval"])
        self.finish()
        self.near_key()
        self.assertTrue(self.step())
        self.finish()
        self.near_key()
        self.assertFalse(self.step())
        self.agent_state["agents"]["claude"]["state"] = "working"
        self.assertFalse(self.step())
        self.agent_state["agents"]["claude"]["state"] = "waiting"
        self.assertTrue(self.step())

    def test_idle_requires_a_continuous_unoccupied_interval(self):
        self.scene(("stretch", "idle"))
        self.assertFalse(self.step())
        self.interval.assert_called_once_with(10, 20)
        self.assertEqual(self.daemon.idle_due, self.clock.now + 15)
        for state in ("working", "waiting"):
            self.clock.advance(15)
            self.agent_state["agents"]["codex"]["state"] = state
            self.assertFalse(self.step())
            self.assertIsNone(self.daemon.idle_due)
            self.agent_state["agents"]["codex"]["state"] = "idle"
            self.assertFalse(self.step())
        self.clock.advance(14)
        self.near_key()
        self.assertFalse(self.step())
        self.clock.advance(1)
        self.near_key()
        self.assertTrue(self.step())
        self.assertEqual(self.daemon.action.name, "stretch")

    def test_idle_also_plays_at_night(self):
        self.scene(("stretch", "idle"))
        self.clock.wall = self.clock.wall.replace(hour=3, minute=0, second=0)
        self.step()
        self.clock.advance(15)
        self.near_key()
        self.assertTrue(self.step())
        self.assertEqual(self.daemon.action.name, "stretch")

    def test_repeated_requests_do_not_stack(self):
        self.scene(("look", "approval"))
        for _ in range(5):
            self.daemon._request("approval")
        self.assertEqual(list(self.daemon.pending), ["approval"])

    def test_idle_cooldown_yields_to_done_and_approval(self):
        self.scene(("stretch", "idle"), ("wave", "done"), ("look", "approval"))
        self.step()
        self.clock.advance(15)
        self.near_key()
        self.assertTrue(self.step())  # automatic idle
        self.finish()
        self.agent_state["agents"]["codex"]["state"] = "working"
        self.step()
        self.clock.advance(paneld.MIN_WORK)
        self.agent_state["agents"]["codex"]["state"] = "idle"
        self.near_key()
        self.assertTrue(self.step())
        self.assertEqual(self.daemon.action.name, "wave")
        self.agent_state["agents"]["claude"]["state"] = "waiting"
        self.assertFalse(self.step())
        self.assertEqual(self.daemon.action.name, "wave")
        self.finish()
        self.near_key()
        self.assertTrue(self.step())
        self.assertEqual(self.daemon.action.name, "look")
        self.finish()
        self.agent_state["agents"]["claude"]["state"] = "idle"
        self.step()
        self.clock.advance(paneld.ACTION_COOLDOWN - 1)
        self.near_key()
        self.assertFalse(self.step())
        self.clock.advance(1)
        self.near_key()
        self.assertTrue(self.step())
        self.assertEqual(self.daemon.action.name, "stretch")

    def test_done_only_scene_keeps_threshold_and_cooldown(self):
        self.scene(("wave", "done"))
        for duration, plays in ((paneld.MIN_WORK - 1, False), (paneld.MIN_WORK, True), (paneld.MIN_WORK, False)):
            self.agent_state["agents"]["claude"]["state"] = "working"
            self.assertFalse(self.step())
            self.clock.advance(duration)
            self.agent_state["agents"]["claude"]["state"] = "idle"
            self.near_key()
            self.assertEqual(self.step(), plays)
            if plays:
                self.finish()
        self.touch("done")
        self.near_key()
        self.assertTrue(self.step())

    def test_action_waits_for_key_frame_then_repaints_in_both_directions(self):
        self.scene(("wave", "done"))
        self.touch("wave")
        self.assertFalse(self.step())
        self.assertEqual(self.daemon.panel.calls, [])
        self.near_key()
        before = self.clock.now
        self.assertTrue(self.step())
        self.assertAlmostEqual(self.clock.sleeps[-1], (121 - 108) / 24 - paneld.SWITCH_LATENCY)
        self.assertEqual(self.daemon.panel.calls, [
            ("stop", before + self.clock.sleeps[-1]), ("play", "wave.mp4", True), ("repaint",),
        ])
        self.finish()
        self.assertEqual(self.daemon.panel.calls[-2:], [("play", "idle.mp4", True), ("repaint",)])

    def test_key_frame_lead_can_skip_first_frame_of_next_loop(self):
        self.scene(("wave", "done"), key=(1, 8, 24))
        self.daemon.play_started = self.clock.now - (24 / paneld.FPS + paneld.REOPEN_PAUSE - 0.01)
        self.touch("done")
        self.assertTrue(self.step())
        self.assertAlmostEqual(self.clock.sleeps[-1], 0.01 + 9 / paneld.FPS - paneld.SWITCH_LATENCY)

    def test_config_defaults_and_scene_idle_settings(self):
        config = paneld.Config(Path("unused-config.toml"), None)
        self.enterContext(patch.object(Path, "stat", return_value=SimpleNamespace(st_size=128)))
        base = """scene = "corp"
brightness = 60
state_path = "state.json"

[scenes.corp]
video = "idle.mp4"
panel_file = "claude-idle.mp4"
"""
        action = """
[scenes.corp.actions.wave]
video = "wave.mp4"
panel_file = "claude-wave.mp4"
frames = 24
"""
        def load(content):
            with patch.object(Path, "read_bytes", return_value=content.encode()):
                return config.poll()

        old = load(base + action)
        self.assertEqual((old.scene.idle_min, old.scene.idle_max), (900, 1800))
        self.assertEqual(old.scene.actions[0].trigger, "done")
        new = load(base + "idle_min = 10\nidle_max = 22.5\n" + action)
        self.assertEqual((new.scene.idle_min, new.scene.idle_max), (10, 22.5))
        with self.assertLogs(paneld.LOG, level="WARNING"):
            self.assertIs(load(base + "idle_min = 10\nidle_max = 5\n" + action), new)


if __name__ == "__main__":
    unittest.main()
