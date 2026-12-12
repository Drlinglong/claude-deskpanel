"""Fit an H3 clip to the static strip so the seam disappears.

- scales the clip to its slot on the 1920x480 strip,
- per frame and per row, shifts the colour so the clip's left sky columns match the
  static background under them (VAE decoding shifts colours by a few levels),
- drops the last frame, which repeats the first, so the clip loops cleanly.

    python grade.py IN.mp4 BG.png --x 1056 --w 864 --out OUT.mp4
"""
import argparse, subprocess
from pathlib import Path
import numpy as np
from PIL import Image

FF = next(Path('J:/ffmpeg').glob('*/bin'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('clip', type=Path)
    ap.add_argument('bg', type=Path)
    ap.add_argument('--x', type=int, required=True)
    ap.add_argument('--w', type=int, required=True)
    ap.add_argument('--h', type=int, default=480)
    ap.add_argument('--y', type=int, default=0)
    ap.add_argument('--probe', type=int, default=80, help='width of the strip used for matching')
    ap.add_argument('--side', choices=['left', 'right'], default='left', help='which edge of the clip meets the static background')
    ap.add_argument('--fixed', action='store_true',
                    help='use the first frame\'s offsets for every frame (action clips: a hand reaching into the probe would skew them)')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()

    ref = np.asarray(Image.open(a.bg).convert('RGB'), np.float32)[a.y:a.y + a.h, a.x:a.x + a.w]
    probe = slice(0, a.probe) if a.side == 'left' else slice(a.w - a.probe, a.w)

    dec = subprocess.Popen([FF / 'ffmpeg.exe', '-v', 'error', '-i', a.clip, '-vf', f'scale={a.w}:{a.h}:flags=lanczos',
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen([FF / 'ffmpeg.exe', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                            '-s', f'{a.w}x{a.h}', '-r', '24', '-i', '-', '-c:v', 'libx264', '-crf', '12',
                            '-preset', 'slow', '-pix_fmt', 'yuv420p', a.out], stdin=subprocess.PIPE)
    size = a.w * a.h * 3
    frames = []
    while (buf := dec.stdout.read(size)) and len(buf) == size:
        frames.append(np.frombuffer(buf, np.uint8).reshape(a.h, a.w, 3))
    frames = frames[:-1]  # last frame == first frame
    k = np.ones(21) / 21
    def offsets(f):
        # median over the probe columns ignores the odd moving strand of hair
        off = np.median(ref[:, probe] - f[:, probe].astype(np.float32), axis=1)
        return np.stack([np.convolve(np.pad(off[:, c], 10, mode='edge'), k, 'valid') for c in range(3)], 1)
    fixed = offsets(frames[0]) if a.fixed else None
    for f in frames:
        off = fixed if a.fixed else offsets(f)
        g = np.clip(f.astype(np.float32) + off[:, None, :], 0, 255).astype(np.uint8)
        enc.stdin.write(g.tobytes())
    enc.stdin.close()
    enc.wait()
    print(f'{len(frames)} frames -> {a.out}')


if __name__ == '__main__':
    main()
