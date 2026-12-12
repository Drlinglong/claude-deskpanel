"""Live clock and telemetry for the Last Desk Lamp scene."""
import time

from PIL import ImageDraw

from .common import (
    UNPINNED_TAPE_H, UNPINNED_TAPE_Y, agent_rows, hex_rgba, new_layer, num,
    rate, stale, tape_strip, text, text_width,
)

WARM, GOLD, WHITE = '#F5E6D2', '#EDC99C', '#F3F3F8'
META, DIM = '#DDCEC7', '#CBB8AC'
MINT, AMBER = '#B2D9C5', '#FAC084'
RULE = '#564344'

TAPE = {
    'y': UNPINNED_TAPE_Y,
    'h': UNPINNED_TAPE_H,
    'pin': False,
    'strip': lambda state: tape_strip(
        state, GOLD, WHITE, MINT, '#FFAAA7', (29, 21, 27, 255), pin=False
    ),
}


def _clock(layer, draw, weather, lt):
    text(layer, (43, 141), time.strftime('%H:%M', lt), 'garamond', 131, WARM)
    text(layer, (46, 195), time.strftime('%a %d %b', lt).upper(), 'md', 21, GOLD, spacing=1.5)
    draw.line((46, 223, 343, 223), fill=hex_rgba(RULE))
    text(layer, (46, 263), (weather.get('place') or 'Melbourne').upper(),
         'md', 19, GOLD, spacing=1.5)
    temp = num(weather.get('temp_c'), '{:.0f}°')
    text(layer, (43, 335), temp, 'roman', 68, WHITE)
    sky_x = max(163, int(43 + text_width(temp, 'roman', 68) + 14))
    text(layer, (sky_x, 302), weather.get('text') or '--', 'roman', 24, WHITE)
    for x, label, key in ((sky_x, 'HI', 'hi_c'), (sky_x + 91, 'LO', 'lo_c')):
        text(layer, (x, 333), f"{label} {num(weather.get(key), '{:.0f}°')}",
             'md', 18, DIM, spacing=0.7)


def _hardware(layer, draw, sysd):
    for y in (60, 133, 206, 282):
        draw.line((412, y, 1018, y), fill=hex_rgba(RULE))
    cpu, gpu = sysd.get('cpu') or {}, sysd.get('gpu') or {}
    clock = cpu.get('clock_mhz')
    for y, label, dev, detail, mem_label, mem in (
        (112, 'CPU', cpu, num(clock / 1000 if clock is not None else None, '{:.1f} GHz'),
         'RAM', sysd.get('ram_pct')),
        (185, 'GPU', gpu, num(gpu.get('power_w'), '{:.0f} W'), 'VRAM', gpu.get('vram_pct')),
    ):
        text(layer, (412, y - 1), label, 'md', 21, GOLD, spacing=1.2)
        text(layer, (538, y), num(dev.get('load'), '{:.0f}%'), 'md', 34, WHITE)
        temp = num(dev.get('temp_c'), '{:.0f}°C')
        details = (detail, temp) if label == 'CPU' else (temp, detail)
        meta = '    ·    '.join((*details, f"{mem_label} {num(mem, '{:.0f}%')}"))
        text(layer, (665, y - 3), meta, 'md', 18, META, spacing=0.9)

    text(layer, (412, 257), 'NET', 'md', 21, GOLD, spacing=1.2)
    net = sysd.get('net') or {}
    for x, arrow, key in ((537, '↑', 'up_bps'), (764, '↓', 'down_bps')):
        text(layer, (x, 257), arrow, 'sym', 21, GOLD)
        text(layer, (x + 37, 257), rate(net.get(key)), 'md', 22, WHITE, spacing=1.6)


def _agents(layer, draw, state):
    for i, (name, status, words) in enumerate(agent_rows(state)):
        y = 325 + i * 60
        color = {'working': MINT, 'waiting': AMBER, 'idle': WHITE}.get(status, DIM)
        draw.ellipse((413, y - 14, 423, y - 4), fill=hex_rgba(color))
        text(layer, (435, y), name, 'md', 20, META, spacing=1.7)
        text(layer, (596, y), words.capitalize(), 'roman', 31, color)


def render(state: dict, t: float):
    layer = new_layer()
    draw = ImageDraw.Draw(layer)
    _clock(layer, draw, state.get('weather') or {}, time.localtime(t))
    _hardware(layer, draw, {} if stale(state) else state.get('sys') or {})
    _agents(layer, draw, state)
    return layer
