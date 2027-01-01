"""Join the rendered shots, captions and sound into the finished Short.

python assemble.py BUILD_DIR FONT_DIR OUTPUT.mp4
BUILD_DIR holds timing.json, captions.ass, voice.wav, bed.wav, dive/ and fall/.
The short logo clip brand/ending.mp4 is added after a single-scene story.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

build, fonts, output = (Path(x).resolve() for x in sys.argv[1:4])
timing = json.loads((build / "timing.json").read_text())
fps, shots = timing["fps"], timing["shots"]
W, H = 1080, 1920

graded = (build / "frames").is_dir()   # transparent frames from a single-scene story
frames, cuts, fall = [], {}, 0          # cuts: first frame of a shot -> flash colour (BGR)
for s in shots:
    n = s["frames"]
    if graded:
        if frames and s["shot"] not in timing.get("soft_cuts", []):
            cuts[len(frames)] = None
        frames += [build / "frames" / f"f_{len(frames) + i:04d}.png" for i in range(n)]
    elif s["shot"] == "dive":
        frames += [build / "dive" / f"f_{i + 1:04d}.png" for i in range(n)]
    elif s["shot"] == "outro":
        cuts[len(frames)] = (150, 215, 255)
        frames += [build / "outro" / f"f_{i + 1:04d}.png" for i in range(n)]
    else:
        if s["shot"] == "clouds":
            cuts[len(frames)] = (205, 228, 245)
        frames += [build / "fall" / f"f_{fall + i:04d}.png" for i in range(n)]
        fall += n
logo, tail = Path(__file__).resolve().parent.parent / "brand/ending.mp4", []
if graded and logo.exists():
    clip = cv2.VideoCapture(str(logo))
    while (got := clip.read())[0]:
        tail.append(cv2.resize(got[1], (W, H)) if got[1].shape[:2] != (H, W) else got[1])
    clip.release()
length = len(frames) / fps
missing = [str(f) for f in frames if not f.exists()]
if missing:
    sys.exit(f"{len(missing)} frames missing, first: {missing[0]}")

fontdir = build / "fonts"
fontdir.mkdir(exist_ok=True)
for f in fonts.glob("*.ttf"):
    shutil.copy2(f, fontdir)
output.parent.mkdir(parents=True, exist_ok=True)
tmp = output.with_name(output.stem + ".partial.mp4")
# The voice pushes the sound bed down while it speaks; the result is set to YouTube's level.
mix = ("[1:a]aresample=48000,highpass=f=75,equalizer=f=280:t=q:w=1.1:g=-2,"
       "equalizer=f=3400:t=q:w=1:g=3,equalizer=f=9000:t=q:w=1:g=1.5,"
       "acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=2,"
       "asplit[v][duck];[2:a]aresample=48000,volume=0.34,equalizer=f=2200:t=q:w=.6:g=-8[b];"
       "[b][duck]sidechaincompress=threshold=0.02:ratio=6:attack=10:release=350[low];"
       "[v][low]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[main];"
       + (f"[main]apad,atrim=0:{length:.5f},aformat=channel_layouts=mono[m];[3:a]aresample=48000,volume={0 if timing.get('quiet') else 1},aformat=channel_layouts=mono[e];[m][e]concat=n=2:v=0:a=1[a];"
          if tail else "[main]anull[a];") +
       "[0:v]ass=captions.ass:fontsdir=fonts,format=yuv420p[vid]")
ff = subprocess.Popen(
    ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
     "-r", str(fps), "-i", "-", "-i", "voice.wav", "-i", "bed.wav", *(["-i", str(logo)] if tail else []), "-filter_complex", mix,
     "-map", "[vid]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
     "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", str(length + len(tail) / fps), str(tmp)],
    stdin=subprocess.PIPE, cwd=build)
yy, xx = np.mgrid[-1:1:H * 1j, -1:1:W * 1j].astype(np.float32)
glow = np.exp(-(xx ** 2 * .9 + (yy + .15) ** 2 * 1.5))[..., None]
backdrop = np.array((26, 15, 9), np.float32) + glow * np.array((62, 40, 24), np.float32)     # BGR
backdrop += np.random.default_rng(0).normal(0, .8, (H, W, 1)).astype(np.float32)              # hides banding
vignette = (1 - .26 * np.clip(xx ** 2 * .5 + yy ** 2 * .6, 0, 1.2))[..., None]


def grade(rgba):
    """Put the frame on the backdrop and let bright parts glow."""
    if rgba.shape[:2] != (H, W):
        rgba = cv2.resize(rgba, (W, H), interpolation=cv2.INTER_CUBIC)
    rgba = rgba.astype(np.float32)
    alpha = rgba[..., 3:] / 255
    img = rgba[..., :3] * alpha + backdrop * (1 - alpha)
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    vivid = small.max(2, keepdims=True) - small.min(2, keepdims=True)       # coloured light, not white paint
    share = np.clip((vivid - 70) / 90, 0, 1)
    bright = small * share * min(1, .12 / max(float(share.mean()), 1e-6))    # a scene that is colourful all over must not wash out
    bloom = .55 * cv2.GaussianBlur(bright, (0, 0), 5 * W / 720) + .50 * cv2.GaussianBlur(bright, (0, 0), 18 * W / 720)
    return np.clip((img + cv2.resize(bloom, (W, H)) * (1 - .6 * img / 255)) * vignette, 0, 255).astype(np.uint8)


# Small camera punches: one settles the opening, the others land on the cues the story lists.
hits = [(0, .10)] + [(round(timing["cues"][c] * fps), .045) for c in timing["punch"]] if timing.get("punch") else []


def punched(img, i):
    zoom = 1 + sum(size * np.exp(-(i - at) / 5) for at, size in hits if i >= at)
    if zoom < 1.002:
        return img
    return cv2.warpAffine(img, cv2.getRotationMatrix2D((W / 2, H / 2), 0, zoom), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


previous = None
for i, path in enumerate(frames):
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED if graded else cv2.IMREAD_COLOR)
    if graded:
        img = grade(img)
    if img.shape[:2] != (H, W):
        img = cv2.resize(img, (W, H), interpolation=cv2.INTER_CUBIC)
    if graded:                           # quick dissolve between shots
        if i in cuts:
            held, held_at = previous, i
        if cuts and i >= min(cuts) and i - held_at < 7:
            k = 1 - (i - held_at + 1) / 8
            img = cv2.addWeighted(held, k, img, 1 - k, 0)
        previous = img
        img = punched(img, i)
    for cut, colour in cuts.items() if not graded else ():     # brief flash through the cloud
        near = 1 - (cut - i) / 9 if i < cut else 1 - (i - cut) / 12
        if near > 0:
            img = (img * (1 - near ** 1.5) + np.array(colour) * near ** 1.5).astype(np.uint8)
    ff.stdin.write(img.tobytes())
for i, logo_frame in enumerate(tail):    # the last picture melts into the logo
    k = max(0, 1 - (i + 1) / 6)
    ff.stdin.write((cv2.addWeighted(img, k, logo_frame, 1 - k, 0) if k else logo_frame).tobytes())
ff.stdin.close()
if ff.wait():
    sys.exit("ffmpeg failed")
tmp.replace(output)
print(f"{output}  {len(frames)} frames, {length:.2f}s, and {len(tail) / fps:.2f}s of logo")
