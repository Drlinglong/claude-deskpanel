"""Live telemetry for the Frontier orbital watch station."""
import time

from PIL import ImageDraw

from .common import (
    UNPINNED_TAPE_H, UNPINNED_TAPE_Y, agent_rows, hex_rgba, launch_strip, new_layer, num,
    pct, rate, stale, text, text_width,
)

LILAC, WHITE, DIM = '#C9BCFA', '#F3F3F8', '#AEB4C8'
MINT, AMBER = '#B2D9C5', '#FAC084'
RULE = '#454156'

TAPE = {
    'y': UNPINNED_TAPE_Y,
    'h': UNPINNED_TAPE_H,
    'pin': False,
    'strip': lambda state: launch_strip(
        state, LILAC, WHITE, MINT, '#FFAAA7', (18, 20, 32, 255), pin=False, pending=AMBER
    ),
}


def _clock(layer, draw, weather, lt):
    place = (weather.get('place') or 'Melbourne').upper()
    text(layer, (42, 54), place, 'md', 20, LILAC, spacing=1.5)
    text(layer, (33, 172), time.strftime('%H:%M', lt), 'roman', 116, WHITE)
    text(layer, (43, 209), time.strftime('%a %d %b', lt).upper(), 'md', 20, WHITE, spacing=1.5)
    draw.line((43, 237, 281, 237), fill=hex_rgba(RULE))
    temp = num(weather.get('temp_c'), '{:.0f}°')
    text(layer, (41, 315), temp, 'roman', 73, WHITE)
    sky = weather.get('text') or '--'
    sky_x = max(159, int(41 + text_width(temp, 'roman', 73) + 10))
    text(layer, (sky_x, 309), sky, 'roman', 24, WHITE)
    for x, label, key in ((44, 'HI', 'hi_c'), (153, 'LO', 'lo_c')):
        text(layer, (x, 357), f"{label} {num(weather.get(key), '{:.0f}°')}",
             'md', 18, DIM, spacing=1.2)


def _agents(layer, draw, state):
    text(layer, (1016, 46), 'AGENT ACTIVITY', 'md', 20, LILAC, spacing=1.5)
    for y in (62, 207):
        draw.line((1016, y, 1878, y), fill=hex_rgba(RULE))
    for i, (name, status, words) in enumerate(reversed(agent_rows(state))):
        y = 113 + 55 * i
        color = {'working': MINT, 'waiting': AMBER, 'idle': WHITE}.get(status, DIM)
        draw.ellipse((1018, y - 15, 1028, y - 5), fill=hex_rgba(color))
        text(layer, (1042, y), name, 'md', 24, WHITE)
        text(layer, (1262, y), words.capitalize(), 'roman', 34, color)
        if status == 'waiting':
            draw.rectangle((1855, y - 33, 1858, y + 2), fill=hex_rgba(AMBER))


def _hardware(layer, draw, sysd):
    cpu, gpu = sysd.get('cpu') or {}, sysd.get('gpu') or {}
    clock = cpu.get('clock_mhz')
    cpu_meta = (num(clock / 1000 if clock is not None else None, '{:.1f} GHz'),
                num(cpu.get('temp_c'), '{:.0f}°C'))
    gpu_meta = (num(gpu.get('temp_c'), '{:.0f}°C'), num(gpu.get('power_w'), '{:.0f} W'))
    for x, label, dev, meta, mem_label, mem in (
        (1016, 'CPU', cpu, cpu_meta, 'RAM', sysd.get('ram_pct')),
        (1323, 'GPU', gpu, gpu_meta, 'VRAM', gpu.get('vram_pct')),
    ):
        text(layer, (x, 246), label, 'md', 21, LILAC, spacing=1.1)
        load = num(dev.get('load'))
        text(layer, (x - 3, 318), load, 'roman', 71, WHITE)
        text(layer, (x - 3 + text_width(load, 'roman', 71) + 7, 315), '%', 'roman', 28, DIM)
        text(layer, (x, 351), '    ·    '.join(meta), 'md', 19, WHITE, spacing=0.9)
        text(layer, (x, 388), mem_label, 'md', 19, DIM)
        text(layer, (x + 209, 389), num(mem, '{:.0f}%'), 'md', 19, WHITE, 'rs', spacing=0.8)
        draw.rounded_rectangle((x, 399, x + 208, 403), radius=2, fill=hex_rgba('#3B3B51'))
        fill_width = round(209 * pct(mem))
        if fill_width:
            draw.rounded_rectangle((x, 399, x + fill_width - 1, 403), radius=2, fill=hex_rgba(LILAC))

    text(layer, (1624, 246), 'NETWORK', 'md', 21, LILAC, spacing=1.1)
    net = sysd.get('net') or {}
    for y, arrow, key in ((301, '↑', 'up_bps'), (361, '↓', 'down_bps')):
        value, _, unit = rate(net.get(key)).partition(' ')
        text(layer, (1623, y), arrow, 'sym', 23, MINT)
        text(layer, (1665, y), value, 'md', 32, WHITE, spacing=2)
        text(layer, (1763, y), unit, 'md', 18, DIM, spacing=0.8)


def render(state: dict, t: float):
    layer = new_layer()
    draw = ImageDraw.Draw(layer)
    _clock(layer, draw, state.get('weather') or {}, time.localtime(t))
    _agents(layer, draw, state)
    _hardware(layer, draw, {} if stale(state) else state.get('sys') or {})
    return layer
