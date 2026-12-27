"""Builds the profile picture and the page banners from the rendered mark (scenes/logo.py).

python pipeline/brand.py MARK.png BEARING.png OUT_DIR
"""
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
CREAM, ORANGE = (255, 243, 226), (255, 150, 62)


def cutout(path):
    """Read a render as 8-bit RGBA, cropped to what is visible."""
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if im.dtype == np.uint16:
        im = (im / 257).round().astype(np.uint8)
    im = Image.fromarray(cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA))
    return im.crop(im.getchannel("A").point(lambda x: 255 * (x > 12)).getbbox())


def backdrop(w, h, spots):
    """Deep blue with soft coloured light. spots: (x, y, reach, colour, strength) in pixels."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    px = np.zeros((h, w, 3), np.float32) + (9, 13, 30)
    for cx, cy, reach, colour, strength in spots:
        px += np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * reach ** 2))[..., None] * np.array(colour, np.float32) * strength
    px += np.random.default_rng(3).normal(0, 1.1, (h, w, 1))          # a little grain, so the glow has no visible steps
    return Image.fromarray(np.clip(px, 0, 255).astype(np.uint8)).convert("RGBA")


def put(page, im, centre, height, angle=0):
    im = im.resize((round(im.width * height / im.height), round(height)), Image.LANCZOS)
    if angle:
        im = im.rotate(angle, Image.BICUBIC, expand=True)
    page.paste(im, (round(centre[0] - im.width / 2), round(centre[1] - im.height / 2)), im)


def font(name, size, weight):
    f = ImageFont.truetype(str(ROOT / "docs/media" / name), round(size))
    f.set_variation_by_axes([weight])
    return f


def profile(mark, size=1080):
    s = size * 2
    page = backdrop(s, s, [(s * .5, s * .46, s * .30, (45, 110, 255), .62), (s * .5, s * 1.0, s * .3, (150, 60, 230), .35)])
    put(page, mark, (s * .5, s * .51), s * .79 * mark.height / mark.width)
    return page.convert("RGB").resize((size, size), Image.LANCZOS)


def banner(mark, planet, bearing, w, h, unit, side, size):
    """unit: size of the middle block. side, size: how far the pictures are from the middle, and how tall."""
    cx, cy = w / 2, h / 2
    page = backdrop(w, h, [(cx - side, cy, unit * 1.5, (150, 60, 230), .38), (cx + side, cy, unit * 1.5, (150, 60, 230), .38), (cx, cy, unit * 1.9, (35, 95, 235), .50)])
    put(page, planet, (cx - side, cy), size)
    put(page, bearing, (cx + side, cy), size)
    d = ImageDraw.Draw(page)
    big, small = font("Unbounded.ttf", unit * .27, 800), font("Figtree.ttf", unit * .118, 600)
    lines = [("VAADA", big, CREAM), ("EXPLAINS", big, ORANGE)]
    tag = "A promise to show you what's inside"
    wide = max([d.textlength(t, big) for t, _, _ in lines] + [d.textlength(tag, small)])
    mark_h = unit * .80
    mark_w, gap = mark.width * mark_h / mark.height, unit * .14
    left = cx - (mark_w + gap + wide) / 2
    put(page, mark, (left + mark_w / 2, cy - unit * .02), mark_h)
    x = left + mark_w + gap
    for (t, f, colour), y in zip(lines, (-.24, .06)):
        d.text((x, cy + unit * y), t, colour, f, anchor="lm")
    d.text((x + unit * .01, cy + unit * .31), tag, (205, 216, 240), small, anchor="lm")
    print(w, h, "middle block is", round(mark_w + gap + wide), "wide")
    return page.convert("RGB")


if __name__ == "__main__":
    mark, bearing, out = cutout(sys.argv[1]), cutout(sys.argv[2]), Path(sys.argv[3])
    planet = Image.open(ROOT / "docs/media/planet.webp").convert("RGBA")
    planet = planet.crop(planet.getchannel("A").getbbox())
    out.mkdir(parents=True, exist_ok=True)
    mark.save(out / "mark.png")
    profile(mark).save(out / "1_profile_picture.png")
    # YouTube shows only the middle strip: 1546x423 on phones, 1855x423 on tablets, 2560x423 on computers. The words fit the
    # smallest one, and the pictures sit outside the tablet strip, so nothing is ever cut in half. Facebook: phones cut the sides.
    banner(mark, planet, bearing, 2560, 1440, 400, 1105, 325).save(out / "2_youtube_banner.png")
    banner(mark, planet, bearing, 1640, 624, 270, 686, 250).save(out / "3_facebook_cover.png")
