"""Time a bounded Corp run on an exclusive, already awake panel. Never sync storage."""
import argparse
from dataclasses import replace
import logging
from pathlib import Path
from threading import Event
import time

import paneld
from revc import Panel, comports


class Trial(paneld.Daemon):
    def __init__(self, panel, settings, mode):
        fps = {"actor12": 12, "actor24": 24, "mixed": 24}.get(mode, 0)
        super().__init__(None, Event(), timing=True, actor_fps=fps)
        self.panel = panel
        self.brightness = settings.brightness  # leave the device setting alone
        self.baseline = mode == "baseline"
        self.panel.fast_display = not self.baseline
        self.capacity = mode == "capacity"
        self.next_wave = 0
        self.actors, self.tapes = paneld.Cadence(), paneld.Cadence()
        self.total = self.count = self.resends = self.max_bytes = 0

    def sync_video(self, scene):
        # Preflight below checks the two existing files before stopping playback.
        pass

    def _watch_events(self, scene, state, now):
        # Don't consume the live daemon's triggers, or let an agent event change the test.
        if now >= self.next_wave and not self.action and not self.pending:
            self._request(scene.actions[0])
            self.next_wave = now + 20

    def update(self, raw, pixels, source):
        resend, counter = super().update(raw, pixels, source)
        if raw:
            _, sent, end = self.panel.last_update
            wire = 250 * (1 + (len(raw) + 250) // 249 + (end > sent))
            self.total += wire
            self.max_bytes = max(self.max_bytes, wire)
            self.count += source in ("actor", "tape") and not resend
            if not resend and source == "actor" and self.actor_changed:
                self.actors.add(sent)
            if not resend and (source == "tape" or (source == "actor" and self.tape_changed)):
                self.tapes.add(sent)
        self.resends += resend
        if self.resends >= 2:
            raise RuntimeError("repeated resends, stopping the trial")
        return resend, counter

    def measure(self, settings, seconds):
        if self.panel.id != paneld.ROM:
            raise RuntimeError(f"wrong ROM: {self.panel.id!r}")
        scene = settings.scene
        for clip in ([scene] if self.actor_fps or self.capacity else [scene, *scene.actions]):
            size = clip.local_video.stat().st_size
            if not size or self.panel.size(clip.panel_video) != size:
                raise RuntimeError(f"existing file mismatch: {clip.panel_video}. No upload attempted")
        self.panel.stop_video()
        self.tick(settings)
        if self.capacity:
            self.measure_capacity(settings, seconds)
        else:
            self.measure_normal(settings, seconds)
        if self.actor:
            # Do not leave a frozen opaque character over the continuing idle loop.
            restored = self.previous.copy()
            restored[paneld.REGION] = 0
            self.send_full(paneld.landscape(restored), prepare=False)

    def measure_normal(self, settings, seconds):
        start = time.monotonic()
        self.next_wave = start + 2
        while time.monotonic() - start < seconds or self.action:
            tick = time.monotonic()
            if tick - start > seconds + 12:
                raise RuntimeError("action did not finish on time")
            if tick - start > seconds - 15:
                self.next_wave = float("inf")
            self.tick(settings)
            self.frames_until(settings, tick + 1)
        elapsed = time.monotonic() - start
        if self.unchecked:
            self.update(b"", self.previous, "flush")
        paneld.LOG.info("Trial complete %.2f s actor=%s tape=%s MB/s=%.3f max_bytes=%d resends=%d",
                        elapsed, self.actors.report(elapsed), self.tapes.report(elapsed), self.total / elapsed / 1e6,
                        self.max_bytes, self.resends)

    def measure_capacity(self, settings, seconds):
        """Advance one source frame per update. No interpolation, dropped frames or queued writes."""
        for label, rate in (("tape", 60), ("actor", 30), ("actor", 40), ("actor", 60)):
            if label == "actor" and not self.actor:
                self.actor_fps = paneld.FPS
                self.actor = paneld.Actor(settings.scene)
                self.previous[paneld.REGION] = self.actor.advance(1)
                self.send_full(paneld.landscape(self.previous), prepare=False)
            self.stats.reset()
            self.count = self.total = self.max_bytes = 0
            self.next_wave = float("inf") if not self.actor else 0
            paneld.LOG.info("Capacity %s target=%d", label, rate)
            start = deadline = tick = time.monotonic()
            while time.monotonic() < start + seconds:
                if time.monotonic() >= tick:
                    self.tick(settings)
                    tick += 1
                if self.actor:
                    self.next_frame = time.monotonic()
                    self.actor_frame(settings)
                else:
                    self.tape_frame(settings)
                deadline = max(deadline + 1 / rate, time.monotonic())
                time.sleep(max(0, deadline - time.monotonic()))
            elapsed = time.monotonic() - start
            paneld.LOG.info("Capacity %s target=%d %.2f s frames=%d fps=%.2f MB/s=%.3f max_bytes=%d resends=%d",
                            label, rate, elapsed, self.count, self.count / elapsed,
                            self.total / elapsed / 1e6, self.max_bytes, self.resends)
            if self.resends:
                raise RuntimeError("resend during capacity measurement, not increasing rate")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--mode", choices=("baseline", "tuned", "actor12", "actor24", "capacity", "mixed"), required=True)
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    if not 20 <= args.seconds <= 600:
        parser.error("choose 20 to 600 seconds")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = paneld.Config(Path(__file__).with_name("config.toml"), "corp").poll()
    if settings is None:
        parser.error("invalid config")
    wave = next(a for a in settings.scene.actions if a.name == "wave")
    settings = replace(settings, scene=replace(settings.scene, actions=(wave,), tape_fps=60 if args.mode == "mixed" else 0))
    if not any(p.device == args.port and (p.vid, p.pid) == (0x0525, 0xA4A7) for p in comports()):
        parser.error("the selected port is not an awake SoC")
    paneld.LOG.info("Trial mode=%s port=%s", args.mode, args.port)
    trial = Trial(Panel(args.port), settings, args.mode)
    try:
        trial.measure(settings, args.seconds)
    finally:
        trial.disconnect()


if __name__ == "__main__":
    main()
