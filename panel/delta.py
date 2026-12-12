"""Stream a 1920x480 video to the rev C panel sending only what changed.

The panel keeps its picture; we keep a copy of what it shows. Each frame, the pixels that differ
from that copy by more than THR become row segments (address + width + BGRA), all in one
UPDATE_BITMAP. Nearby segments merge, so small gaps cost less than a new header.
"""
import subprocess
import sys
import time
import numpy as np
from PIL import Image
from revc import Panel, NATIVE_W, _chunk249

THR = int(sys.argv[2]) if len(sys.argv) > 2 else 10
GAP = 12  # pixels: merge segments closer than this


def native(rgb: np.ndarray) -> np.ndarray:
    # landscape 1920x480 -> native 480x1920 (rotate 270 = rot90 clockwise)
    return np.ascontiguousarray(np.rot90(rgb, k=-1))


def segments(mask: np.ndarray):
    for r in np.nonzero(mask.any(1))[0]:
        cols = np.nonzero(mask[r])[0]
        start = prev = cols[0]
        for c in cols[1:]:
            if c - prev > GAP:
                yield r, start, prev + 1
                start = c
            prev = c
        yield r, start, prev + 1


def send_delta(p: Panel, target: np.ndarray, shown: np.ndarray) -> int:
    mask = (np.abs(target.astype(np.int16) - shown.astype(np.int16)).max(-1) > THR)
    if not mask.any():
        return 0
    bgra = np.concatenate([target[..., ::-1], np.full(target.shape[:2] + (1,), 255, np.uint8)], -1)
    raw = bytearray()
    for r, a, b in segments(mask):
        raw += int(r * NATIVE_W + a).to_bytes(3, 'big')
        raw += int(b - a).to_bytes(2, 'big')
        raw += bgra[r, a:b].tobytes()
        shown[r, a:b] = target[r, a:b]
    size = (len(raw) + 2).to_bytes(3, 'big')
    head = bytes((0xCC, 0xEF, 0x69, 0x00)) + size + b'\x00' * 3 + p.count.to_bytes(4, 'big')
    body = bytearray(_chunk249(bytes(raw))) if len(raw) > 250 else raw
    body += b'\xef\x69'
    p._send(head)
    p._send(bytes(body))
    p._send(bytes((0xCF, 0xEF, 0x69, 0, 0, 0, 1)), read=1024)
    p.count += 1
    return len(raw)


def main():
    src = sys.argv[1]
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, 480, 1920, 3)
    nat = [native(f) for f in frames]
    p = Panel()
    p.full(Image.fromarray(frames[0]))
    shown = nat[0].copy()
    sent, t0 = 0, time.perf_counter()
    loops = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    n = 0
    for _ in range(loops):
        for f in nat[1:]:
            sent += send_delta(p, f, shown)
            n += 1
    dt = time.perf_counter() - t0
    print(f'THR {THR}: {n} frames in {dt:.1f}s = {n/dt:.1f} fps, {sent/n/1024:.0f} KB/frame avg', flush=True)
    p.close()


if __name__ == '__main__':
    main()
