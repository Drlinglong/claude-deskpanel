"""Scene 1, Dusk: values in the armillary dials, the clock with the weather under it, and the
agent status written small on the lake. Positions follow src/layout.ts and src/DuskUI.tsx."""
import time
from .common import (START, SPAN, agent_rows, arc, meta_line, new_layer, num, pct, rate, stale, text,
                     )

CREAM, GOLD, WARM, CORAL = '#F6EEE2', '#EBC88E', '#F3B98F', '#E07A55'
DIALS = [('cpu', 300, 178, 56), ('gpu', 800, 164, 56)]
MINI = [('ram', 548, 232, 34), ('vram', 1060, 214, 34)]
TIME = (1335, 118)
NET = (1232, 192, 118)
WEATHER_Y = 240
AGENT = (44, 374)


def render(state: dict, t: float):
    L = new_layer()
    sysd = state.get('sys') or {}
    dim = stale(state)
    for key, x, y, r in DIALS:
        dev = sysd.get(key) or {}
        arc(L, x, y, r, START, START + SPAN * pct(dev.get('load')), 6, GOLD, CORAL)
        text(L, (x, y + 4), num(None if dim else dev.get('load')), 'light', 46, CREAM, 'ms')
        text(L, (x, y + 30), num(dev.get('temp_c'), '{:.0f}°C', ''), 'md', 20, WARM, 'ms')
        text(L, (x, y + r + 50), meta_line(dev), 'roman', 20, CREAM, 'ms')
    mini = {'ram': sysd.get('ram_pct'), 'vram': (sysd.get('gpu') or {}).get('vram_pct')}
    for key, x, y, r in MINI:
        arc(L, x, y, r, START, START + SPAN * pct(mini[key]), 4, GOLD, CORAL)
        text(L, (x, y + 8), num(mini[key]), 'roman', 24, CREAM, 'ms')

    lt = time.localtime(t)
    text(L, TIME, time.strftime('%H:%M', lt), 'garamond', 64, CREAM, 'ms', spacing=2)
    text(L, (TIME[0], TIME[1] + 38), time.strftime('%A  %d %b', lt).upper(), 'md', 20, GOLD, 'ms', spacing=4)
    net = sysd.get('net') or {}
    text(L, (NET[0] + 20, NET[1]), rate(net.get('up_bps')), 'roman', 20, CREAM)
    text(L, (NET[0] + NET[2] + 20, NET[1]), rate(net.get('down_bps')), 'roman', 20, CREAM)

    w = state.get('weather') or {}
    if w.get('temp_c') is not None:
        deg = f"{w['temp_c']:.0f}°"
        sky = (w.get('text') or '').upper()
        hl = f"HI {num(w.get('hi_c'))}°  LO {num(w.get('lo_c'))}°"
        # "19°  CLOUDY · H 21° L 12°" centred under the clock, the temperature in the clock's face
        from .common import text_width
        wd, ws, wh = text_width(deg, 'garamond', 34), text_width(sky, 'md', 18, 3), text_width(hl, 'roman', 18)
        total = wd + 14 + ws + 16 + wh
        x = TIME[0] - total / 2
        text(L, (x, WEATHER_Y + 6), deg, 'garamond', 34, CREAM)
        text(L, (x + wd + 14, WEATHER_Y), sky, 'md', 18, GOLD, spacing=3)
        text(L, (x + wd + 14 + ws + 16, WEATHER_Y), hl, 'roman', 18, CREAM)

    from PIL import ImageDraw
    d = ImageDraw.Draw(L)
    for i, (name, st, words) in enumerate(agent_rows(state)):
        x, y = AGENT[0], AGENT[1] + i * 32
        dot = {'waiting': CORAL, 'working': GOLD, 'idle': CREAM}.get(st, '#8A8070')
        pulse = (0.55 + 0.45 * (int(t) % 2)) if st == 'waiting' else (1.0 if st != 'offline' else 0.5)
        d.ellipse((x, y - 13, x + 11, y - 2), fill=tuple(int(c) for c in bytes.fromhex(dot[1:])) + (int(255 * pulse),))
        text(L, (x + 22, y), name, 'md', 20, GOLD, spacing=3)
        text(L, (x + 150, y), words, 'md', 20, CREAM if st != 'offline' else '#A89F90', spacing=2)
    return L


from .common import TAPE_H, TAPE_Y, moon_pin, sky_strip  # noqa: E402

TAPE = {"y": TAPE_Y, "h": TAPE_H,
        "strip": lambda s: sky_strip(s, '#EBC88E'),
        "pin": lambda s: moon_pin(s, '#EBC88E')}
