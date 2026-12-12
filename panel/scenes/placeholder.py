"""Placeholder layer until Claude's scene layers land: a translucent card with the time and two numbers."""
import time
from PIL import Image, ImageDraw, ImageFont

_big = ImageFont.truetype('C:/Windows/Fonts/segoeuil.ttf', 64)
_mid = ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf', 22)


def render(state: dict, t: float) -> Image.Image:
    im = Image.new('RGBA', (1920, 480), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((1330, 300, 1890, 460), 18, fill=(6, 14, 24, 170))
    d.text((1358, 312), time.strftime('%H:%M:%S', time.localtime(t)), font=_big, fill=(234, 246, 255, 255))
    cpu = (state.get('sys') or {}).get('cpu') or {}
    w = state.get('weather') or {}
    d.text((1360, 412), f"CPU {cpu.get('load') or 0:.0f}%   {w.get('place') or ''} {w.get('temp_c') or '--'}°C",
           font=_mid, fill=(232, 135, 95, 255))
    return im
