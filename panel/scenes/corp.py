"""Scene 2, the tower lobby: a large wall screen carries the values. Header: screen name and
weather. Middle: CPU, GPU, clock and network in three columns. Lower band: which agent is at work,
in large type, with its 5-hour and 7-day quota bars. The markets run on the tape across the foot
of the panel. Positions follow src/Corp.tsx."""
import time
from PIL import ImageDraw
from .common import agent_rows, hex_rgba, new_layer, num, rate, stale, text, text_width

CYAN, WHITE, CLAY, DIM = '#9FE7FF', '#EAF6FF', '#E8875F', '#7E95A8'
WAIT = '#FFB25C'
SX, SY, SW, SH = 836, 16, 800, 404
COLS = [SX + 34, SX + 302, SX + 566]
VAL_Y = SY + 178       # baseline of the big figures
META_Y = SY + 240      # temperature / network line under the activity bars
LABEL_Y = SY + 92      # the CPU / GPU / TIME labels (drawn in the video)
SPLIT = SY + 262       # top of the agent band
HALO = 0.25  # the screen is dark already
# the wall screen's name, top left; change freely (no re-render needed)
TITLE = 'OPERATIONS · 47F'


def _header(L, state, lt):
    """The screen's name at the left; today's weather (now, sky, high, low) at the right.
    The date sits in the TIME cell. If the weather line would reach the name, the sky word goes first."""
    text(L, (SX + 34, SY + 36), TITLE, 'md', 20, CYAN, spacing=5, halo=HALO)
    title_end = SX + 34 + text_width(TITLE, 'md', 20, 5)
    w = state.get('weather') or {}
    if w.get('temp_c') is None:
        return
    place = (w.get('place') or '').upper()
    parts = [(place, 'md', CYAN, 2), (f"{w['temp_c']:.0f}°", 'roman', WHITE, 0),
             ((w.get('text') or '').upper(), 'md', CLAY, 2),
             (f"HI {num(w.get('hi_c'))}°  LO {num(w.get('lo_c'))}°", 'roman', WHITE, 0)]
    for drop in (None, 0, 2):          # shed the place name, then the sky word, until it fits
        if drop is not None:
            parts = [p for i, p in enumerate(parts) if p[0] != ([place, None, (w.get('text') or '').upper()][drop])]
        widths = [text_width(s, f, 20, sp) for s, f, _, sp in parts]
        x = SX + SW - 34 - sum(widths) - 18 * (len(parts) - 1)
        if x >= title_end + 30:
            break
    for (s, f, col, sp), wd in zip(parts, widths):
        text(L, (x, SY + 36), s, f, 20, col, spacing=sp, halo=HALO)
        x += wd + 18


def _agent(L, state, t):
    """Two rows, Claude then Codex: a status light, the name, and what it is doing in plain words."""
    d = ImageDraw.Draw(L)
    for i, (name, st, words) in enumerate(agent_rows(state)):
        y = SPLIT + 58 + i * 58
        col = {'working': CYAN, 'waiting': WAIT, 'idle': WHITE}.get(st, DIM)
        if st == 'working':
            k = 0.6 + 0.4 * abs(((t * 0.8 + i * 0.5) % 2) - 1)
        elif st == 'waiting':
            k = 1.0 if int(t * 2) % 2 == 0 else 0.25
        else:
            k = 0.8 if st == 'idle' else 0.45
        x0, r, cy = SX + 34, 10, y - 12
        d.ellipse((x0 - 3, cy - r - 3, x0 + 2 * r + 3, cy + r + 3), fill=hex_rgba(col, int(60 * k)))
        d.ellipse((x0 + 2, cy - r + 2, x0 + 2 * r - 2, cy + r - 2), fill=hex_rgba(col, int(255 * k)))
        text(L, (x0 + 40, y), name, 'md', 24, CYAN if st != 'offline' else DIM, spacing=5, halo=HALO)
        text(L, (x0 + 210, y + 2), words, 'roman', 38, col, spacing=1, halo=HALO)


def render(state: dict, t: float):
    L = new_layer()
    sysd = state.get('sys') or {}
    dim = stale(state)
    lt = time.localtime(t)
    _header(L, state, lt)
    for key, x in (('cpu', COLS[0]), ('gpu', COLS[1])):
        dev = sysd.get(key) or {}
        v = num(None if dim else dev.get('load'))
        text(L, (x, VAL_Y), v, 'roman', 84, WHITE, halo=HALO)
        text(L, (x + text_width(v, 'roman', 84) + 6, VAL_Y), '%', 'roman', 36, WHITE, halo=HALO)
        bits = []
        if key == 'cpu' and dev.get('clock_mhz') is not None:
            bits.append(f"{dev['clock_mhz'] / 1000:.1f} GHz")
        if dev.get('temp_c') is not None:
            bits.append(f"{dev['temp_c']:.0f}°C")
        if key == 'gpu' and dev.get('power_w') is not None:
            bits.append(f"{dev['power_w']:.0f} W")
        # memory in the cell's top-right corner, on the label row, a size up from the meta line
        mem = sysd.get('ram_pct') if key == 'cpu' else dev.get('vram_pct')
        if mem is not None:
            right = (COLS[1] if key == 'cpu' else COLS[2]) - 30 - 20
            text(L, (right, LABEL_Y), f"{'RAM' if key == 'cpu' else 'VRAM'} {mem:.0f}%", 'md', 23, CYAN, 'rs',
                 spacing=1, halo=HALO)
        text(L, (x, META_Y), '  ·  '.join(bits), 'md', 20, CYAN, halo=HALO)
    text(L, (COLS[2], VAL_Y), time.strftime('%H:%M', lt), 'roman', 76, WHITE, halo=HALO)
    # the date in the TIME cell's top-right corner, like RAM and VRAM in theirs
    text(L, (SX + SW - 34, LABEL_Y), time.strftime('%a %d %b', lt).upper(), 'md', 19, CYAN, 'rs', halo=HALO)
    net = sysd.get('net') or {}
    x = COLS[2]
    for arrow, v in (('↑', net.get('up_bps')), ('↓', net.get('down_bps'))):
        text(L, (x, META_Y), arrow, 'sym', 20, CYAN, halo=HALO)
        text(L, (x + 18, META_Y), rate(v), 'md', 20, CYAN, halo=HALO)
        x += 18 + text_width(rate(v), "md", 20) + 16
    _agent(L, state, t)
    return L


from .common import TAPE_H, TAPE_Y, tape_pin, tape_strip  # noqa: E402

TAPE = {"y": TAPE_Y, "h": TAPE_H,
        "strip": lambda s: tape_strip(s, '#E8875F'),
        "pin": lambda s: tape_pin(s, '#E8875F')}
