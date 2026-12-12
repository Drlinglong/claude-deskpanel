"""Shared drawing for the scene layers: fonts, soft-shadowed text, gauge arcs, number formats.

Layers are 1920x480 RGBA drawn over the panel's own video. Text gets a blurred dark halo, the
legibility the old TURZX text widgets could not give, so the backgrounds need no dark plates.
Arcs are drawn at 2x and scaled down for clean edges. Angles follow the Remotion scenes:
radians clockwise from 12 o'clock.
"""
import math
import time
from datetime import date
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 480
FONTS = Path(__file__).resolve().parents[2] / 'public' / 'fonts'
FACES = {
    'garamond': 'Garamond3LTStd.otf',
    'light': 'HelveticaNeueLTPro-Lt.otf',
    'roman': 'HelveticaNeueLTPro-Roman.otf',
    'md': 'HelveticaNeueLTPro-Md.otf',
}
START = -math.pi * 0.75
SPAN = math.pi * 1.5


SYMBOLS = 'C:/Windows/Fonts/seguisym.ttf'  # arrows and triangles: Helvetica has none


@lru_cache(maxsize=64)
def font(face: str, size: int) -> ImageFont.FreeTypeFont:
    if face == 'sym':
        return ImageFont.truetype(SYMBOLS, size)
    return ImageFont.truetype(str(FONTS / FACES[face]), size)


def hex_rgba(h: str, a: int = 255) -> tuple:
    h = h.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def new_layer() -> Image.Image:
    return Image.new('RGBA', (W, H), (0, 0, 0, 0))


def text(layer: Image.Image, xy, s: str, face: str, size: int, fill: str, anchor: str = 'ls',
         spacing: float = 0, halo: float = 0.55, halo_color: str = '#050814', blur: float = 3.5):
    """Draw text with a soft dark halo. anchor uses Pillow's codes ('ls' left-baseline,
    'ms' middle-baseline, 'rs' right-baseline). spacing is extra pixels between letters."""
    f = font(face, size)
    x, y = xy
    if spacing:
        widths = [f.getlength(c) + spacing for c in s]
        total = sum(widths) - spacing
        x0 = x - total / 2 if anchor[0] == 'm' else x - total if anchor[0] == 'r' else x
        glyphs, cx = [], x0
        for c, w in zip(s, widths):
            glyphs.append((cx, c))
            cx += w
        anchor = 'l' + anchor[1]
    else:
        glyphs = [(x, s)]
    if halo > 0:
        pad = int(blur * 4)
        mask = Image.new('L', (W, H), 0)
        md = ImageDraw.Draw(mask)
        for gx, g in glyphs:
            md.text((gx, y), g, font=f, fill=255, anchor=anchor, stroke_width=2)
        bbox = mask.getbbox()
        if bbox:
            box = (max(bbox[0] - pad, 0), max(bbox[1] - pad, 0), min(bbox[2] + pad, W), min(bbox[3] + pad, H))
            soft = mask.crop(box).filter(ImageFilter.GaussianBlur(blur))
            soft = soft.point(lambda v: int(min(255, v * 1.6) * halo))
            shade = Image.new('RGBA', soft.size, hex_rgba(halo_color))
            shade.putalpha(soft)
            layer.alpha_composite(shade, box[:2])
    d = ImageDraw.Draw(layer)
    for gx, g in glyphs:
        d.text((gx, y), g, font=f, fill=hex_rgba(fill), anchor=anchor)


def text_width(s: str, face: str, size: int, spacing: float = 0) -> float:
    f = font(face, size)
    return f.getlength(s) + spacing * max(len(s) - 1, 0)


def text_width_cached(*a, **k):
    return text_width(*a, **k)


def _lerp(c0, c1, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c0, c1))


def arc(layer: Image.Image, cx: float, cy: float, r: float, a0: float, a1: float, width: float,
        color: str, color_end: str | None = None, alpha: int = 255):
    """A round-capped arc from a0 to a1 (radians clockwise from 12 o'clock), optionally a gradient."""
    if a1 - a0 < 1e-3:
        return
    S = 2
    pad = int(width) + 4
    size = int(2 * (r + pad))
    tile = Image.new('RGBA', (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    c = size * S / 2
    c0, c1 = hex_rgba(color, alpha), hex_rgba(color_end or color, alpha)
    steps = max(2, int((a1 - a0) / 0.03))
    pts = [(c + r * S * math.sin(a0 + (a1 - a0) * i / steps), c - r * S * math.cos(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    for i in range(steps):
        col = _lerp(c0, c1, i / steps)
        d.line([pts[i], pts[i + 1]], fill=col, width=int(width * S))
    for p, col in ((pts[0], c0), (pts[-1], c1)):  # round caps
        h = width * S / 2
        d.ellipse((p[0] - h, p[1] - h, p[0] + h, p[1] + h), fill=col)
    tile = tile.resize((size, size), Image.LANCZOS)
    layer.alpha_composite(tile, (int(cx - size / 2), int(cy - size / 2)))


def pct(v) -> float:
    try:
        return max(0.0, min(1.0, float(v) / 100))
    except (TypeError, ValueError):
        return 0.0


def num(v, fmt: str = '{:.0f}', none: str = '--') -> str:
    return none if v is None else fmt.format(v)


def rate(bps) -> str:
    if bps is None:
        return '--'
    for unit, k in (('GB/s', 1e9), ('MB/s', 1e6), ('KB/s', 1e3)):
        if bps >= k:
            v = bps / k
            return f'{v:.1f} {unit}' if v < 100 else f'{v:.0f} {unit}'
    return f'{bps:.0f} B/s'


def quote_price(q: dict) -> str:
    p = q.get('price')
    if p is None:
        return '--'
    return f'{p:,.2f}' if p < 1000 else f'{p:,.0f}'


def quote_change(q: dict) -> str:
    c = q.get('chg_pct')
    return '--' if c is None else f'{c:+.2f}%'


def meta_line(dev: dict) -> str:
    parts = []
    if dev.get('clock_mhz'):
        parts.append(f"{dev['clock_mhz'] / 1000:.1f} GHz")
    if dev.get('power_w'):
        parts.append(f"{dev['power_w']:.0f} W")
    return ' · '.join(parts) or ' '


AGENT_WORDS = {'working': 'WORKING', 'waiting': 'NEEDS YOU', 'idle': 'IDLE', 'offline': 'OFFLINE'}


_TOOL_WORDS = [
    (('Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'apply_patch', 'write_file'), 'WRITING FILES'),
    (('Bash', 'PowerShell', 'shell', 'local_shell', 'exec_command', 'unified_exec', 'BashOutput'), 'RUNNING A COMMAND'),
    (('Read', 'Grep', 'Glob', 'LS', 'view_image', 'read_file'), 'READING FILES'),
    (('WebSearch', 'WebFetch', 'web_search', 'web_fetch'), 'SEARCHING THE WEB'),
    (('Agent', 'Task', 'spawn_agent'), 'DELEGATING'),
    (('TodoWrite', 'update_plan'), 'PLANNING'),
    (('Skill',), 'USING A SKILL'),
]


def activity(a: dict | None) -> tuple[str, str]:
    """(state, plain words) for one agent: IDLE, THINKING, WRITING FILES, NEEDS APPROVAL..."""
    a = a or {}
    st = a.get('state') or 'offline'
    if st == 'offline':
        return st, 'OFFLINE'
    if st == 'idle':
        return st, 'IDLE'
    if st == 'waiting':
        return st, 'NEEDS APPROVAL'
    tool = a.get('tool') or ''
    if not tool:
        return st, 'THINKING'
    for names, words in _TOOL_WORDS:
        if tool in names:
            return st, words
    if tool.startswith('mcp__'):
        return st, 'USING ' + tool.split('__')[-1].replace('_', ' ').upper()[:18]
    return st, 'USING ' + tool.upper()[:18]


def agent_rows(state: dict) -> list[tuple[str, str, str]]:
    """[('CLAUDE', state, words), ('CODEX', state, words)], always both, in that order."""
    ag = state.get('agents') or {}
    return [(name.upper(), *activity(ag.get(name))) for name in ('claude', 'codex')]


def agent_line(state: dict) -> tuple[str, str] | None:
    """('CLAUDE · WORKING · Bash', state) for the agent in focus, or None when there is nothing to show."""
    ag = state.get('agents') or {}
    who = ag.get('focus')
    if not who or not ag.get(who):
        return None
    a = ag[who]
    st = a.get('state') or 'offline'
    if st == 'offline':
        return None
    bits = [who.upper(), AGENT_WORDS.get(st, st.upper())]
    if a.get('tool') and st in ('working', 'waiting'):
        bits.append(a['tool'])
    return ' · '.join(bits), st


def usage_line(state: dict) -> str | None:
    ag = state.get('agents') or {}
    who = ag.get('focus') or ('claude' if ag.get('claude') else None)
    a = ag.get(who) if who else None
    if not a:
        return None
    bits = []
    if a.get('five_hour_pct') is not None:
        bits.append(f"5H {a['five_hour_pct']:.0f}%")
    if a.get('seven_day_pct') is not None:
        bits.append(f"7D {a['seven_day_pct']:.0f}%")
    return '  '.join(bits) or None


def stale(state: dict) -> bool:
    return bool(state.get('stale')) or (time.time() - (state.get('ts') or 0) > 15)


# --- the market tape: a news-style band across the whole foot of the screen -----------------
TAPE_H = 55
TAPE_Y = 480 - TAPE_H
UNPINNED_TAPE_Y = 428
UNPINNED_TAPE_H = H - UNPINNED_TAPE_Y
_TS, _TB = 26, 38   # type size and baseline inside the band


def tape_strip(state: dict, accent: str, ink: str = '#F4F1EA', up: str = '#7FE3B0', down: str = '#FF8A7A',
               glass: tuple = (8, 12, 22, 200), *, pin: bool = True) -> Image.Image:
    """One lap of the tape. When ANT is pinned, leave it out of the scrolling strip."""
    if not pin:
        return _unpinned_tape_strip(state, accent, ink, up, down, glass)
    quotes = [q for q in (state.get('quotes') or []) if q.get('sym') != 'ANT']
    items = [(q.get('label') or q.get('sym') or '', quote_price(q), q.get('chg_pct'), q.get('market_open'))
             for q in quotes]
    gap = 64
    widths = []
    for lab, price, chg, _ in items:
        w = text_width(lab, 'md', _TS, 2) + 14 + text_width(price, 'roman', _TS) + 12
        w += 22 + text_width(f'{abs(chg):.2f}%', 'md', _TS - 1) if chg is not None else 0
        widths.append(w + gap)
    total = int(sum(widths)) or 1
    strip = Image.new('RGBA', (max(total, 1), TAPE_H), glass)
    ImageDraw.Draw(strip).line((0, 0, total, 0), fill=hex_rgba(accent, 150), width=1)
    x = 0
    for (lab, price, chg, live), w in zip(items, widths):
        cx = x + gap / 2
        if live:
            ImageDraw.Draw(strip).ellipse((cx - 18, _TB - 15, cx - 9, _TB - 6), fill=hex_rgba(up))
        _strip_text(strip, (cx, _TB), lab, 'md', _TS, accent, 2)
        cx += text_width(lab, 'md', _TS, 2) + 14
        _strip_text(strip, (cx, _TB), price, 'roman', _TS, ink)
        cx += text_width(price, 'roman', _TS) + 12
        if chg is not None:
            col = up if chg >= 0 else down
            _strip_text(strip, (cx, _TB - 1), '▲' if chg >= 0 else '▼', 'sym', 18, col)
            _strip_text(strip, (cx + 22, _TB), f'{abs(chg):.2f}%', 'md', _TS - 1, col)
        x += w
    return strip


def _unpinned_tape_strip(state, accent, ink, up, down, glass):
    quotes = state.get('quotes') or []
    cell_w, baseline = 288, 35
    strip = Image.new('RGBA', (max(1, len(quotes) * cell_w), UNPINNED_TAPE_H), glass)
    d = ImageDraw.Draw(strip)
    d.line((0, 0, strip.width - 1, 0), fill=hex_rgba(accent))
    for i, q in enumerate(quotes):
        x = i * cell_w
        d.line((x + 286, 14, x + 286, 39), fill=hex_rgba('#4A404F'))
        if q.get('market_open'):
            d.ellipse((x + 16, 22, x + 23, 29), fill=hex_rgba(up))
        _strip_text(strip, (x + 32, baseline), q.get('label') or q.get('sym') or '', 'md', 18, accent)
        _strip_text(strip, (x + 120, baseline), quote_price(q), 'md', 20, ink, 0.8)
        change = q.get('chg_pct')
        value = quote_change(q)
        color = ink if change is None else up if change >= 0 else down
        right = x + 270 - text_width(value, 'md', 18, 0.6)
        _strip_text(strip, (right, baseline), value, 'md', 18, color, 0.6)
    return strip


def _strip_text(im, xy, s, face, size, fill, spacing=0):
    d = ImageDraw.Draw(im)
    if not spacing:
        d.text(xy, s, font=font(face, size), fill=hex_rgba(fill), anchor='ls')
        return
    x = xy[0]
    for c in s:
        d.text((x, xy[1]), c, font=font(face, size), fill=hex_rgba(fill), anchor='ls')
        x += font(face, size).getlength(c) + spacing


def tape_pin(state: dict, accent: str) -> Image.Image:
    """The fixed, opaque box at the left of the tape: ANT, always in view."""
    q = next((q for q in (state.get('quotes') or []) if q.get('sym') == 'ANT'), None)
    im = Image.new('RGBA', (330, TAPE_H), hex_rgba(accent))
    if q:
        ink = '#14100C'
        _strip_text(im, (18, _TB), 'ANT', 'md', _TS + 1, ink, 2)
        px = 18 + text_width('ANT', 'md', _TS + 1, 2) + 16
        _strip_text(im, (px, _TB), quote_price(q), 'md', _TS + 1, ink)
        c = q.get('chg_pct')
        if c is not None:
            x = px + text_width(quote_price(q), 'md', _TS + 1) + 12
            _strip_text(im, (x, _TB - 1), '▲' if c >= 0 else '▼', 'sym', 18, ink)
            _strip_text(im, (x + 22, _TB), f'{abs(c):.2f}%', 'md', _TS, ink)
    return im


def _info_strip(items, accent, glass, pin):
    height, baseline = (TAPE_H, _TB) if pin else (UNPINNED_TAPE_H, 35)
    gap = 58 if pin else 48
    size = _TS if pin else 23
    # Keep a fixed-width slot for the changing countdown so the daemon's
    # modulo-based scroll position stays continuous across five-second rebuilds.
    measured = [[(value, color, slot[0] if slot else text_width(value, 'md', size))
                 for value, color, *slot in item] for item in items]
    widths = [math.ceil(sum(width for _, _, width in item)) + gap for item in measured]
    strip = Image.new('RGBA', (sum(widths), height), glass)
    draw = ImageDraw.Draw(strip)
    draw.line((0, 0, strip.width - 1, 0), fill=hex_rgba(accent, 175 if pin else 255))
    x = 0
    for item, width in zip(measured, widths):
        cx = x + gap / 2
        for value, color, advance in item:
            _strip_text(strip, (cx, baseline), value, 'md', size, color)
            cx += advance
        draw.line((x + width - 1, 15, x + width - 1, 39), fill=hex_rgba(accent, 85))
        x += width
    return strip


def _placeholder_strip(message, accent, glass, pin):
    tile = _info_strip([[(message, accent)]], accent, glass, pin)
    strip = Image.new('RGBA', (W - 330 if pin else W, tile.height), glass)
    ImageDraw.Draw(strip).line((0, 0, strip.width - 1, 0), fill=hex_rgba(accent, 175 if pin else 255))
    # Keep the message in view across the full lap, including under the pin.
    tile = tile.crop((0, 0, tile.width - 1, tile.height))
    for x in (0, strip.width // 2):
        strip.paste(tile, (x, 0))
    return strip


def _launch_eta(launch, now, updated):
    if launch.get('webcast_live') is True and updated is not None and 0 <= now - updated < 3600:
        return 'LIVE'
    net = launch.get('net')
    if net is None or net <= now:
        return None
    seconds = math.ceil(net - now)
    hours, remainder = divmod(seconds, 3600)
    if hours >= 24:
        days, hours = divmod(hours, 24)
        return f'T-{days}d {hours:02}h'
    minutes, seconds = divmod(remainder, 60)
    return f'T-{hours}h {minutes:02}m' if hours else f'T-{minutes:02}:{seconds:02}'


def _upcoming_launches(launches, now):
    for launch in launches.get('upcoming') or []:
        eta = _launch_eta(launch, now, launches.get('updated'))
        if eta:
            yield launch, eta


def launch_strip(state: dict, accent: str, ink: str = '#F4F1EA', up: str = '#7FE3B0', down: str = '#FF8A7A',
                 glass: tuple = (8, 12, 22, 232), *, pin: bool = True, pending: str = '#FAC084') -> Image.Image:
    launches = state.get('launches') or {}
    colors = {'Go': up, 'Success': up, 'Failure': down, 'Partial Failure': down}
    rows = list(_upcoming_launches(launches, time.time()))
    rows.extend((launch, None) for launch in launches.get('recent') or [])
    countdown_slot = math.ceil(text_width('T-888d 88h', 'md', _TS if pin else 23))
    items = []
    for launch, eta in rows:
        rocket = (launch.get('rocket') or 'Rocket').upper()
        mission = (launch.get('mission') or '').upper()
        site = ' / '.join(launch[key].upper() for key in ('provider', 'location') if launch.get(key))
        status = launch.get('status') or 'TBD'
        item = [(rocket, accent)]
        for value in (mission, site):
            if value:
                item.extend([('  ·  ', ink), (value, ink)])
        if eta:
            item.extend([('  ·  ', ink), (eta, up if eta == 'LIVE' else ink, countdown_slot)])
        item.extend([('  ·  ', ink), (status.upper(), colors.get(status, pending))])
        items.append(item)
    return (_info_strip(items, accent, glass, pin) if items
            else _placeholder_strip('NO LAUNCH DATA', accent, glass, pin))


def _sky_date(value):
    day = date.fromisoformat(value)
    weekday = ('MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN')[day.weekday()]
    month = ('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')[day.month - 1]
    return f'{weekday} {day.day} {month}'


def sky_strip(state: dict, accent: str, ink: str = '#F4F1EA', glass: tuple = (19, 14, 22, 235),
              *, pin: bool = True) -> Image.Image:
    sky = state.get('sky') or {}
    values = [('SUNRISE', sky.get('sunrise')), ('SUNSET', sky.get('sunset')),
              ('GOLDEN HOUR', sky.get('golden_hour')), ('CIVIL DUSK', sky.get('civil_dusk'))]
    if sky.get('day_length_min') is not None:
        hours, minutes = divmod(sky['day_length_min'], 60)
        values.append(('DAY', f'{hours}h {minutes:02}m'))
    if sky.get('moon_phase'):
        phase = sky['moon_phase'].upper()
        illumination = sky.get('moon_illumination')
        values.append(('MOON', f'{phase} {illumination}%' if illumination is not None else phase))
    values.extend([('MOONRISE', sky.get('moonrise')), ('MOONSET', sky.get('moonset'))])
    for label, key in (('FULL MOON', 'next_full_moon'), ('NEW MOON', 'next_new_moon')):
        if sky.get(key):
            values.append((label, _sky_date(sky[key])))
    values.extend([('CIVIL DAWN', sky.get('civil_dawn')), ('SOLAR NOON', sky.get('solar_noon'))])
    items = [[(label + '  ', accent), (value, ink)] for label, value in values if value]
    return (_info_strip(items, accent, glass, pin) if items
            else _placeholder_strip('NO SKY DATA', accent, glass, pin))


def _info_pin(accent, background):
    image = Image.new('RGBA', (330, TAPE_H), hex_rgba(background))
    ImageDraw.Draw(image).line(((0, 0), (329, 0), (329, TAPE_H - 1)), fill=hex_rgba(accent))
    return image


def launch_pin(state: dict, accent: str) -> Image.Image:
    image = _info_pin(accent, '#08131D')
    launches = state.get('launches') or {}
    upcoming = list(_upcoming_launches(launches, time.time()))
    launch, eta = min(upcoming, key=lambda item: item[1] != 'LIVE', default=({}, None))
    _strip_text(image, (17, 20), 'NEXT LAUNCH', 'md', 18, accent, 1.2)
    if eta is None:
        _strip_text(image, (17, 44), 'NO SCHEDULE', 'md', 22, '#E0E9F0')
        return image
    rocket = (launch.get('rocket') or 'Rocket').upper()
    eta_x = 313 - text_width(eta, 'md', 22)
    while text_width(rocket, 'md', 22) > eta_x - 30:
        rocket = rocket[:-2].rstrip() + '…'
    _strip_text(image, (17, 44), rocket, 'md', 22, '#F4F1EA')
    _strip_text(image, (eta_x, 44), eta, 'md', 22, '#7FE3B0' if eta == 'LIVE' else '#F4F1EA')
    return image


def _moon_disc(illumination, waxing, accent):
    diameter, scale = 34, 4
    size = diameter * scale
    disc = Image.new('RGBA', (size, size))
    draw = ImageDraw.Draw(disc)
    draw.ellipse((0, 0, size - 1, size - 1), fill=hex_rgba('#37303F'))
    radius = (size - 2) / 2
    # Scale the terminator's horizontal radius to match the illuminated area.
    # In the Southern Hemisphere the bright limb is on the left while waxing.
    direction = 1 if waxing else -1
    for y in range(1, size - 1):
        half_chord = math.sqrt(max(0, radius**2 - (y - radius)**2))
        limb = radius - direction * half_chord
        terminator = radius + direction * (2 * illumination - 1) * half_chord
        if illumination > 0:
            draw.line((limb, y, terminator, y), fill=hex_rgba(accent))
    draw.ellipse((0, 0, size - 1, size - 1), outline=hex_rgba(accent), width=scale)
    return disc.resize((diameter, diameter), Image.LANCZOS)


def moon_pin(state: dict, accent: str) -> Image.Image:
    image = _info_pin(accent, '#1D1721')
    sky = state.get('sky') or {}
    phase = sky.get('moon_phase')
    if phase:
        image.alpha_composite(_moon_disc(pct(sky.get('moon_illumination')), sky.get('moon_waxing'), accent), (15, 10))
    _strip_text(image, (62 if phase else 17, _TB), phase.upper() if phase else 'NO MOON DATA',
                'md', 25, '#FFF2DD')
    return image
