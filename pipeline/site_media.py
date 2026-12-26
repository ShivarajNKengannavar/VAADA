"""Make the moving pictures for the website and README from finished renders.

python site_media.py [engine]     "engine" remakes only the jet engine clip and the README animation
(needs build/jupiter, build/jet_engine and output/jupiter.mp4)
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/media"
OUT.mkdir(parents=True, exist_ok=True)
ENGINE = ROOT / "build/jet_engine/frames"


def cutouts(paths, height, name, ms, hold=0):
    """An animated picture with a see-through background, trimmed to what moves."""
    pics = [Image.open(p).convert("RGBA") for p in paths]
    boxes = [p.getchannel("A").point(lambda v: 255 * (v > 8)).getbbox() for p in pics]
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    scale = min(1, height / (box[3] - box[1]))
    size = round((box[2] - box[0]) * scale), round((box[3] - box[1]) * scale)
    pics = [p.crop(box).resize(size, Image.LANCZOS) for p in pics]
    times = [ms] * len(pics)
    if hold:                                    # play forward, wait, play back, wait
        pics += pics[-2:0:-1]
        times = [ms] * len(pics)
        times[0], times[len(paths) - 1] = hold // 2, hold
    pics[0].save(OUT / f"{name}.webp", save_all=True, append_images=pics[1:], duration=times, loop=0, quality=72, method=3)
    pics[len(paths) - 1 if hold else 0].save(OUT / f"{name}-still.webp", quality=84)
    print(name, size, len(pics), "frames", (OUT / f"{name}.webp").stat().st_size // 1024, "KB")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-threads", "2", *map(str, args)], check=True)


if "engine" not in sys.argv:
    cutouts(sorted((ROOT / "build/jupiter/astronaut").glob("*.png"))[::2], 560, "astronaut", 66)

# The engine opens, air rushes round it, the fuel ignites and the blades glow.
PICK = "+".join(f"between(n,{a},{b})" for a, b in ((0, 65), (290, 345), (500, 610), (622, 680)))
ffmpeg("-framerate", 30, "-start_number", 0, "-i", ENGINE / "f_%04d.png", "-f", "lavfi", "-i", "color=0x14273c:s=540x960:r=30",
       "-filter_complex", f"[0]select='{PICK}',setpts=N/30/TB[e];[1][e]overlay=shortest=1,format=yuv420p", "-an", "-c:v", "libx264",
       "-crf", 23, "-preset", "medium", "-movflags", "+faststart", OUT / "engine.mp4")
ffmpeg("-ss", 1.5, "-i", OUT / "engine.mp4", "-frames:v", 1, "-q:v", 3, OUT / "engine.jpg")

if "engine" not in sys.argv:
    outro = ROOT / "build/jupiter/outro"
    last = len(list(outro.glob("f_*.png")))
    first = max(1, last - 90)
    ffmpeg("-framerate", 24, "-start_number", first, "-i", outro / "f_%04d.png", "-filter_complex",
           "[0]crop=720:720:0:(ih-720)/2,split[a][b];[b]reverse[r];[a][r]concat,format=yuv420p", "-c:v", "libx264",
           "-crf", 23, "-preset", "slow", "-movflags", "+faststart", OUT / "planet.mp4")
    ffmpeg("-i", outro / f"f_{last:04d}.png", "-vf", "crop=720:720:0:(ih-720)/2", "-q:v", 3, OUT / "planet.jpg")

    for name, start in (("fall", 4.0), ("burn", 20.0)):
        ffmpeg("-ss", start, "-t", 4.2, "-i", ROOT / "output/jupiter.mp4", "-an", "-vf", "scale=480:-2", "-c:v", "libx264", "-crf", 25,
               "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT / f"{name}.mp4")

# README animation: a fall, an engine opening and a probe burning up, side by side.
film, tall = ROOT / "output/jupiter.mp4", "fps=12,scale=252:448:flags=lanczos"
ffmpeg("-ss", 3.6, "-t", 4.2, "-i", film, "-framerate", 30, "-start_number", 0, "-i", ENGINE / "f_%04d.png",
       "-ss", 20.0, "-t", 4.2, "-i", film, "-f", "lavfi", "-t", 4.2, "-i", "color=0x141c28:s=252x448:r=12",
       "-filter_complex",
       f"[0:v]{tall},setsar=1[a];[1:v]select='between(n,4,64)+between(n,525,589)',setpts=N/30/TB,{tall}[e];[3:v][e]overlay=shortest=1,setsar=1[b];"
       f"[2:v]{tall},setsar=1[c];[a][b][c]hstack=inputs=3,split[x][y];"
       "[x]palettegen=max_colors=200:stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
       "-loop", 0, OUT / "vaada.gif")
for f in sorted(OUT.iterdir()):
    print(f.name, f.stat().st_size // 1024, "KB")
