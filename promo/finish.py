"""Adds bloom, vignette, grain and captions to the rendered frames, then encodes with the sound."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
B = f"{HERE}/build"
FPS, FRAMES, S = 30, 900, 1080


def font(size, weight):
    f = ImageFont.truetype(f"{B}/fonts/inter.ttf", size)
    f.set_variation_by_axes([32, weight])
    return f


BIG, CAPTION, SMALL = font(92, 700), font(64, 650), font(34, 500)
WHITE, SOFT = (245, 246, 248), (176, 184, 196)
yy, xx = np.mgrid[0:S, 0:S] / (S - 1) - 0.5
VIGNETTE = (1 - 0.55 * np.clip(np.sqrt(xx ** 2 + yy ** 2) - 0.38, 0, 1) ** 1.3)[..., None].astype(np.float32)


def ease(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 4


def text(layer, s, xy, f, color, age, left, anchor="ls"):
    """Slides up and fades in at age 0, fades out as `left` reaches 0."""
    k, out = ease(age / 0.45), min(1.0, max(0.0, left / 0.2))
    if k * out <= 0:
        return
    ImageDraw.Draw(layer).text((xy[0], xy[1] + 26 * (1 - k)), s, (*color, int(255 * k * out)), f, anchor)


def captions(im, t):
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    text(layer, "SPI + UART", (64, S - 72), CAPTION, WHITE, t - 17.1, 19.3 - t)
    text(layer, "I2C", (S - 64, S - 72), CAPTION, WHITE, t - 20.05, 21 - t, "rs")
    text(layer, "Serial card", (62, S - 112), BIG, WHITE, t - 26.5, 9)
    text(layer, "for Framework Laptop", (67, S - 60), SMALL, SOFT, t - 26.75, 9)
    if layer.getbbox():
        shadow = Image.new("RGBA", im.size, (0, 0, 0, 0))
        shadow.putalpha(layer.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda a: int(a * 0.7)))
        im = Image.alpha_composite(Image.alpha_composite(im.convert("RGBA"), shadow), layer).convert("RGB")
    return im


def frame(i):
    t = i / FPS
    im = Image.open(f"{B}/frames/{i:04d}.png").convert("RGB")
    a = np.asarray(im, np.float32) / 255
    hot = np.clip(a - 0.72, 0, 1) * np.clip((a.max(2) - a.min(2)) * 2.2, 0.1, 1)[..., None]
    small = Image.fromarray((np.clip(hot * 2.6, 0, 1) * 255).astype(np.uint8)).resize((S // 4, S // 4), Image.BILINEAR)
    bloom = sum(np.asarray(small.filter(ImageFilter.GaussianBlur(r)).resize((S, S), Image.BICUBIC), np.float32) / 255 * w
                for r, w in ((3, 0.35), (10, 0.4), (26, 0.35)))
    a = 1 - (1 - a) * (1 - np.clip(bloom, 0, 1))
    a *= VIGNETTE
    a += np.random.default_rng(i).normal(0, 0.006, (S, S, 1)).astype(np.float32)
    fade = min(1.0, (FRAMES - i) / 12)
    im = captions(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)), t)
    return (np.asarray(im, np.float32) * fade).astype(np.uint8).tobytes()


if len(sys.argv) > 1:
    for i in map(int, sys.argv[1:]):
        Image.frombytes("RGB", (S, S), frame(i)).save(f"{B}/final_{i:04d}.png")
    sys.exit()

out = f"{HERE}/serial-card-promo-30s.mp4"
enc = subprocess.Popen(
    ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{S}x{S}", "-r", str(FPS), "-i", "-",
     "-i", f"{B}/sound.wav", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "slow", "-crf", "15",
     "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
     "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", out], stdin=subprocess.PIPE)
with ThreadPoolExecutor(6) as pool:
    for data in pool.map(frame, range(FRAMES)):
        enc.stdin.write(data)
enc.stdin.close()
sys.exit(enc.wait())
