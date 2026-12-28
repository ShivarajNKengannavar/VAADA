"""Makes every brand picture and the short ending of the videos from the owner's logo files in brand/source/.

python pipeline/brand.py        (writes to brand/, uses the installed Chrome or Edge to turn the drawings into PNG)
"""
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT, SOURCE = ROOT / "brand", ROOT / "brand/source"
PLUM, GOLD, CREAM = "#210B1C", "#FFB31F", "#FCF4E5"
START, LENGTH, SPEED = .5, 1.9, 1.25                # the part of the 4-second clip before its text appears
BROWSERS = (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def shot(html, path, w, h):
    """Turn a page into a PNG. Chrome sometimes stays open after saving, so our own copy is closed once the file is there."""
    exe = next(p for p in BROWSERS if Path(p).exists())
    path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        page = Path(tmp, "page.html")
        page.write_text(f"<!DOCTYPE html><meta charset=utf-8><style>*{{margin:0;box-sizing:border-box}}</style>{html}", encoding="utf-8")
        p = subprocess.Popen([exe, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp}\\profile", f"--window-size={w},{h}",
                              "--force-device-scale-factor=1", "--hide-scrollbars", "--default-background-color=00000000", "--virtual-time-budget=1500",
                              f"--screenshot={path}", page.as_uri()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.time() + 50
        while time.time() < end and p.poll() is None and not (path.exists() and path.stat().st_size):
            time.sleep(.3)
        time.sleep(1.5)
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    if not path.exists():
        raise SystemExit(f"{path.name} was not made")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def still(path):
    """The finished 3D logo, just before the text appears."""
    ffmpeg("-ss", START + LENGTH - .1, "-i", SOURCE / "vaada-3d-short-wide-4s.mp4", "-frames:v", 1, path)


def banner(path, picture, w, h, size, words):
    """size: how wide the 3D picture is drawn; its edges melt into the background. words: distance of the tagline from the middle."""
    font = (ROOT / "docs/media/Figtree.ttf").as_uri()
    shot(f"""<style>@font-face{{font-family:Figtree;src:url({font});font-weight:300 900}}
body{{width:{w}px;height:{h}px;overflow:hidden;background:radial-gradient(ellipse {w * .5}px {size * .5}px at 50% 46%,#5c0836,#2c0520 55%,#14030d 100%)}}
img{{position:absolute;left:50%;top:50%;width:{size}px;transform:translate(-50%,-51.5%);mix-blend-mode:lighten;-webkit-mask:linear-gradient(90deg,#0000,#000 9%,#000 91%,#0000),linear-gradient(#0000,#000 16%,#000 84%,#0000);-webkit-mask-composite:source-in}}
p{{position:absolute;left:0;right:0;top:calc(50% + {words}px);text-align:center;font:700 {size * .031}px/1 Figtree;color:{CREAM};text-shadow:0 2px 14px #17040f,0 0 30px #17040f}}</style>
<img src="{picture.as_uri()}"><p>A promise to show you what's inside</p>""", path, w, h)


def ending():
    """About a second and a half: the camera pulls back from the play button to the whole name."""
    ffmpeg("-ss", START, "-t", LENGTH, "-i", SOURCE / "vaada-3d-short-vertical-4s.mp4", "-filter_complex",
           f"[0:v]setpts=PTS/{SPEED},fps=30,scale=1080:1920,setsar=1[v];"
           f"[0:a]atempo={SPEED},aresample=48000,volume=-5dB,afade=t=in:d=0.06,afade=t=out:st={LENGTH / SPEED - .35:.2f}:d=0.35[a]",
           "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", 14, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", OUT / "ending.mp4")


if __name__ == "__main__":
    gold, dark = ((SOURCE / f"vaada-icon-{n}.svg").read_text(encoding="utf-8") for n in ("gold", "dark"))
    for name, art in (("1_profile_picture.png", gold), ("1b_profile_picture_dark.png", dark)):
        shot(art.replace("<svg ", '<svg width="1080" height="1080" style="display:block" ', 1), OUT / name, 1080, 1080)
    with tempfile.TemporaryDirectory() as tmp:
        picture = Path(tmp, "logo.png")
        still(picture)
        # YouTube shows only the middle strip: 1546x423 on phones, 1855x423 on tablets, 2560x423 on computers. The words fit the smallest.
        banner(OUT / "2_youtube_banner.png", picture, 2560, 1440, 1240, 128)
        banner(OUT / "3_facebook_cover.png", picture, 1640, 624, 1000, 128)
    ending()
