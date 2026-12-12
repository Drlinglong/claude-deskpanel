"""Measure how fast the panel takes real, changing frames: whole frames, then boxes of a few sizes."""
import sys
import time
from pathlib import Path
from PIL import Image
from revc import Panel

frames = [Image.open(p).convert('RGB') for p in sorted(Path(sys.argv[1]).glob('*.png'))]
p = Panel()
print('panel', p.id, flush=True)
p.brightness(60)

n = len(frames)
t = time.perf_counter()
for i in range(n):
    p.full(frames[i])
dt = (time.perf_counter() - t) / n
print(f'full 1920x480: {dt*1000:.0f} ms/frame = {1/dt:.1f} fps', flush=True)

for (w, h) in [(864, 480), (640, 240), (400, 120)]:
    t = time.perf_counter()
    for i in range(n):
        p.patch(frames[i].crop((0, 0, w, h)), 0, 0)
    dt = (time.perf_counter() - t) / n
    print(f'box {w}x{h}: {dt*1000:.0f} ms = {1/dt:.1f} fps', flush=True)

p.full(frames[0])
p.close()
