"""Render what the panel shows into an MP4, offline: no serial port, no daemon.

    ..\\.venv-panel\\Scripts\\python -B record_preview.py --scene corp --seconds 12 --action wave --at 3 \\
        --out ..\\out\\preview-corp.mp4

It composes the same pieces the panel shows: the scene's looping video, the PC-played actor
region (idle, then the action from the next key frame, then idle again), the scene layer drawn by
the scene module once a second, and the scrolling tape. The state is a frozen snapshot of
run/state.json (or --state), so the clock and numbers advance only as the layer is redrawn.
"""
import argparse
import json
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import importlib  # noqa: E402

W, H, FPS = 1920, 480, 24
TAPE_SPEED = 70  # px/s, as in the daemon


def frames(path: Path):
    """Decode a 1920x480 clip to RGB arrays, one at a time."""
    # panel files are stored 480x1920, a quarter turn clockwise (make_panel_video transpose=1): turn back
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', str(path), '-vf', 'transpose=2',
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    size = W * H * 3
    while (buf := p.stdout.read(size)) and len(buf) == size:
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    p.wait()


def over(base: np.ndarray, layer: np.ndarray, y0: int = 0) -> None:
    """Alpha-composite an RGBA array onto an RGB float array in place."""
    a = layer[..., 3:4].astype(np.float32) / 255
    region = base[y0:y0 + layer.shape[0]]
    region[:] = region * (1 - a) + layer[..., :3] * a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scene', default='corp')
    ap.add_argument('--seconds', type=float, default=12)
    ap.add_argument('--action', help='action to trigger, e.g. wave')
    ap.add_argument('--at', type=float, default=3, help='seconds in when the action is requested')
    ap.add_argument('--state', type=Path, help='state JSON (default: run/state.json, frozen)')
    ap.add_argument('--place', help='replace the weather place name shown')
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()

    cfg = tomllib.loads((HERE / 'daemon' / 'config.toml').read_text(encoding='utf-8'))
    entry = cfg['scenes'][a.scene]
    base = HERE / 'daemon'
    idle_path = (base / entry['video']).resolve()
    mod = importlib.import_module(entry.get('module', 'scenes.placeholder'))
    state = json.loads((a.state or base / cfg['state_path']).read_text(encoding='utf-8'))
    if a.place and isinstance(state.get('weather'), dict):
        state['weather']['place'] = a.place
    t0 = float(state.get('ts') or time.time())

    actor = None
    if entry.get('actor_fps'):
        from scenes.corp import SX
        actor = (SX, H - mod.TAPE['h'])       # landscape box the PC covers: x < SX, y < this
    key = entry.get('key')
    act = (entry.get('actions') or {}).get(a.action) if a.action else None
    act_frames = list(frames((base / act['video']).resolve())) if act else []

    idle = list(frames(idle_path))
    n_out = int(a.seconds * FPS)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                            '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-preset', 'slow',
                            '-pix_fmt', 'yuv420p', str(a.out)], stdin=subprocess.PIPE)
    tape = getattr(mod, 'TAPE', None)
    strip = np.asarray(tape['strip'](state).convert('RGBA')) if tape else None
    pin = np.asarray(tape['pin'](state).convert('RGBA')) if tape and tape.get('pin') else None
    layer, layer_sec = None, None
    idle_i, act_i, queued, playing = 0, 0, False, False
    for n in range(n_out):
        t = t0 + n / FPS
        if act and not playing and not queued and n / FPS >= a.at:
            queued = True
        # the actor: idle until a key frame, then the whole action, then idle again (actor.Actor.advance)
        if queued and key and idle_i >= key['first'] and (idle_i - key['first']) % key['every'] == 0:
            queued, playing, act_i = False, True, 0
        if playing:
            actor_px = act_frames[act_i]
            act_i += 1
            if act_i == len(act_frames):
                playing = False
        else:
            actor_px = idle[idle_i]
            idle_i = (idle_i + 1) % len(idle)
        frame = idle[n % len(idle)].astype(np.float32)   # the panel's own loop under everything
        if actor:
            x1, y1 = actor
            frame[:y1, :x1] = actor_px[:y1, :x1]
        elif playing or act_i:
            frame[:] = actor_px                              # device-side action: the clip fills the screen
        if layer_sec != int(t):
            layer_sec = int(t)
            state['ts'] = time.time()    # the snapshot is frozen, not stale: keep the numbers lit
            layer = np.asarray(mod.render(state, t).convert('RGBA'))
        hud = layer.copy()
        if actor:
            hud[:actor[1], :actor[0], 3] = 0                 # the opaque actor replaces the HUD there
        over(frame, hud)
        if strip is not None:
            sw = strip.shape[1]
            cols = (np.arange(W) + int((n / FPS) * TAPE_SPEED)) % sw
            band = strip[:, cols].copy()
            if pin is not None:
                band[:, :pin.shape[1]] = pin
            over(frame, band, tape['y'])
        enc.stdin.write(frame.clip(0, 255).astype(np.uint8).tobytes())
    enc.stdin.close()
    enc.wait()
    print(f'{n_out} frames -> {a.out}')


if __name__ == '__main__':
    main()
