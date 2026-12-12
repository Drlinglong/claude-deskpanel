"""Turn a 1920x480 seamless loop into the file the panel plays itself.

The panel's player pauses for a moment each time it reopens the file, so:
- the file starts at the calmest frame of the loop (the pause lands on a still picture), and
- holds several laps (the pause comes once a minute instead of every 10 s).
Output: 480x1920 (rotated a quarter turn clockwise, as the panel's landscape), H.264 yuv420p 24 fps, no audio.

usage: python make_panel_video.py IN.mp4 OUT.mp4 --start 234 --laps 6
"""
import argparse
import subprocess

ap = argparse.ArgumentParser()
ap.add_argument('src')
ap.add_argument('out')
ap.add_argument('--start', type=int, default=0, help='first frame of the loop to play')
ap.add_argument('--laps', type=int, default=6)
ap.add_argument('--crf', type=int, default=21)
ap.add_argument('--even', action='store_true',
                help='drop frames where the clip slows down (an H3 loop eases out before it returns to its key '
                     'frame), so motion runs at an even pace across the seam; also picks --start')
ap.add_argument('--x', type=int, default=0, help='left edge of the moving clip, for --even')
ap.add_argument('--w', type=int, default=864, help='width of the moving clip, for --even')
a = ap.parse_args()

n = int(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries',
                        'stream=nb_read_frames', '-of', 'csv=p=0', a.src], capture_output=True, text=True).stdout.strip().strip(','))
src_label = '[0:v]'
pre = ''
start = a.start
if a.even:
    import numpy as np
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', a.src, '-vf', f'crop={a.w}:480:{a.x}:0,scale={a.w // 2}:240',
                          '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, 240, a.w // 2).astype(np.int16)
    n = len(f)
    d = np.array([np.abs(f[(i + 1) % n] - f[i]).mean() for i in range(n)])  # motion i -> i+1
    step = 0.6 * float(np.median(d))
    # begin the walk at the busiest frame so the slow stretch is met whole
    first = int(np.argmax(d))
    keep, acc = [], step
    for k in range(n):
        i = (first + k) % n
        if acc >= step:
            keep.append(i)
            acc = 0.0
        acc += d[i]
    keep = sorted(keep)
    dropped = sorted(set(range(n)) - set(keep))
    if dropped:
        cond = '+'.join(f'eq(n\\,{i})' for i in dropped)
        pre = f"[0:v]select='not({cond})',setpts=N/24/TB[cut];"
        src_label = '[cut]'
    # after the cut, start on the stillest remaining step (the panel pauses there when it reopens the file)
    kd = [sum(d[keep[j]:keep[(j + 1) % len(keep)]]) if keep[(j + 1) % len(keep)] > keep[j] else d[keep[j]]
          for j in range(len(keep))]
    start = int(np.argmin(kd))
    print(f'even pace: dropped {len(dropped)} of {n} frames {dropped}; start at kept frame {start} (source {keep[start]})')
    n = len(keep)
s = start % n
# frames s..n-1 then 0..s-1, repeated laps times
vf = pre + (f"{src_label}split=2[a][b];[a]trim=start_frame={s},setpts=PTS-STARTPTS[x];"
      f"[b]trim=end_frame={s},setpts=PTS-STARTPTS[y];[x][y]concat=n=2:v=1[lap];"
      f"[lap]loop=loop={a.laps - 1}:size={n}:start=0,setpts=N/24/TB,transpose=1,setsar=1[v]")
if s == 0:
    vf = pre + f"{src_label}loop=loop={a.laps - 1}:size={n}:start=0,setpts=N/24/TB,transpose=1,setsar=1[v]"
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.src, '-filter_complex', vf, '-map', '[v]', '-c:v', 'libx264',
                '-crf', str(a.crf), '-preset', 'slow', '-pix_fmt', 'yuv420p', '-an', '-movflags', '+faststart', a.out],
               check=True)
print(a.out, n * a.laps, 'frames')
