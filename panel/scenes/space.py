"""Scene 3, the observation deck: values projected on the glass. Gauges, the clock and network,
RAM and VRAM on the arcs under the planet, and the agent status as a line of light below the
gauges. Positions follow src/Space.tsx."""
import math
import time
from .common import (START, SPAN, agent_rows, arc, meta_line, new_layer, num, pct, rate, stale, text,
                     text_width)

TEAL, IVORY, GOLD, CORAL = '#86F2E6', '#FFF6E8', '#EAD09A', '#F39A7A'
GR = 58
GAUGES = [('cpu', 1000, 250), ('gpu', 1206, 250)]
TIME = (1104, 98)
PLANET = (1622, 246, 132)
RA0, RSPAN = math.pi * 1.04, math.pi * 0.42
RING = [('ram', PLANET[2] + 58, GOLD), ('vram', PLANET[2] + 80, TEAL)]
LEGEND = (1388, 372, 32)
AGENT_Y = 386


def render(state: dict, t: float):
    L = new_layer()
    sysd = state.get('sys') or {}
    dim = stale(state)
    for key, x, y in GAUGES:
        dev = sysd.get(key) or {}
        arc(L, x, y, GR, START, START + SPAN * pct(dev.get('load')), 6, TEAL)
        text(L, (x, y + 4), num(None if dim else dev.get('load')), 'light', 44, IVORY, 'ms')
        text(L, (x, y + 30), num(dev.get('temp_c'), '{:.0f}°C', ''), 'md', 20, TEAL, 'ms')
        text(L, (x, y + GR + 48), meta_line(dev), 'roman', 20, IVORY, 'ms')

    vals = {'ram': sysd.get('ram_pct'), 'vram': (sysd.get('gpu') or {}).get('vram_pct')}
    for i, (key, r, col) in enumerate(RING):
        arc(L, PLANET[0], PLANET[1], r, RA0, RA0 + RSPAN * pct(vals[key]), 6, col)
        text(L, (LEGEND[0] + 62, LEGEND[1] + i * LEGEND[2] - 2), num(vals[key], '{:.0f}%'), 'roman', 22, IVORY, 'rs')

    lt = time.localtime(t)
    text(L, TIME, time.strftime('%H:%M', lt), 'light', 60, IVORY, 'ms', spacing=2)
    net = sysd.get('net') or {}
    text(L, (TIME[0] - 128, TIME[1] + 50), rate(net.get('up_bps')), 'roman', 20, IVORY)
    text(L, (TIME[0] + 32, TIME[1] + 50), rate(net.get('down_bps')), 'roman', 20, IVORY)

    for i, (name, st, words) in enumerate(agent_rows(state)):
        col = CORAL if st == 'waiting' else (TEAL if st == 'working' else (IVORY if st == 'idle' else '#7D9A97'))
        y = AGENT_Y + i * 28
        nw = text_width(name, 'md', 18, 3)
        ww = text_width(words, 'md', 18, 2)
        x = TIME[0] - (nw + 14 + ww) / 2
        text(L, (x, y), name, 'md', 18, GOLD, spacing=3)
        text(L, (x + nw + 14, y), words, 'md', 18, col, spacing=2)
    return L


from .common import TAPE_H, TAPE_Y, launch_pin, launch_strip  # noqa: E402

TAPE = {"y": TAPE_Y, "h": TAPE_H,
        "strip": lambda s: launch_strip(s, '#86F2E6'),
        "pin": lambda s: launch_pin(s, '#86F2E6')}
