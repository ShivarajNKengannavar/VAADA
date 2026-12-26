"""Make a video's cover image (1080x1920) from its own rendered frames.

python cover.py queue/jupiter.json [OUT.jpg]
The queue file's "cover" says what to show:
  frame  a rendered frame, relative to build/<name>/      words  short lines, "*" marks the coloured ones
  front  optional cut-out placed on top: file, x, y, size (of the width), angle
  zoom, x, y  optional closer crop and its centre (0-1)    text_y  height of the words (0-1)
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 1080, 1920


def picture(path, spec):
    rgba = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if rgba is None:
        sys.exit(f"Cannot read {path}")
    rgba = np.dstack([rgba, np.full(rgba.shape[:2], 255, np.uint8)]) if rgba.shape[2] == 3 else rgba
    h, w = rgba.shape[:2]
    zoom = max(1, spec.get("zoom", 1))
    ch = min(h, w * H / W) / zoom
    cw = ch * W / H
    x = np.clip(spec.get("x", .5) * w - cw / 2, 0, w - cw)
    y = np.clip(spec.get("y", .5) * h - ch / 2, 0, h - ch)
    m = np.float32([[W / cw, 0, -x * W / cw], [0, H / ch, -y * H / ch]])
    big = cv2.warpAffine(rgba, m, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    yy, xx = np.mgrid[-1:1:H * 1j, -1:1:W * 1j].astype(np.float32)
    glow = np.exp(-(xx ** 2 * .9 + yy ** 2 * 1.5))[..., None]
    back = np.array((30, 17, 10), np.float32) + glow * np.array((80, 50, 28), np.float32)
    a = big[..., 3:] / 255
    img = big[..., :3] * a + back * (1 - a)
    soft = cv2.GaussianBlur(img, (0, 0), 2.2)
    img = img + .55 * (img - soft)                                   # crisp again after enlarging
    vivid = np.clip((img.max(2, keepdims=True) - img.min(2, keepdims=True) - 80) / 100, 0, 1)
    img = img + .5 * cv2.GaussianBlur(np.clip(img, 0, 255) * vivid, (0, 0), 28)
    grey = img.mean(2, keepdims=True)
    img = (grey + (img - grey) * 1.15) * (1 - .35 * np.clip(xx ** 2 * .4 + yy ** 2 * .6, 0, 1))[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)[..., ::-1])


def main():
    queue = Path(sys.argv[1]).resolve()
    key, spec = queue.stem, json.loads(queue.read_text(encoding="utf-8"))["cover"]
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output" / f"{key}_cover.jpg"
    img = picture(ROOT / "build" / key / spec["frame"], spec)
    if front := spec.get("front"):
        cut = Image.open(ROOT / "build" / key / front["file"]).convert("RGBA")
        cut = cut.crop(cut.getbbox())
        size = int(front["size"] * W)
        cut = cut.resize((size, round(size * cut.height / cut.width)), Image.LANCZOS)
        cut = cut.rotate(front.get("angle", 0), Image.BICUBIC, expand=True)
        img.paste(cut, (int(front["x"] * W - cut.width / 2), int(front["y"] * H - cut.height / 2)), cut)
    font_file = next(ROOT.glob("build/*/fonts/Anton-Regular.ttf"))
    draw, y = ImageDraw.Draw(img), spec.get("text_y", .62) * H
    for line in spec["words"]:
        colour, text = ("#ffd21f", line[1:]) if line.startswith("*") else ("white", line)
        font = ImageFont.truetype(str(font_file), 400)
        font = ImageFont.truetype(str(font_file), int(min(400 * W * .86 / font.getlength(text), 300)))
        box = draw.textbbox((W / 2, y), text, font=font, anchor="mt", stroke_width=14)
        draw.text((W / 2, y), text, font=font, anchor="mt", fill=colour, stroke_width=14, stroke_fill="#0a0a0c")
        y = box[3] + 8
    img.save(out, quality=92)
    print(out, out.stat().st_size)


if __name__ == "__main__":
    main()
