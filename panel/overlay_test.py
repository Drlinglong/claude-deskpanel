"""Over the panel's own looping video: a transparent layer with a clock that ticks every second.
Checks that the layer stays over the video, that alpha works, and that updates keep going."""
import sys
import time
from PIL import Image, ImageDraw, ImageFont
from revc import Panel, W, H

SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 120
BOX = (1330, 300, 1890, 460)  # over the elevators and the window, landscape coordinates
big = ImageFont.truetype('C:/Windows/Fonts/segoeuil.ttf', 72)
mid = ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf', 24)


def card(now: str) -> Image.Image:
    x0, y0, x1, y1 = BOX
    im = Image.new('RGBA', (x1 - x0, y1 - y0), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), 18, fill=(6, 14, 24, 170), outline=(159, 231, 255, 200), width=2)
    d.text((28, 14), now, font=big, fill=(234, 246, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
    d.text((30, 112), 'MELBOURNE  ·  14°C  ·  CLOUDY', font=mid, fill=(232, 135, 95, 255))
    return im


p = Panel()
layer = Image.new('RGBA', (W, H), (0, 0, 0, 0))
layer.paste(card(time.strftime('%H:%M:%S')), BOX[:2])
p.brightness(60)
time.sleep(0.1)
print('full', repr(p.full(layer)), flush=True)
print('status', repr(p.status()), flush=True)
t_end = time.time() + SECONDS
last = ''
while time.time() < t_end:
    now = time.strftime('%H:%M:%S')
    if now != last:
        st = p.patch(card(now), *BOX[:2])
        if 'needReSend:1' in st:
            print(now, 'needReSend -> full layer', flush=True)
            layer.paste(card(now), BOX[:2])
            p.full(layer, prepare=False)
        elif now.endswith('0'):
            print(now, st, flush=True)
        last = now
    time.sleep(0.05)
p.close()
