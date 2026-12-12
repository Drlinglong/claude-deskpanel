"""In-memory regression checks for display replies, recovery and local animation."""
from pathlib import Path
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

import paneld
import actor
import revc
from measure_display import Trial


class SerialClock:
    def __init__(self, *parts):
        self.now = 0
        self.parts = list(parts)
        self.writes = []

    def monotonic(self):
        return self.now

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    @property
    def in_waiting(self):
        return len(self.parts[0][1]) if self.parts and self.now >= self.parts[0][0] else 0

    def read(self, count):
        return self.parts.pop(0)[1]

    def reset_input_buffer(self):
        pass

    def write(self, data):
        self.writes.append(data)


class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(revc.serial, "Serial", side_effect=AssertionError("serial access")))
        self.panel = revc.Panel.__new__(revc.Panel)
        self.panel.count = 0

    def replies(self, *parts):
        clock = self.panel.s = SerialClock(*parts)
        self.enterContext(patch.object(revc, "time", clock))
        return clock

    def test_ack_split_across_usb_packets(self):
        clock = self.replies((0, b"play_video_su"), (0.003, b"ccess\x00"))
        self.assertEqual(self.panel.play("clip"), "play_video_success")
        self.assertLess(clock.now, 0.005)
        self.assertEqual([m[0] for m in clock.writes], [0x78])

    def test_status_waits_for_digits_then_delimiter(self):
        clock = self.replies((0, b"needReSend:1|renderCnt"), (0.009, b":1"), (0.011, b"23|theme:test"))
        self.assertEqual(paneld.parse_status(self.panel.status()), (True, 123))
        self.assertLess(clock.now, 0.014)

    def test_unterminated_counter_has_quiet_window(self):
        clock = self.replies((0, b"needReSend:0|renderCnt:5"), (0.002, b"119"))
        self.assertEqual(paneld.parse_status(self.panel.status()), (False, 5119))
        self.assertGreaterEqual(clock.now, 0.006)
        self.assertLess(clock.now, 0.01)

    def test_incomplete_status_times_out(self):
        clock = self.replies((0, b"needReSend:0|renderCnt:"))
        with self.assertRaisesRegex(RuntimeError, "incomplete status"):
            paneld.parse_status(self.panel.status())
        self.assertAlmostEqual(clock.now, 1, delta=0.002)

    def test_chunk_boundary_and_sequence(self):
        clock = self.replies((0, b"needReSend:0|renderCnt:0|"))
        self.panel.count = 19
        self.panel.records(np.zeros((2, 124), dtype=np.uint8))
        head, blocks, status = clock.writes
        self.assertEqual((head[0], status[0]), (0xCC, 0xCF))
        self.assertEqual(int.from_bytes(head[3:7], "big"), 250)
        self.assertEqual(int.from_bytes(head[10:14], "big"), 19)
        self.assertEqual(blocks[248:251], b"\xef\x00\x69")
        self.assertEqual(self.panel.count, 20)

    def test_tape_batch_checks_third_write_and_falls_back_after_resend(self):
        clock = self.replies((0, b"needReSend:1|renderCnt:9|"), (0, b"full_png_sucess"),
                             (0, b"needReSend:0|renderCnt:10|"))
        daemon = paneld.Daemon(None, Event())
        daemon.panel = self.panel
        daemon.tape_fps = 60
        pixels = np.zeros((1920, 480), "<u4")
        pixels[:, :55] = 0xFF102030
        for _ in range(2):
            daemon.update(bytes(9), pixels, "tape")
        self.assertEqual(len(clock.writes), 4)
        self.assertEqual(daemon.unchecked, 2)
        with self.assertLogs("paneld", "WARNING"):
            self.assertEqual(daemon.update(bytes(9), pixels, "tape"), (True, 9))
        heads = clock.writes[0:6:2]
        self.assertEqual([int.from_bytes(h[10:14], "big") for h in heads], [0, 1, 2])
        self.assertEqual([msg[0] for msg in clock.writes[6:9]], [0xCF, 0x2C, 0xC8])
        self.assertEqual(daemon.unchecked, 0)
        self.assertFalse(daemon.batch_enabled)
        self.assertEqual(daemon.update(bytes(9), pixels, "tape"), (False, 10))
        self.assertEqual(clock.writes[-1][0], 0xCF)
        self.assertEqual(self.panel.count, 1)

    def test_mixed_clock_and_replay_on_one_writer(self):
        # The real grouping pattern, worker and pixel encoder with zero USB latency.
        clock = SerialClock()
        self.enterContext(patch.object(paneld, "time", clock))
        daemon = paneld.Daemon(None, Event(), timing=True, actor_fps=24)
        daemon.encoder = paneld.ThreadPoolExecutor(max_workers=1)
        self.addCleanup(daemon.close_actor)
        daemon.actor = Mock(active=None, failed=None)
        daemon.panel = Mock()
        daemon.tape_fps = 60
        daemon.active_scene = SimpleNamespace(name="corp", tape={"y": 425, "h": 55})
        settings = SimpleNamespace(scene=daemon.active_scene)
        daemon.previous = np.zeros((1920, 480), "<u4")
        daemon.previous[actor.REGION] = 0xFF000000
        daemon.hud = daemon.previous.copy()
        daemon.hud[900, 70] = 0xF0112233
        daemon.tape_rows = np.arange(1920)
        daemon.tape_strip = np.zeros((2048, 55), "<u4")
        daemon.tape_strip[:, 7] = 0xFF000000 + np.arange(2048, dtype="<u4")
        replay = bytearray(daemon.previous.tobytes())
        samples, queried = [], []

        def advance(steps):
            self.assertEqual(steps, 1)
            target = daemon.hud[actor.REGION].copy()
            target[30, 0] += 16 * daemon.actor.advance.call_count
            return target

        def write(raw, query=True):
            pos = 0
            while pos < len(raw):
                start = int.from_bytes(raw[pos:pos + 3], "big") * 4
                length = int.from_bytes(raw[pos + 3:pos + 5], "big") * 4
                pos += 5
                replay[start:start + length] = raw[pos:pos + length]
                pos += length
            image = np.frombuffer(replay, "<u4").reshape(1920, 480)
            samples.append((image[30, 55].item(), image[0, 7].item()))
            daemon.panel.last_update = (clock.now,) * 3
            if query:
                queried.append(len(samples))
                return "needReSend:0|renderCnt:12|"

        daemon.actor.advance.side_effect = advance
        daemon.panel.records.side_effect = write
        daemon.reset_clock()
        daemon.frames_until(settings, 1)
        self.assertEqual(samples, [(0xFF000000 + 16 * (i * 24 // 60 + 1),
                                    0xFF000000 + i * 70 // 60) for i in range(60)])
        self.assertEqual(daemon.previous.tobytes(), replay)
        self.assertEqual((daemon.stats.actor.count, daemon.stats.tape.count), (24, 60))
        self.assertEqual(len(queried), 24)
        self.assertLessEqual(max(np.diff(queried)), 3)
        self.assertEqual(daemon.previous[900, 70], 0xF0112233)
        daemon.panel.full.assert_not_called()
        daemon.panel.play.assert_not_called()

    def test_late_slot_advances_source_without_replaying_stale_tape(self):
        clock = SerialClock()
        self.enterContext(patch.object(paneld, "time", clock))
        daemon = paneld.Daemon(None, Event(), timing=True, actor_fps=24)
        daemon.tape_fps = 60
        daemon.reset_clock()
        daemon.actor_frame = Mock()
        daemon.tape_frame = Mock()
        daemon.mixed_frame(None)
        clock.now = 0.25
        daemon.mixed_frame(None)
        self.assertEqual(daemon.actor_frame.call_count, 2)
        self.assertEqual(daemon.actor_frame.call_args.kwargs["steps"], 5)
        self.assertEqual(daemon.stats.tape_skips, 12)
        daemon.tape_frame.assert_not_called()

    def test_tape_diff_keeps_native_stride_and_alpha_erases(self):
        current = np.zeros((1920, 52), "<u4")
        previous = current.copy()
        previous[1023, 7] = 0xFF000000
        raw = paneld.pixel_records(current, previous, 3)
        self.assertEqual(raw, (1023 * 480 + 10).to_bytes(3, "big") + b"\x00\x01" + bytes(4))

    def test_encoder_matches_independent_row_runs(self):
        rng = np.random.default_rng(41)
        for width, col in ((480, 0), (55, 0), (52, 11), (1, 479)):
            previous = rng.integers(0, 2**32, (1920, width), dtype="<u4")
            current = previous.copy()
            self.assertFalse(paneld.pixel_records(current, previous, col))
            current[::67] = 0
            current[2, ::2] ^= 0xFF000000
            current[-1, -1] ^= 255
            records = bytearray()
            for y, row in enumerate(current != previous):
                edges = np.flatnonzero(np.diff(row, prepend=False, append=False))
                for start, end in edges.reshape(-1, 2):
                    records += int(y * 480 + start + col).to_bytes(3, "big")
                    records += int(end - start).to_bytes(2, "big")
                    records += current[y, start:end].tobytes()
            self.assertEqual(paneld.pixel_records(current, previous, col), records)

    def test_resend_contains_every_plane_and_resets_count(self):
        for source in ("tick", "tape", "actor", "repaint"):
            with self.subTest(source=source):
                clock = self.replies((0, b"needReSend:1|renderCnt:12|"), (0, b"full_png_sucess"))
                daemon = paneld.Daemon(None, Event())
                daemon.panel = self.panel
                pixels = np.zeros((1920, 480), "<u4")
                pixels[20, 110] = 0xFF123456
                pixels[:, :55] = 0xC8112233
                pixels[991, 45:211] = 0xEEFFFFFF
                self.assertTrue(daemon.update(bytes(9), pixels, source)[0])
                data = np.frombuffer(clock.writes[-1], np.uint8).reshape(-1, 250)[:, :249]
                self.assertEqual(data.tobytes()[:pixels.nbytes], pixels.tobytes())
                self.assertEqual(self.panel.count, 0)
                self.assertIs(daemon.previous, pixels)

    def test_actor_compares_against_last_sent(self):
        shown = np.full((3, 5), 0xFF000000, "<u4")
        actor.update_actor(shown, shown + 9)
        self.assertEqual(shown[0, 0], 0xFF000000)
        actor.update_actor(shown, shown + 11)
        self.assertEqual(shown[0, 0], 0xFF00000B)

    def test_local_action_pauses_idle_at_key_and_resumes(self):
        idle, wave = Mock(), Mock()
        idle.read.side_effect = range(20)
        wave.read.side_effect = ("a", "b")
        action = SimpleNamespace(frames=2, local_video=Path("wave.mp4"))
        with patch.object(actor, "Clip", side_effect=(idle, wave)):
            player = actor.Actor(SimpleNamespace(key=(1, 4, 8), local_video=Path("idle.mp4")))
            self.assertEqual(player.advance(2), 1)
            player.prepare(action)
            self.assertEqual(player.advance(3), 4)
            self.assertEqual(player.advance(1), "a")
            self.assertEqual(player.advance(1), "b")
            self.assertEqual(player.advance(1), 5)
            self.assertIsNone(player.active)
            player.close()
        wave.close.assert_called_once()
        idle.close.assert_called_once()

    def test_incomplete_action_resumes_idle_without_resetting_player(self):
        idle, wave = Mock(), Mock()
        idle.read.side_effect = (1, 2)
        wave.read.side_effect = RuntimeError("partial export")
        action = SimpleNamespace(name="wave", frames=12, local_video=Path("wave.mp4"))
        with patch.object(actor, "Clip", side_effect=(idle, wave)):
            player = actor.Actor(SimpleNamespace(key=(1, 4, 8), local_video=Path("idle.mp4")))
            player.prepare(action)
            with self.assertLogs("paneld", "WARNING"):
                self.assertEqual(player.advance(2), 2)
            self.assertIs(player.failed, action)
            self.assertIsNone(player.active)
            player.close()
        wave.close.assert_called_once()

    def test_trial_refuses_mismatch_before_playing(self):
        screen = Mock(id=paneld.ROM)
        screen.size.return_value = 0
        scene = SimpleNamespace(local_video=Path(__file__), panel_video="file", actions=())
        settings = SimpleNamespace(scene=scene, brightness=60)
        with self.assertRaisesRegex(RuntimeError, "No upload"):
            Trial(screen, settings, "baseline").measure(settings, 20)
        screen.play.assert_not_called()
        screen.stop_video.assert_not_called()
        screen.upload.assert_not_called()
        screen.delete.assert_not_called()

    def test_entry_and_return_are_only_differential_updates(self):
        screen = Mock()
        screen.records.return_value = "needReSend:0|renderCnt:16"
        daemon = paneld.Daemon(None, Event(), actor_fps=24)
        daemon.panel = screen
        action = SimpleNamespace(name="wave", trigger="done")
        daemon.actor = Mock()
        daemon.actor.failed = None
        daemon.actor_request = action
        daemon.pending.append(action)
        scene = SimpleNamespace(name="corp", tape={"y": 425, "h": 55})
        settings = SimpleNamespace(scene=scene)
        daemon.hud = np.zeros((1920, 480), "<u4")
        daemon.hud[1020, 223] = 0xFFCCEEFF
        daemon.previous = daemon.hud.copy()
        daemon.previous[actor.REGION] = 0xFF000000
        daemon.previous[:, :55] = 0xDE000000
        wall = daemon.previous[1020, 223]
        with patch.object(daemon, "tape_image", return_value=daemon.previous[:, :55]):
            for active, colour in ((action, 0xFFFFFFFF), (None, 0xFF000000)):
                daemon.actor.active = active
                daemon.actor.advance.return_value = np.full(daemon.previous[actor.REGION].shape, colour, "<u4")
                daemon.next_frame = paneld.time.monotonic()
                daemon.actor_frame(settings)
                self.assertEqual(daemon.previous[1020, 223], wall)
                self.assertTrue(np.all(daemon.previous[:, :55] == 0xDE000000))
                self.assertEqual(daemon.previous[0, 125], colour)
        self.assertFalse(daemon.pending)
        self.assertEqual(screen.records.call_count, 2)
        screen.play.assert_not_called()
        screen.stop_video.assert_not_called()
        screen.full.assert_not_called()


if __name__ == "__main__":
    unittest.main()
