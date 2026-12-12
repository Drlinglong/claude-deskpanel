"""Offline Corp overlay experiment. No Panel instance, device, state file or upload.

Use the local MP4s and fonts, the actual scene renderer and the daemon's 0xCC
encoder. Keep an opaque copy of the moving left side in the overlay continuously.
Only that region is lossy. Text and tape updates remain exact.
"""
import argparse
from pathlib import Path
import subprocess
import sys
import time
import tomllib
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from PIL import Image

PANEL = Path(__file__).resolve().parents[2] / "panel"
sys.path.insert(0, str(PANEL))
from actor import update_actor
from daemon.paneld import FPS, TAPE_SPEED, native_pixels, pixel_records
from revc import H, W, Panel, _chunk249, _pad
from scenes import corp

X, BAND = corp.SX, corp.TAPE["h"]
ACTOR = np.s_[:X, BAND:]
START = time.mktime((2026, 12, 12, 13, 17, 30, 0, 0, -1))


def state(second):
    return {
        "ts": time.time(),
        "sys": {"cpu": {"load": 28 + second % 7, "clock_mhz": 4950, "temp_c": 62},
                "gpu": {"load": 51, "temp_c": 54, "power_w": 122, "vram_pct": 40},
                "ram_pct": 35, "net": {"down_bps": 450000, "up_bps": 17000}},
        "agents": {"claude": {"state": "idle"}, "codex": {"state": "working", "tool": "Read"}},
        "weather": {"temp_c": 18, "hi_c": 22, "lo_c": 12, "text": "cloudy"},
        "quotes": [{"sym": sym, "price": 120 + i * 36, "chg_pct": (-1)**i * 1.28, "market_open": i % 2}
                   for i, sym in enumerate("ANT ABC XYZ MNO PQR DEF GHI JKL".split())],
    }


def native_strip(image):
    native = image.transpose(Image.Transpose.ROTATE_270)
    return np.frombuffer(native.tobytes("raw", "BGRA"), "<u4").reshape(image.width, BAND)


def wire(raw):
    # Include the update header, terminator, data padding and one status query.
    return 500 + len(_pad(_chunk249(raw + b"\xef\x69"))) if raw else 250


def check_update(raw, seq, previous, current, target, threshold):
    """Run the driver's encoder against a memory sink and replay its two writes."""
    packets = []
    sink = SimpleNamespace(count=seq, _send=lambda msg: packets.append(_pad(msg)), status=lambda: "")
    if raw:
        Panel.records(sink, bytes(raw))
        header, body = packets
        assert header[:3] == b"\xcc\xef\x69" and int.from_bytes(header[10:14], "big") == seq
        blocks = np.frombuffer(body, np.uint8).reshape(-1, 250)
        assert not blocks[:, -1].any()
        data = blocks[:, :249].tobytes()[:int.from_bytes(header[3:7], "big")]
        assert data == raw + b"\xef\x69" and len(header) + len(body) + 250 == wire(raw)
        result = bytearray(previous.tobytes())
        pos = 0
        while pos < len(raw):
            start = int.from_bytes(data[pos:pos + 3], "big")
            count = int.from_bytes(data[pos + 3:pos + 5], "big")
            assert count > 0 and start % H + count <= H and start + count <= W * H
            pos += 5
            result[4 * start:4 * (start + count)] = data[pos:pos + 4 * count]
            pos += 4 * count
        assert pos == len(raw) and result == current.tobytes()
    else:
        assert np.array_equal(previous, current)
    assert np.all((current[ACTOR] >> 24) == 255)
    assert np.any(current[X:, BAND:] >> 24) and np.all(current[:, :BAND] >> 24)
    error = current[ACTOR].view(np.uint8).astype(np.int16) - target.view(np.uint8)
    assert np.abs(error).max() <= threshold


def read_clip(path, count):
    # Native rows correspond to landscape x. Crop on an even chroma boundary,
    # then discard one extra column to exclude all of the ticker.
    left = BAND - BAND % 2
    width = H - left
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "2", "-filter_threads", "1",
           "-i", str(path), "-frames:v", str(count), "-vf", f"crop={width}:{X}:{left}:0",
           "-pix_fmt", "bgra", "-f", "rawvideo", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        for _ in range(count):
            data = proc.stdout.read(X * width * 4)
            if len(data) != X * width * 4:
                raise RuntimeError(f"short frame in {path}")
            yield np.frombuffer(data, "<u4").reshape(X, width)[:, BAND - left:]
        if proc.wait():
            raise RuntimeError(f"ffmpeg failed on {path}")


def describe(name, sizes, fps):
    avg = np.mean(sizes)
    print(f"{name:16} {len(sizes):4d} {avg * fps / 1e6:7.2f} {avg / 1e3:8.1f}"
          f" {np.percentile(sizes, 95) / 1e3:8.1f} {max(sizes) / 1e3:8.1f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold", type=int, default=10, choices=range(256), metavar="0..255")
    parser.add_argument("--actor-kb", type=int, default=0,
                        help="soft target for raw actor records, decimal kB. Raise threshold up to 24 if needed")
    parser.add_argument("--fps", type=int, choices=(12, 24), default=24)
    parser.add_argument("--action", default="wave")
    parser.add_argument("--check", action="store_true", help="round-trip each update in memory")
    args = parser.parse_args()
    if args.check and not __debug__:
        parser.error("--check requires Python assertions (omit -O)")
    config = PANEL / "daemon/config.toml"
    scene = tomllib.loads(config.read_text(encoding="utf-8"))["scenes"]["corp"]
    if args.action not in scene["actions"] or args.actor_kb < 0:
        parser.error("use a configured Corp action and a nonnegative --actor-kb")
    key, action = scene["key"], scene["actions"][args.action]
    strip = native_strip(corp.TAPE["strip"](state(0)))
    pin = native_strip(corp.TAPE["pin"](state(0)))

    def tape(i, fps):
        pixels = strip[(np.arange(W) + i * TAPE_SPEED // fps) % len(strip)]
        pixels[:len(pin)] = pin
        return pixels

    blank = np.zeros((W, H), "<u4")
    wall = native_pixels(corp.render(state(0), START))
    overlay = wall.copy()
    overlay[:, :BAND] = tape(0, 20)
    with patch.object(corp, "HALO", 0):
        no_halo = native_pixels(corp.render(state(0), START))
    # Count pixels over a hypothetical baked tape base (pin, glass and line).
    base = np.broadcast_to(strip[0], (W, BAND)).copy()
    base[:len(pin)] = pin[0]
    ink = no_halo.copy()
    ink[:, :BAND] = np.where(overlay[:, :BAND] != base, overlay[:, :BAND], 0)
    print("Repaint, raw bytes: all nonzero, wall only, wall without halo, no halo + tape ink")
    for image in (overlay, wall, no_halo, ink):
        print(len(pixel_records(image, blank)), end=" ")
    print("\nStream           frames   MB/s  mean kB   p95 kB   max kB")
    sizes = []
    for i in range(1, 81):
        nxt = overlay.copy()
        nxt[:, :BAND] = tape(i, 20)
        sizes.append(wire(pixel_records(nxt, overlay)))
        overlay = nxt
    describe("tape diff", sizes, 20)

    fps = args.fps
    idle = (scene, key["first"], key["every"])
    playlist = [("idle", *idle), (args.action, action, 0, action["frames"]), ("return", *idle)]
    previous, tick, source_tick, seq = None, 0, 0, 0
    for name, clip, start, count in playlist:
        sizes, thresholds = [], []
        for j, frame in enumerate(read_clip(config.parent / clip["video"], start + count)):
            if j < start:
                continue
            source_tick += 1
            if (source_tick - 1) % (FPS // fps):
                continue
            if tick % fps == 0:
                wall = native_pixels(corp.render(state(tick // fps), START + tick // fps))
            current = wall.copy()
            current[:, :BAND] = tape(tick, fps)
            if previous is None:
                current[ACTOR] = frame  # included in the initial full layer
            else:
                current[ACTOR] = previous[ACTOR]
                thresholds.append(update_actor(current[ACTOR], frame, args.threshold, args.actor_kb * 1000))
                raw = pixel_records(current, previous)
                sizes.append(wire(raw))
                if args.check:
                    check_update(raw, seq, previous, current, frame, thresholds[-1])
                seq += bool(raw)
            previous = current
            tick += 1
        describe(name, sizes, fps)
        print(f"  first 3 updates (B): {sizes[:3]}, thresholds: {thresholds[:3]}, "
              f"raised: {sum(x > args.threshold for x in thresholds)}, max threshold: {max(thresholds)}")
    if args.check:
        print(f"Replayed {seq} updates in memory. All checks passed.")


if __name__ == "__main__":
    main()
