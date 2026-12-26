"""Make the moving pictures for the website and README from finished renders.

python site_media.py [part ...]     parts: astronaut planet engine clips mars blood posters gif (default: all)
planet and mars need the large stills in renders/site (jupiter_dive.py --width 1600, mountain.py --width 1080).
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/media"
OUT.mkdir(parents=True, exist_ok=True)
ENGINE, STILLS = ROOT / "build/jet_engine/frames", ROOT / "renders/site"
STEP = 9                                       # the scrolling engine uses every 9th frame


def still(name):
    """The picture shown while a clip loads."""
    ffmpeg("-ss", 1, "-i", OUT / f"{name}.mp4", "-frames:v", 1, "-quality", 78, OUT / f"{name}.webp")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-threads", "2", *map(str, args)], check=True)


def astronaut():
    """An animated cut-out, trimmed to what moves."""
    pics = [Image.open(p).convert("RGBA") for p in sorted((ROOT / "build/jupiter/astronaut").glob("*.png"))[::2]]
    boxes = [p.getchannel("A").point(lambda v: 255 * (v > 8)).getbbox() for p in pics]
    box = [f(b[i] for b in boxes) for i, f in enumerate((min, min, max, max))]
    pics = [p.crop(box) for p in pics]
    pics[0].save(OUT / "astronaut.webp", save_all=True, append_images=pics[1:], duration=66, loop=0, quality=72, method=3)
    pics[0].save(OUT / "astronaut-still.webp", quality=84)


def planet():
    """Jupiter cut out of space, so the page can put things behind it."""
    im = Image.open(STILLS / "jup/f_0127.png").convert("RGB")
    lit = np.asarray(im.convert("L").filter(ImageFilter.MedianFilter(9))) > 14
    rows, cols = np.where(lit.sum(1) > 60)[0], np.where(lit.sum(0) > 60)[0]
    cy, r, left = (rows[0] + rows[-1]) / 2, (rows[-1] - rows[0]) / 2 - 3, cols[0] + 3
    cx = left + r                              # the right side is in shadow, so measure from the left edge
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    im.putalpha(mask.filter(ImageFilter.GaussianBlur(1.5)))
    im = im.crop([round(v) for v in (cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4)])
    im.save(OUT / "planet.webp", quality=84, method=5)
    card = Image.new("RGB", (1200, 630))
    small = im.resize((900, 900), Image.LANCZOS)
    card.paste(small, (430, -120), small)
    card.save(OUT / "planet.jpg", quality=86)


def engine():
    """The whole engine film as light, see-through stills that follow the visitor's scrolling."""
    folder = OUT / "engine"
    folder.mkdir(exist_ok=True)

    def one(job):
        i, path = job
        Image.open(path).convert("RGBA").save(folder / f"{i:03d}.webp", quality=66, alpha_quality=80, method=4)
    with ThreadPoolExecutor(3) as pool:
        print("engine stills", len(list(pool.map(one, enumerate(sorted(ENGINE.glob("f_*.png"))[::STEP])))))


def clips():
    for name, start in (("fall", 4.0), ("burn", 20.0)):
        ffmpeg("-ss", start, "-t", 4.2, "-i", ROOT / "output/jupiter.mp4", "-an", "-vf", "scale=540:-2", "-c:v", "libx264", "-crf", 24,
               "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT / f"{name}.mp4")
        still(name)


def mars():
    Image.open(STILLS / "f_0262.png").convert("RGB").save(OUT / "mars.webp", quality=84, method=5)


def blood():
    ffmpeg("-framerate", 30, "-start_number", 108, "-i", ROOT / "build/cut/frames/f_%04d.png", "-f", "lavfi", "-i", "color=0x1a0508:s=540x960:r=30",
           "-filter_complex", "[1][0]overlay=shortest=1,format=yuv420p", "-frames:v", 135, "-c:v", "libx264", "-crf", 23,
           "-preset", "slow", "-movflags", "+faststart", OUT / "blood.mp4")
    still("blood")


def posters():
    for name in ("jupiter", "jet_engine"):
        Image.open(ROOT / f"output/{name}_cover.jpg").resize((540, 960), Image.LANCZOS).save(OUT / f"poster-{name}.webp", quality=82)


def gif():
    """README animation: a fall, an engine catching fire and a probe burning up, side by side."""
    film, tall = ROOT / "output/jupiter.mp4", "fps=12,scale=252:448:flags=lanczos"
    ffmpeg("-ss", 3.6, "-t", 4.2, "-i", film, "-framerate", 30, "-start_number", 0, "-i", ENGINE / "f_%04d.png",
           "-ss", 20.0, "-t", 4.2, "-i", film, "-f", "lavfi", "-t", 4.2, "-i", "color=0x141c28:s=252x448:r=12",
           "-filter_complex",
           f"[0:v]{tall},setsar=1[a];[1:v]select='between(n,4,64)+between(n,525,589)',setpts=N/30/TB,{tall}[e];[3:v][e]overlay=shortest=1,setsar=1[b];"
           f"[2:v]{tall},setsar=1[c];[a][b][c]hstack=inputs=3,split[x][y];"
           "[x]palettegen=max_colors=200:stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
           "-loop", 0, OUT / "vaada.gif")


PARTS = dict(astronaut=astronaut, planet=planet, engine=engine, clips=clips, mars=mars, blood=blood, posters=posters, gif=gif)
for part in sys.argv[1:] or PARTS:
    PARTS[part]()
print(sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) // 1024, "KB in all")
