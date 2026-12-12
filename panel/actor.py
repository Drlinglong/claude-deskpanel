"""PC playback of the left side of Corp. Only the daemon writes to the panel."""
from concurrent.futures import ThreadPoolExecutor
import logging
import subprocess

import numpy as np

from revc import H
from scenes.corp import SX, TAPE


BAND = TAPE["h"]
REGION = np.s_[:SX, BAND:]  # native coordinates, outside the wall and the ticker


def update_actor(shown, target, threshold=10, budget=380_000):
    """Bound RGB error against the last transmitted pixels. Keep text out of this mask."""
    old, new = (a.view(np.uint8).reshape(*a.shape, 4) for a in (shown, target))
    diff = np.maximum(old, new) - np.minimum(old, new)
    error = np.maximum(np.maximum(diff[..., 0], diff[..., 1]), diff[..., 2])
    while True:
        mask = error > threshold
        # One extra pixel is cheaper than a second 5-byte header.
        mask[:, 1:-1] |= mask[:, :-2] & mask[:, 2:]
        mask &= error != 0
        runs = np.count_nonzero(mask[:, 0]) + np.count_nonzero(mask[:, 1:] & ~mask[:, :-1])
        if not budget or 4 * np.count_nonzero(mask) + 5 * runs <= budget or threshold >= 24:
            np.copyto(shown, target, where=mask)
            return threshold
        threshold = min(threshold + 2, 24)


class Clip:
    """One decoded frame ahead, bounded by the pipe. No GPU or intermediate files."""

    def __init__(self, path, *, loop=False):
        self.path = path
        # Chroma alignment requires an even crop offset. Discard the extra column after decoding.
        self.left = BAND - BAND % 2
        width = H - self.left
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "2", "-filter_threads", "1"]
        if loop:
            cmd += ["-stream_loop", "-1"]
        cmd += ["-i", str(path), "-an", "-vf", f"crop={width}:{SX}:{self.left}:0",
                "-pix_fmt", "bgra", "-f", "rawvideo", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.size = SX * width * 4
        self.reader = ThreadPoolExecutor(max_workers=1)
        self.future = self.reader.submit(self.proc.stdout.read, self.size)

    def read(self):
        data = self.future.result(timeout=3)
        if len(data) != self.size:
            raise RuntimeError(f"short actor frame in {self.path.name}")
        self.future = self.reader.submit(self.proc.stdout.read, self.size)
        return np.frombuffer(data, "<u4").reshape(SX, H - self.left)[:, BAND - self.left:]

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
        self.reader.shutdown()
        self.proc.stdout.close()
        self.proc.wait()


class Actor:
    """Pause the local idle decoder at the next anchor while playing a queued action."""

    def __init__(self, scene):
        self.first, self.every, self.length = scene.key
        if not (0 <= self.first < self.length and self.every > 0):
            raise ValueError("invalid Corp key frames")
        self.idle = Clip(scene.local_video, loop=True)
        self.idle_index = 0
        self.clip = self.queued = self.active = self.failed = None
        self.index = 0

    def prepare(self, action):
        if self.active or action == self.queued:
            return
        if self.clip:
            self.clip.close()
        self.clip = Clip(action.local_video) if action else None
        self.queued = action

    def advance(self, steps):
        for _ in range(steps):
            if self.active and self.index == self.active.frames:
                self.clip.close()
                self.clip = self.active = None
            if self.queued and self.idle_index >= self.first and (self.idle_index - self.first) % self.every == 0:
                self.active, self.queued, self.index = self.queued, None, 0
            if self.active:
                try:
                    frame = self.clip.read()
                    self.index += 1
                    continue
                except (OSError, RuntimeError, TimeoutError) as exc:
                    # An action file may be mid-export. Keep the idle loop and HUD alive.
                    logging.getLogger("paneld").warning("Skipping action %s: %s", self.active.name, exc)
                    self.failed = self.active
                    self.clip.close()
                    self.clip = self.active = None
            frame = self.idle.read()
            self.idle_index = (self.idle_index + 1) % self.length
        return frame

    def close(self):
        if self.clip:
            self.clip.close()
        self.idle.close()
