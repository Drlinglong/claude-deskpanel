"""Keep the rev C panel's video and RGBA overlay running."""

import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
import importlib
import json
import logging
from logging.handlers import RotatingFileHandler
import math
import os
from pathlib import Path
import random
import re
import signal
import sys
from threading import Event
import time
import tomllib
from typing import Callable

import numpy as np
from PIL import Image

PANEL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PANEL_DIR))
from revc import H, NATIVE_W, Panel, W
from actor import Actor, BAND, REGION, update_actor

LOG = logging.getLogger("paneld")
ROM = "chs_88inch.dev1_rom1.90"
BACKOFF = (1, 2, 5, 10)
STOPPED_AFTER = 5
STALE_AFTER = 10
FPS = 24
SWITCH_LATENCY = 0.10   # s from stop_video to the new clip on screen (measured: method B)
END_LEAD = 0.15         # s before an action's end to stop the tape and redraw the layer for the hand-over
REOPEN_PAUSE = 0.30     # s the player holds when it reopens a looping file
MIN_WORK = 90           # s an agent must have worked to trigger a done action
ACTION_COOLDOWN = 300   # s after any action before an automatic idle action
ACTION_TRIGGERS = ("done", "approval", "idle")
TRIGGER_DIR = Path(__file__).resolve().parent.parent / "run"


@dataclass(frozen=True)
class Action:
    """A clip that starts and ends on the idle loop's key frame, played once on an event."""
    name: str
    local_video: Path
    panel_video: str
    frames: int
    trigger: str


@dataclass(frozen=True)
class Scene:
    name: str
    local_video: Path
    panel_video: str
    render: Callable[[dict, float], Image.Image]
    tape: dict | None = None
    key: tuple | None = None          # (first, every, length): key-frame positions in the idle file
    actions: tuple[Action, ...] = ()
    idle_min: float = 900
    idle_max: float = 1800
    actor_fps: int = 0
    tape_fps: int = 0


@dataclass(frozen=True)
class Settings:
    scene: Scene
    brightness: int
    state_path: Path
    all_clips: tuple[str, ...] = ()   # every panel clip the config names, for freeing flash


class Config:
    def __init__(self, path: Path, initial_scene: str | None):
        self.path = path.resolve()
        self.initial_scene = initial_scene
        self.configured_scene = None
        self.last_contents = None
        self.settings = None
        self.last_error = None

    def poll(self) -> Settings | None:
        try:
            contents = self.path.read_bytes()
            if contents == self.last_contents:
                self.last_error = None
                return self.settings
            data = tomllib.loads(contents.decode("utf-8"))
            configured_scene = data["scene"]
            override = self.initial_scene
            if self.configured_scene is not None and configured_scene != self.configured_scene:
                override = None
            name = override or configured_scene
            entry = data["scenes"][name]
            filename = entry["panel_file"]
            if not re.fullmatch(r"claude-[A-Za-z0-9_.-]+\.mp4", filename):
                raise ValueError("panel_file must be a claude-*.mp4 basename")
            panel_video = "/mnt/UDISK/video/" + filename
            if len(panel_video) > 236:
                raise ValueError("panel_file exceeds the upload path length")
            module = entry.get("module", "scenes.placeholder")
            if not re.fullmatch(r"scenes\.[A-Za-z_][A-Za-z0-9_]*", module):
                raise ValueError("module must be scenes.<name>")
            scene_module = importlib.import_module(module)
            render = scene_module.render
            tape = getattr(scene_module, "TAPE", None)
            if not callable(render):
                raise ValueError(f"{module}.render must be callable")
            brightness = data["brightness"]
            if type(brightness) is not int or not 0 <= brightness <= 100:
                raise ValueError("brightness must be an integer from 0 to 100")
            local_video = self.path.parent / entry["video"]
            if local_video.suffix.lower() != ".mp4" or not 0 < local_video.stat().st_size < 2**32:
                raise ValueError("video must be a nonempty MP4 smaller than 4 GiB")
            key = None
            if "key" in entry:
                k = entry["key"]
                key = (int(k["first"]), int(k["every"]), int(k["length"]))
            actions = []
            for act_name, act in (entry.get("actions") or {}).items():
                if not re.fullmatch(r"claude-[A-Za-z0-9_.-]+\.mp4", act["panel_file"]):
                    raise ValueError("action panel_file must be a claude-*.mp4 basename")
                trigger = act.get("trigger", "done")
                if trigger not in ACTION_TRIGGERS:
                    raise ValueError(f"action {act_name} trigger must be done, approval or idle")
                actions.append(Action(act_name, self.path.parent / act["video"], "/mnt/UDISK/video/" + act["panel_file"],
                                      int(act["frames"]), trigger))
            idle_min = entry.get("idle_min", 900)
            idle_max = entry.get("idle_max", 1800)
            actor_fps = entry.get("actor_fps", 0)
            if type(actor_fps) is not int or actor_fps not in (0, 12, 24):
                raise ValueError("actor_fps must be 0, 12 or 24")
            if actor_fps and (module != "scenes.corp" or name != "corp" or not key):
                raise ValueError("PC actor playback requires the Corp layout and key frames")
            tape_fps = entry.get("tape_fps", 0)
            if type(tape_fps) is not int or tape_fps not in (0, 60):
                raise ValueError("tape_fps must be 0 or 60")
            if (any(type(value) not in (int, float) or not math.isfinite(value) for value in (idle_min, idle_max))
                    or not 0 < idle_min <= idle_max):
                raise ValueError("idle_min and idle_max must be finite seconds with 0 < idle_min <= idle_max")
            all_clips = []
            for other in data["scenes"].values():
                for f in [other.get("panel_file")] + [a.get("panel_file") for a in (other.get("actions") or {}).values()]:
                    if isinstance(f, str) and re.fullmatch(r"claude-[A-Za-z0-9_.-]+\.mp4", f):
                        all_clips.append("/mnt/UDISK/video/" + f)
            self.settings = Settings(
                Scene(name, local_video, panel_video, render, tape, key, tuple(actions), idle_min, idle_max,
                      actor_fps, tape_fps),
                brightness,
                self.path.parent / data["state_path"],
                tuple(dict.fromkeys(all_clips)),
            )
            self.configured_scene = configured_scene
            self.initial_scene = override
            self.last_contents = contents
            self.last_error = None
            LOG.info("Config applied scene=%s brightness=%d", name, brightness)
        except Exception as exc:
            error = str(exc)
            if error != self.last_error:
                LOG.warning("Config %s: %s", self.path, error)
                self.last_error = error
        return self.settings


class State:
    def __init__(self):
        self.path = None
        self.data = {"ts": None, "sys": None, "weather": None, "quotes": None, "agents": None}

    def read(self, path: Path, now: float) -> dict:
        if path != self.path:
            self.__init__()
            self.path = path
        try:
            data = json.loads(path.read_bytes())
            ts = data["ts"]
            if type(ts) in (int, float) and math.isfinite(ts):
                self.data = data
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            pass
        state = deepcopy(self.data)
        state.pop("stale", None)
        if state["ts"] is None or now - state["ts"] > STALE_AFTER:
            state["stale"] = True
        return state


def native_pixels(layer: Image.Image) -> np.ndarray:
    # Packed pixels preserve all four bytes, including RGB under zero alpha.
    native = layer.transpose(Image.Transpose.ROTATE_270)
    return np.frombuffer(native.tobytes("raw", "BGRA"), dtype="<u4").reshape(W, NATIVE_W).copy()


def landscape(pixels: np.ndarray) -> Image.Image:
    """Recover the exact composite, including the tape and any PC-rendered video."""
    return Image.frombytes("RGBA", (NATIVE_W, W), pixels.tobytes(), "raw", "BGRA").transpose(
        Image.Transpose.ROTATE_90)


def pixel_records(current: np.ndarray, previous: np.ndarray, col0: int = 0) -> bytes:
    """Encode full-width native rows or a narrow vertical slice such as the tape."""
    indices = np.flatnonzero(current != previous)
    if not len(indices):
        return b""
    width = current.shape[1]
    # Start a run at every gap and row boundary, even for adjacent pixels.
    runs = np.flatnonzero((np.diff(indices, prepend=-2) > 1) | (indices % width == 0))
    lengths = np.diff(runs, append=len(indices))
    first = indices[runs]
    addresses = first // width * NATIVE_W + first % width + col0
    # Scatter 5-byte headers and 4-byte pixels in one buffer. A busy actor
    # frame would otherwise require thousands of Python slices per update.
    raw = np.empty(5 * len(runs) + 4 * len(indices), np.uint8)
    headers = 4 * runs + 5 * np.arange(len(runs))
    raw[headers] = addresses >> 16
    raw[headers + 1] = addresses >> 8
    raw[headers + 2] = addresses
    raw[headers + 3] = lengths >> 8
    raw[headers + 4] = lengths
    offsets = 4 * np.arange(len(indices)) + np.repeat(5 * np.arange(1, len(runs) + 1), lengths)
    pixels = current.ravel()[indices]
    for channel in range(4):
        raw[offsets + channel] = pixels >> (8 * channel)
    return raw.tobytes()


TAPE_FPS = 20
TAPE_SPEED = 70  # px/s


def compose_actor(hud, previous, target):
    """Encode the upper region while the port sends the current frame and ticker.

    Only the first BAND native columns can change on the writer thread.
    """
    pixels = hud.copy()
    pixels[REGION] = previous[REGION]
    update_actor(pixels[REGION], target)
    return pixels, pixel_records(pixels[:, BAND:], previous[:, BAND:], BAND)


def tape_records(band: Image.Image, y: int) -> tuple[bytes, np.ndarray]:
    """A full-width landscape band at row y as one update: in the panel's own orientation each
    landscape column is a native row, so the band is one short run per native row."""
    h = band.height
    native = np.frombuffer(band.transpose(Image.Transpose.ROTATE_270).tobytes("raw", "BGRA"), dtype="<u4").reshape(W, h)
    col0 = H - y - h
    idx = np.arange(W, dtype=np.uint32) * NATIVE_W + col0
    rec = np.empty((W, 5 + 4 * h), dtype=np.uint8)
    rec[:, 0] = (idx >> 16) & 0xFF
    rec[:, 1] = (idx >> 8) & 0xFF
    rec[:, 2] = idx & 0xFF
    rec[:, 3] = (h >> 8) & 0xFF
    rec[:, 4] = h & 0xFF
    rec[:, 5:] = native.view(np.uint8).reshape(W, 4 * h)
    return rec.tobytes(), native


def parse_status(reply: str) -> tuple[bool, int]:
    resend = re.search(r"(?:^|\|)needReSend:([01])\|", reply.strip())
    counter = re.search(r"(?:^|\|)renderCnt:(\d+)(?:\||$)", reply.strip())
    if not resend or not counter:
        raise RuntimeError(f"incomplete status: {reply!r}")
    return resend[1] == "1", int(counter[1])


class Cadence:
    """Count actual changes on a plane at host write completion, independent of status reads."""

    def __init__(self):
        self.last = None
        self.gaps = []
        self.count = 0

    def add(self, sent):
        if self.last is not None:
            self.gaps.append(sent - self.last)
        self.last = sent
        self.count += 1

    def report(self, elapsed):
        ms = np.asarray(self.gaps or [0]) * 1000
        return f"{self.count / elapsed:.2f}fps p95={np.percentile(ms, 95):.1f}ms max={ms.max():.1f}ms"


class FrameStats:
    """Summarize host writes without querying the device again."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.start = time.monotonic()
        self.samples = []
        self.actor, self.tape = Cadence(), Cadence()
        self.resends = self.wire = self.skips = self.tape_skips = 0

    def add(self, raw_size, times, resend, actor_changed, tape_changed):
        start, sent, end = times
        self.samples.append((sent - start, end - sent))
        if not resend:
            if actor_changed:
                self.actor.add(sent)
            if tape_changed:
                self.tape.add(sent)
        self.resends += resend
        self.wire += 250 * (1 + (raw_size + 250) // 249 + (end > sent))
        if end - self.start >= 10:
            self.report()

    def report(self):
        if not self.samples:
            return
        elapsed = max(time.monotonic() - self.start, 0.001)
        ms = np.asarray(self.samples) * 1000
        statuses = ms[ms[:, 1] > 0, 1]
        LOG.info("Display %.2f s actor=%s tape=%s updates=%d MB/s=%.3f resends=%d skipped=%d/%d "
                 "write_p95_ms=%.1f status_p95_ms=%.1f",
                 elapsed, self.actor.report(elapsed), self.tape.report(elapsed), len(ms),
                 self.wire / elapsed / 1e6, self.resends, self.skips, self.tape_skips,
                 np.percentile(ms[:, 0], 95), np.percentile(statuses, 95) if len(statuses) else 0)
        self.reset()


class Daemon:
    def __init__(self, config: Config, stop: Event, *, timing=False, actor_fps=None):
        self.config = config
        self.stop = stop
        self.stats = FrameStats() if timing else None
        self.baseline = False
        self.actor_override = actor_fps
        self.actor_fps = actor_fps or 0
        self.actor = None
        self.encoder = self.prepared = None
        self.tape_fps = 0
        self.batch_enabled = True
        self.unchecked = 0
        self.actor_changed = self.tape_changed = False
        self.actor_request = None
        self.hud = None
        self.next_frame = 0.0
        self.panel = None
        self.active_scene = None
        self.brightness = None
        self.previous = None
        self.counter = None
        self.last_progress = 0.0
        self.state = State()
        self.layer = Image.new("RGBA", (W, H))
        self.render_error = None
        self.tape_strip = None
        self.tape_pin = None
        self.tape_built = 0.0
        self.tape_pixels = None
        self.tape_error = None
        self.tape_head = None
        self.tape_rows = None
        self.play_started = 0.0
        self.action = None
        self.action_end = 0.0
        self.pending: deque[Action | str] = deque()
        self.last_action = -math.inf
        self.last_played: dict[tuple[str, str], str] = {}
        self.idle_due = None
        self.agent_prev = {}
        self.working_since = {}

    def draw(self, settings: Settings) -> Image.Image:
        now = time.time()
        try:
            layer = settings.scene.render(self.state.read(settings.state_path, now), now)
            if not isinstance(layer, Image.Image) or layer.mode != "RGBA" or layer.size != (W, H):
                raise ValueError(f"render must return a {W}x{H} RGBA image")
            self.layer = layer
            self.render_error = None
        except Exception as exc:
            error = (settings.scene.name, str(exc))
            if error != self.render_error:
                LOG.exception("Drawing scene %s failed", settings.scene.name)
                self.render_error = error
        return self.layer

    def send_full(self, layer: Image.Image, *, prepare: bool) -> None:
        reply = self.panel.full(layer, prepare=prepare)
        if "full_png_sucess" not in reply:
            raise RuntimeError(f"full layer not acknowledged: {reply!r}")
        self.unchecked = 0

    def update(self, raw, pixels, source):
        # Between two actor updates at most two extra tape writes can share the next CF.
        if raw and source == "tape" and self.tape_fps and self.batch_enabled and self.unchecked < 2:
            self.panel.records(raw, query=False)
            self.unchecked += 1
            resend, counter = False, self.counter
        else:
            reply = self.panel.records(raw) if raw or source == "repaint" else self.panel.status()
            resend, counter = parse_status(reply)
            self.unchecked = 0
        if self.stats and raw:
            self.stats.add(len(raw), self.panel.last_update, resend,
                           source == "actor" and self.actor_changed,
                           source == "tape" or (source == "actor" and self.tape_changed))
        if counter != self.counter:  # renderCnt wraps during uninterrupted playback
            self.last_progress = time.monotonic()
        self.counter = counter
        if resend:
            self.batch_enabled = False
            LOG.warning("needReSend:1 during %s renderCnt=%d. Resending full layer", source, counter)
            self.send_full(landscape(pixels), prepare=False)
            LOG.info("needReSend recovery acknowledged renderCnt=%d", counter)
        self.previous = pixels
        return resend, counter

    def switch(self, path, pixels, deadline):
        """Do the expensive work before STOP, then repaint immediately after the play ACK."""
        raw = None if self.baseline else pixel_records(pixels, np.zeros_like(pixels))
        time.sleep(max(0, deadline - time.monotonic()))
        stop_at = time.monotonic()
        self.panel.stop_video()
        reply = self.panel.play(path, loop=True)
        ready = time.monotonic()
        if "play_video_success" not in reply:
            raise RuntimeError(f"play not acknowledged: {reply!r}")
        if raw is None:
            raw = pixel_records(pixels, np.zeros_like(pixels))
        self.update(raw, pixels, "repaint")
        LOG.info("Quick repaint %d KB in %.0f ms", len(raw) // 1024, 1000 * (time.monotonic() - ready))
        if self.stats and raw:
            LOG.info("Switch %s from stop_ms play=%.1f ack=%.1f ready=%.1f write=%.1f sent=%.1f status=%.1f",
                     path, *(1000 * (t - stop_at) for t in (
                         self.panel.play_sent, self.panel.play_ack, ready, *self.panel.last_update)))
        self.last_progress = time.monotonic()
        # The faster reply reader no longer waits until the first video frame.
        return max(ready, stop_at + SWITCH_LATENCY), stop_at - deadline

    def play(self, scene: Scene, pixels: np.ndarray) -> None:
        reply = self.panel.play(scene.panel_video, loop=True)
        started = time.monotonic()
        if "play_video_success" not in reply:
            raise RuntimeError(f"play not acknowledged: {reply!r}")
        self.send_full(landscape(pixels), prepare=True)
        self.previous = pixels
        self.active_scene = scene
        self.play_started = started
        self.action = None
        self.counter = None
        self.last_progress = time.monotonic()
        if self.stats:
            self.stats.reset()
        LOG.info("Looping video and full layer active scene=%s file=%s", scene.name, scene.panel_video)

    def sync_video(self, scene) -> None:
        local_size = scene.local_video.stat().st_size
        remote_size = self.panel.size(scene.panel_video)
        if remote_size < 0:
            raise RuntimeError(f"video size query failed for {scene.panel_video}")
        if local_size != remote_size:
            LOG.info("Uploading %s local_bytes=%d panel_bytes=%d", scene.panel_video, local_size, remote_size)
            self.panel.stop_media()
            self.make_room(local_size - max(remote_size, 0), keep=scene.panel_video)
            uploaded = self.panel.upload(str(scene.local_video), scene.panel_video)
            if uploaded != local_size:
                raise RuntimeError("local video changed during upload")
            LOG.info("Upload verified bytes=%d", uploaded)

    def make_room(self, need: int, keep: str) -> None:
        """The built-in flash holds about 65 MiB, less than all our scenes together, and an upload
        that runs out of room hangs the panel until it is unplugged. Before uploading, delete clips
        of other scenes (ours only, largest first) until the file fits with a margin."""
        margin = 2 * 1024 * 1024
        free = self.panel.flash_free()
        if need + margin <= free:
            return
        scene = self.sync_settings.scene
        wanted = {keep, scene.panel_video} | {a.panel_video for a in scene.actions}
        others = []
        for path in self.sync_settings.all_clips:
            if path not in wanted:
                size = self.panel.size(path)
                if size > 0:
                    others.append((size, path))
        for size, path in sorted(others, reverse=True):
            LOG.info("Deleting %s (%d bytes) to make room: need=%d free=%d", path, size, need, free)
            self.panel.delete(path)
            free = self.panel.flash_free()
            if need + margin <= free:
                return
        raise RuntimeError(f"not enough flash for {keep}: need={need} free={free}; not uploading")

    def tick(self, settings: Settings) -> None:
        layer = self.draw(settings)
        pixels = native_pixels(layer)
        if self.panel is None:
            self.panel = Panel()
            if self.panel.id != ROM:
                raise RuntimeError(f"unexpected panel ROM: {self.panel.id!r}")
            LOG.info("HELLO port=%s rom=%s", self.panel.s.port, self.panel.id)
        if self.brightness != settings.brightness:
            self.panel.brightness(settings.brightness)
            self.brightness = settings.brightness
            LOG.info("Brightness applied percent=%d", self.brightness)
        if self.active_scene != settings.scene:
            self.close_actor()
            self.sync_settings = settings
            self.sync_video(settings.scene)
            self.tape_strip = self.tape_head = self.tape_pixels = None
            scene = settings.scene
            self.actor_fps = scene.actor_fps if self.actor_override is None else self.actor_override
            if self.actor_fps and scene.name == "corp" and scene.key and scene.tape:
                self.actor = Actor(scene)
                pixels[REGION] = self.actor.advance(1)
                self.hud = pixels.copy()
                self.tape_fps = scene.tape_fps if self.actor_fps == FPS else 0
                if self.tape_fps:
                    self.encoder = ThreadPoolExecutor(max_workers=1, thread_name_prefix="actor")
                LOG.info("Corp PC actor enabled fps=%d tape_fps=%d", self.actor_fps,
                         self.tape_fps or self.actor_fps)
            else:
                for act in scene.actions:
                    self.sync_video(act)
            if scene.tape and not self.baseline:
                self.tape_pixels = self.tape_image(settings)
                if self.tape_pixels is not None:
                    col = H - scene.tape["y"] - scene.tape["h"]
                    pixels[:, col:col + scene.tape["h"]] = self.tape_pixels
            if self.active_scene is not None:
                # the player answers play_video_success but keeps the old clip unless it is stopped first;
                # stopping the video alone hands over with a short hold instead of a long one
                self.panel.stop_video()
            self.play(settings.scene, pixels)
            self.reset_clock()
            self.pending.clear()
            self.idle_due = None
            return

        if self.actor:
            self.hud = pixels
            self.prepare_action(settings)
            if time.monotonic() - self.last_progress >= STOPPED_AFTER:
                LOG.warning("Video stalled behind actor. Restarting loop")
                self.panel.stop_video()
                self.play(settings.scene, self.previous)
                self.action = self.actor.active
                self.reset_clock()
            return

        tape = settings.scene.tape
        if tape and self.tape_pixels is not None:
            col0 = H - tape["y"] - tape["h"]
            pixels[:, col0:col0 + tape["h"]] = self.tape_pixels
        if self.actions_step(settings, layer, pixels):
            return
        raw = pixel_records(pixels, self.previous)
        needs_resend, counter = self.update(raw, pixels, "tick")
        now = time.monotonic()
        if now - self.last_progress >= STOPPED_AFTER:
            LOG.warning("Video stalled renderCnt=%d. Restarting loop", counter)
            self.play(settings.scene, pixels)
        wire_bytes = 250 * (1 + (len(raw) + 2 + 248) // 249) if raw else 0
        LOG.debug("Tick renderCnt=%d needReSend=%d patch_bytes=%d", counter, needs_resend, wire_bytes)

    def _build_tape(self, tape: dict, state: dict) -> None:
        """Draw the strip and the pin once (every few seconds) and keep them in the panel's own pixel
        order, so each frame is only an index into a ready array."""
        h, y = tape["h"], tape["y"]
        strip = tape["strip"](state)
        pin = tape["pin"](state) if tape.get("pin") else None
        to_native = lambda im: np.frombuffer(  # noqa: E731
            im.transpose(Image.Transpose.ROTATE_270).tobytes("raw", "BGRA"), dtype="<u4").reshape(im.width, h)
        self.tape_strip = to_native(strip)               # one native row per landscape column of the strip
        self.tape_pin = to_native(pin) if pin is not None else None
        if self.tape_head is None:
            col0 = H - y - h
            idx = np.arange(W, dtype=np.uint32) * NATIVE_W + col0
            rec = np.empty((W, 5 + 4 * h), dtype=np.uint8)
            rec[:, 0], rec[:, 1], rec[:, 2] = (idx >> 16) & 0xFF, (idx >> 8) & 0xFF, idx & 0xFF
            rec[:, 3], rec[:, 4] = (h >> 8) & 0xFF, h & 0xFF
            self.tape_head = rec
            self.tape_rows = np.arange(W)

    def _pick_action(self, scene: Scene, trigger: str) -> Action:
        matches = [act for act in scene.actions if act.trigger == trigger]
        last = self.last_played.get((scene.name, trigger))
        return random.choice([act for act in matches if act.name != last] or matches)

    def _watch_events(self, scene: Scene, state: dict, now: float) -> None:
        triggers = {act.trigger for act in scene.actions}
        agents = state.get("agents") or {}
        # A done-only scene retains the original finish cooldown and single pending wave.
        done_ready = "done" in triggers and (
            triggers != {"done"} or (
                self.action is None and not self.pending and now >= self.last_action + ACTION_COOLDOWN
            )
        )
        if not state.get("stale"):
            for who in ("claude", "codex"):
                st = (agents.get(who) or {}).get("state")
                prev = self.agent_prev.get(who)
                if st == "working" and prev != "working":
                    self.working_since[who] = now
                if done_ready and prev == "working" and st == "idle":
                    since = self.working_since.get(who, now)
                    if now >= since + MIN_WORK:
                        self._request("done")
                        LOG.info("Action trigger done (%s finished after %.0f s)", who, now - since)
                        done_ready = triggers != {"done"}
                if "approval" in triggers and st == "waiting" and prev != "waiting":
                    self._request("approval")
                    LOG.info("Action trigger approval (%s entered waiting)", who)
                self.agent_prev[who] = st

        named = {act.name: act for act in scene.actions}
        for f in sorted(TRIGGER_DIR.glob("trigger-*"), key=lambda path: path.name):
            try:
                f.unlink()
            except OSError:
                continue
            name = f.name[len("trigger-"):]
            if name in named or name in triggers:
                self._request(named.get(name, name))
                LOG.info("Action trigger %s (manual)", name)

    def _request(self, request) -> None:
        # one of each request is enough; a long approval wait must not stack up actions
        if request not in self.pending and len(self.pending) < 3:
            self.pending.append(request)

    def _idle_allowed(self, state: dict, wall: float) -> bool:
        if state.get("stale"):
            return False
        agents = state.get("agents") or {}
        return all((agents.get(who) or {}).get("state") not in ("working", "waiting")
                   for who in ("claude", "codex"))

    def request_due(self, scene, state, wall, now):
        if any(act.trigger == "idle" for act in scene.actions) and self._idle_allowed(state, wall):
            if self.idle_due is None:
                self.idle_due = now + random.uniform(scene.idle_min, scene.idle_max)
        else:
            self.idle_due = None
        if self.pending:
            return self.pending[0]
        if self.idle_due is not None and now >= max(self.idle_due, self.last_action + ACTION_COOLDOWN):
            return "idle"

    def prepare_action(self, settings):
        scene = settings.scene
        wall, now = time.time(), time.monotonic()
        state = self.state.read(settings.state_path, wall)
        self._watch_events(scene, state, now)
        if self.action or self.actor.active:
            return
        request = self.request_due(scene, state, wall, now)
        if request == self.actor_request:
            return
        act = self._pick_action(scene, request) if isinstance(request, str) else request
        self.actor.prepare(act)
        self.actor_request = request

    def reset_clock(self):
        self.next_frame = self.epoch = time.monotonic()
        self.wall_epoch = time.time()
        self.slot = 0
        self.last_actor_frame = -1

    def mixed_frame(self, settings):
        """Sample 24 source frames on 60 ticker deadlines. Drop stale slots, never queue writes."""
        rate = self.tape_fps
        late = int((time.monotonic() - self.epoch) * rate) - self.slot
        missed = max(0, late - 2)
        if self.stats:
            self.stats.tape_skips += missed
        self.slot += missed
        at = self.wall_epoch + self.slot / rate
        index = self.slot * FPS // rate
        if index != self.last_actor_frame:
            steps = min(FPS, index - self.last_actor_frame)
            self.actor_frame(settings, steps=steps, at=at)
            self.last_actor_frame = index
        else:
            self.tape_frame(settings, at=at)
        self.slot += 1
        # A tape-only transfer takes ~4 ms. Give the following large write the rest of its slot.
        tape_only = self.slot * FPS // rate == self.last_actor_frame
        self.next_frame = self.epoch + self.slot / rate + (1 / rate - 0.004 if tape_only else 0)

    def actor_frame(self, settings, *, steps=None, at=None):
        """Composite one frame from the last sent pixels, even after a missed deadline."""
        now = time.monotonic()
        if steps is None:
            steps = 1 + min(self.actor_fps, int(max(0, now - self.next_frame) * self.actor_fps))
            self.next_frame = max(self.next_frame + steps / self.actor_fps, now)
        if self.stats:
            self.stats.skips += steps - 1
        if self.prepared is not None:
            pixels, raw = self.prepared.result()
            self.prepared = None
            steps -= 1
        if steps:
            target = self.actor.advance(steps * (FPS // self.actor_fps))
            pixels, raw = compose_actor(self.hud, self.previous, target)
        if self.actor.failed is not None:
            if self.actor_request is not None and self.pending and self.pending[0] == self.actor_request:
                self.pending.popleft()
            self.idle_due = self.actor_request = self.actor.failed = None
        if self.actor.active != self.action:
            act = self.actor.active
            if act:
                if self.pending and self.pending[0] == self.actor_request:
                    self.pending.popleft()
                self.last_played[settings.scene.name, act.trigger] = act.name
                self.idle_due = self.actor_request = None
                LOG.info("Actor %s playing locally", act.name)
            else:
                LOG.info("Actor %s returned to idle", self.action.name)
                self.last_action = now
            self.action = act
        # Snapshot the next target on the scheduler thread. The worker never touches
        # the player, the mutable ticker band, or the serial port.
        if self.encoder:
            self.prepared = self.encoder.submit(compose_actor, self.hud, pixels, self.actor.advance(1))
        band = np.s_[:, :BAND]
        native = self.tape_image(settings, at)
        ticker = b"" if native is None else pixel_records(native, self.previous[band])
        # The first record precedes all HUD rows exactly when actor pixels changed.
        self.actor_changed = bool(raw) and int.from_bytes(raw[:3], "big") < REGION[0].stop * NATIVE_W
        self.tape_changed = bool(ticker)
        pixels[band] = self.previous[band] if native is None else native
        self.update(raw + ticker, pixels, "actor")

    def close_actor(self):
        self.tape_fps = 0
        if self.encoder:
            self.encoder.shutdown()
            self.encoder = self.prepared = None
        if self.actor:
            self.actor.close()
            self.actor = self.actor_request = self.hud = None

    def before_switch(self, settings, pixels, deadline):
        """Keep the ticker moving until there is only room for the repaint preparation."""
        tape = settings.scene.tape
        if tape and not self.baseline and self.previous is not None:
            while not self.stop.is_set() and deadline - time.monotonic() > 0.075:
                start = time.monotonic()
                self.tape_frame(settings)
                self.stop.wait(max(0, start + 1 / TAPE_FPS - time.monotonic()))
            if self.tape_pixels is not None:
                col = H - tape["y"] - tape["h"]
                pixels[:, col:col + tape["h"]] = self.tape_pixels
        elif self.baseline:
            time.sleep(max(0, deadline - time.monotonic()))

    def actions_step(self, settings: Settings, layer: Image.Image, pixels: np.ndarray) -> bool:
        """Play an action clip on its event, starting it on an idle key frame; return True if it switched clips."""
        scene = settings.scene
        if not scene.actions or scene.key is None:
            return False
        now = time.monotonic()
        wall = time.time()
        state = self.state.read(settings.state_path, wall)
        self._watch_events(scene, state, now)
        if self.action is not None:
            if self.action_end - now > END_LEAD:
                return False
            self.before_switch(settings, pixels, self.action_end)
            name = self.action.name
            started, late = self.switch(scene.panel_video, pixels, self.action_end)
            self.play_started = started - 1 / FPS
            self.action = None
            self.last_action = time.monotonic()
            LOG.info("Action %s ended %.0f ms after its scheduled end", name, 1000 * late)
            return True

        request = self.request_due(scene, state, wall, now)
        if request is None:
            return False
        automatic_idle = not self.pending

        first, every, length = scene.key
        period = length + REOPEN_PAUSE * FPS
        pos = ((time.monotonic() - self.play_started) * FPS) % period
        lead = SWITCH_LATENCY * FPS + 1
        cycle, target = divmod(pos + lead, period)
        key = first + max(0, math.ceil((target - first) / every)) * every
        if key >= length:
            cycle += 1
            key = first
        nxt = cycle * period + key
        wait = (nxt - pos) / FPS - SWITCH_LATENCY
        if wait > 1.0:
            return False          # look again next tick
        deadline = time.monotonic() + wait
        self.before_switch(settings, pixels, deadline)
        if automatic_idle:
            wall = time.time()
            if not self._idle_allowed(self.state.read(settings.state_path, wall), wall):
                self.idle_due = None
                return False
        act = request if isinstance(request, Action) else self._pick_action(scene, request)
        started, _ = self.switch(act.panel_video, pixels, deadline)
        self.action = act
        self.action_end = started + act.frames / FPS - SWITCH_LATENCY
        if not automatic_idle:
            self.pending.popleft()
        self.last_played[scene.name, act.trigger] = act.name
        self.idle_due = None
        LOG.info("Action %s playing (key frame %d)", act.name, nxt)
        return True

    def tape_image(self, settings: Settings, at=None):
        tape = settings.scene.tape
        if not tape:
            return
        now = time.time()
        if self.tape_strip is None or now - self.tape_built > 5:
            try:
                self._build_tape(tape, self.state.read(settings.state_path, now))
                self.tape_error = None
            except Exception as exc:
                if str(exc) != self.tape_error:
                    LOG.exception("Building the tape failed")
                    self.tape_error = str(exc)
                return
            self.tape_built = now
        sw = len(self.tape_strip)
        phase = now if at is None else at
        native = self.tape_strip[(self.tape_rows + int(phase * TAPE_SPEED)) % sw]
        if self.tape_pin is not None:
            native[: len(self.tape_pin)] = self.tape_pin   # the pin is opaque: it simply covers the strip
        return native

    def tape_frame(self, settings: Settings, at=None) -> None:
        if self.panel is None or self.active_scene != settings.scene or self.previous is None:
            return
        native = self.tape_image(settings, at)
        if native is None:
            return
        tape = settings.scene.tape
        h = tape["h"]
        col0 = H - tape["y"] - h
        band = self.previous[:, col0:col0 + h]
        if self.baseline:
            self.tape_head[:, 5:] = native.view(np.uint8).reshape(W, 4 * h)
            raw = self.tape_head.tobytes()
        else:
            raw = pixel_records(native, band, col0)
        # A failed transaction invalidates the entire shadow on disconnect.
        band[:] = native
        self.tape_pixels = native
        if raw:
            self.update(raw, self.previous, "tape")

    def disconnect(self) -> None:
        self.close_actor()
        if self.stats:
            self.stats.report()
        if self.panel is not None:
            try:
                self.panel.close()
            except Exception:
                LOG.exception("Serial close failed")
        self.panel = self.active_scene = self.brightness = self.previous = None

    def frames_until(self, settings, until):
        # Leave time to redraw before the action's scheduled hand-over.
        if self.action is not None and not self.actor:
            until = min(until, self.action_end - END_LEAD)
        while not self.stop.is_set():
            start = time.monotonic()
            if start >= until:
                break
            if self.baseline:
                self.tape_frame(settings)
                self.stop.wait(max(0, min(until, start + 1 / TAPE_FPS) - time.monotonic()))
                continue
            if start >= self.next_frame:
                if self.tape_fps:
                    self.mixed_frame(settings)
                elif self.actor:
                    self.actor_frame(settings)
                else:
                    # Absolute deadlines avoid accumulating Windows wait jitter.
                    steps = int((start - self.next_frame) * TAPE_FPS) + 1
                    self.next_frame += steps / TAPE_FPS
                    self.tape_frame(settings)
            delay = min(until, self.next_frame) - time.monotonic()
            if delay > 0:
                time.sleep(delay)  # at most one frame, using Python's high resolution timer

    def run(self) -> None:
        failures = 0
        last_tick_end = time.time()
        try:
            while not self.stop.is_set():
                start = time.monotonic()
                settings = self.config.poll()
                if settings is None:
                    self.stop.wait(1)
                    continue
                if self.active_scene is not None and time.time() - last_tick_end >= STOPPED_AFTER:
                    LOG.info("Host scheduling gap detected. Reopening serial connection")
                    self.disconnect()
                try:
                    self.tick(settings)
                    last_tick_end = time.time()
                    self.frames_until(settings, start + 1)
                except Exception:
                    self.disconnect()
                    delay = BACKOFF[min(failures, len(BACKOFF) - 1)]
                    LOG.exception("Panel transaction failed. Reconnecting in %d s", delay)
                    failures += 1
                    self.stop.wait(delay)
                    continue
                if failures:
                    LOG.info("Serial connection recovered after %d failed attempts", failures)
                    failures = 0
        finally:
            if self.active_scene is not None:
                try:
                    self.send_full(Image.new("RGBA", (W, H)), prepare=False)
                    LOG.info("Transparent layer acknowledged. Video left looping")
                except Exception:
                    LOG.exception("Could not clear layer during shutdown")
            self.disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("config.toml"))
    parser.add_argument("--scene", help="override the initial scene")
    parser.add_argument("--debug", action="store_true", help="log per-tick status and patch bytes")
    parser.add_argument("--timing", action="store_true", help="measure display traffic and clip switches")
    parser.add_argument("--actor-fps", type=int, choices=(0, 12, 24),
                        help="override Corp actor playback (0 uses panel clips)")
    args = parser.parse_args()
    log_path = PANEL_DIR / "run" / "paneld.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    handlers = [RotatingFileHandler(log_path, maxBytes=1024 * 1024, backupCount=1, encoding="utf-8")]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
    )
    stop = Event()
    for signum in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGBREAK", signal.SIGINT)):
        signal.signal(signum, lambda *_: stop.set())
    LOG.info("paneld started pid=%d", os.getpid())
    Daemon(Config(args.config, args.scene), stop, timing=args.timing, actor_fps=args.actor_fps).run()


if __name__ == "__main__":
    main()
