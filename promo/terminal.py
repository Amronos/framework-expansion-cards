"""Draws the laptop screen for every frame of the laptop shots, using the firmware's real output format."""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/build/term"
os.makedirs(OUT, exist_ok=True)
FPS, FIRST, LAST = 30, 419, 782
W, H, SIZE, LEAD, X, Y = 1500, 1000, 92, 132, 92, 84
font = ImageFont.truetype(f"{HERE}/build/fonts/mono.ttf", SIZE)
font.set_variation_by_axes([600])

DIM, TEXT, HOT = (92, 100, 112), (205, 212, 222), (85, 180, 255)
events = [(17 + i, "0 found", DIM) for i in range(7)] + [(24 + i, "0x76 1 found", HOT) for i in range(3)]

for f in range(FIRST, LAST):
    t = f / FPS
    im = Image.new("RGB", (W, H), (9, 11, 15))
    d = ImageDraw.Draw(im)
    lines = [("$ pio device monitor", TEXT, 1)] + [(s, c, t - at) for at, s, c in events if t >= at]
    lines = lines[-6:]
    for i, (s, c, age) in enumerate(lines):
        y = Y + i * LEAD
        if c == HOT:
            flash = max(0.0, 1 - age)
            if flash:
                d.rounded_rectangle((X - 34, y - 12, X + d.textlength(s, font) + 34, y + SIZE + 28), 20,
                                    fill=tuple(int(9 + (v - 9) * 0.45 * flash) for v in HOT))
            head = "0x76"
            d.text((X, y), head, HOT, font)
            d.text((X + d.textlength(head + " ", font), y), s[5:], TEXT, font)
        else:
            d.text((X, y), s, c, font)
    if int(t * 2) % 2 == 0:
        y = Y + len(lines) * LEAD
        d.rectangle((X, y + 8, X + 52, y + SIZE + 14), fill=TEXT)
    im.save(f"{OUT}/{f:04d}.png")
print("terminal frames", LAST - FIRST, file=sys.stderr)
