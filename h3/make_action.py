"""Turn a refined H3 action clip into a slot clip that starts and ends exactly on the idle frame.

    python make_action.py corp-actions/point-s101-master.mp4 --crop 776:431:0:69 \
        --idle ../public/h3/corp-s1.mp4 --bg ../public/bg-corp.png --x 0 --w 864 --side right \
        --out ../public/h3/corp-point-graded.mp4

1. crops the chest shot out of the waist-up master and scales it to the idle clip's size,
2. fades from the idle clip's first frame (the key frame the daemon switches on) into the action
   over --fade frames, and back to it at the end, so the hand-over on the panel does not pop,
3. grades it against the static strip with grade.py (which also drops the repeated last frame).
"""
import argparse, subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent


def size(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'stream=width,height',
                          '-of', 'csv=p=0', str(path)], capture_output=True, text=True, check=True).stdout
    return tuple(int(v) for v in out.strip().split(','))


def frames(path, vf, w, h):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('clip', type=Path)
    ap.add_argument('--crop', required=True, help='w:h:x:y of the chest shot in the master')
    ap.add_argument('--idle', type=Path, required=True, help='ungraded idle clip; its first frame is the key')
    ap.add_argument('--bg', type=Path, required=True)
    ap.add_argument('--x', type=int, required=True)
    ap.add_argument('--w', type=int, required=True)
    ap.add_argument('--side', choices=['left', 'right'], default='left')
    ap.add_argument('--fade', type=int, default=6)
    ap.add_argument('--fade-out', type=int, help='frames to fade back at the end (default --fade); longer when the action ends far from the idle pose')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()

    w, h = size(a.idle)
    clip = frames(a.clip, f'crop={a.crop},scale={w}:{h}:flags=lanczos', w, h)
    key = frames(a.idle, r"select='eq(n\,0)'", w, h)[0]
    n = len(clip)
    for i in range(a.fade):
        t = i / a.fade
        clip[i] = (1 - t) * key + t * clip[i]
    out = a.fade_out or a.fade
    for i in range(out):
        t = (i / out) ** 0.7   # ease: settle slowly onto the idle frame
        clip[n - 1 - i] = (1 - t) * key + t * clip[n - 1 - i]
    tmp = a.out.with_name(a.out.stem + '-ungraded.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}',
                            '-r', '24', '-i', '-', '-c:v', 'libx264', '-crf', '12', '-pix_fmt', 'yuv420p', str(tmp)],
                           stdin=subprocess.PIPE)
    enc.stdin.write(clip.clip(0, 255).astype(np.uint8).tobytes())
    enc.stdin.close()
    if enc.wait():
        sys.exit('encoding failed')
    subprocess.run([sys.executable, str(HERE / 'grade.py'), str(tmp), str(a.bg), '--x', str(a.x), '--w', str(a.w),
                    '--side', a.side, '--fixed', '--out', str(a.out)], check=True)
    tmp.unlink()


if __name__ == '__main__':
    main()
