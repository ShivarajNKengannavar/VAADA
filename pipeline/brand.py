"""Draws the VAADA logo and every picture made from it: two hands that make a V and keep a planet safe, like a promise.

python pipeline/brand.py        (writes to brand/, uses the installed Chrome or Edge to turn the drawings into PNG)
"""
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "brand"
INDIGO, ORANGE, CREAM, GOLD = "#1E0B4E", "#FF6B2C", "#FFF4E4", "#FFCB45"
BROWSERS = (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def hand(c):
    fingers = (("M272,250 C286,212 290,164 283,124", 21), ("M294,250 C311,206 317,152 309,102", 21), ("M313,250 C333,210 341,164 335,120", 21),
               ("M331,246 C350,216 360,186 358,154", 19.5), ("M238,284 L257.5,205", 21))
    return (f'<path d="M205,362 L205,338 L250,222 L262,226 L341,232 L365,190 C358,272 292,344 205,362 Z" fill="{c}"/>'
            f'<g fill="none" stroke="{c}" stroke-linecap="round">' + "".join(f'<path d="{d}" stroke-width="{w}"/>' for d, w in fingers) + "</g>")


def mark(left=ORANGE, right=CREAM, orb=GOLD, back=INDIGO):
    """Everything inside x 32..368 and y 91..362 of a 400 x 400 drawing. back is the colour behind it."""
    return (f'{hand(right)}<g transform="matrix(-1 0 0 1 400 0)">{hand(left)}</g>'
            f'<g transform="rotate(-18 200 152)"><clipPath id="orb"><circle cx="200" cy="152" r="50"/></clipPath><circle cx="200" cy="152" r="50" fill="{orb}"/>'
            f'<g clip-path="url(#orb)" fill="none" stroke="{back}" stroke-width="8" stroke-linecap="round"><path d="M140,143 Q200,157 260,143"/><path d="M192,169 Q222,172 260,162"/></g></g>')


def svg(inner, box="0 0 400 400", size=""):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" role="img" aria-label="VAADA" {size}>{inner}</svg>'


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


def banner(path, w, h, unit):
    """unit is the height of the hands; everything else follows from it."""
    fonts = "".join(f"@font-face{{font-family:{n};src:url({(ROOT / 'docs/media' / f'{n}.ttf').as_uri()});font-weight:200 900}}" for n in ("Unbounded", "Figtree"))
    rings = "".join(f'<circle cx="{w / 2}" cy="{h / 2}" r="{unit * k:.0f}" fill="{c}"/>' for k, c in ((3.75, "#220E58"), (3.05, "#281265"), (2.35, "#2E1673")))
    dots = "".join(f'<circle cx="{w / 2 + unit * x}" cy="{h / 2 + unit * y}" r="{unit * r}" fill="{c}"/>'
                   for x, y, r, c in ((-3.04, -.24, .085, GOLD), (3.03, .33, .06, ORANGE), (-3.74, .28, .05, CREAM), (3.73, -.35, .10, GOLD)))
    back = "#2E1673"
    shot(f"""<style>{fonts}body{{width:{w}px;height:{h}px;background:{INDIGO};overflow:hidden}}
.sky{{position:absolute;inset:0}}.row{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;gap:{unit * .2}px}}
b{{display:block;font:800 {unit * .325}px/1.06 Unbounded;letter-spacing:-.03em;color:{CREAM}}}b+b{{color:{ORANGE}}}
p{{font:600 {unit * .137}px/1 Figtree;color:#D9CFF5;margin-top:{unit * .085}px}}</style>
<svg class=sky width={w} height={h}>{rings}{dots}</svg>
<div class=row>{svg(mark(back=back), "31 90 338 273", f'height="{unit}" width="{unit * 338 / 273:.0f}"')}<div><b>VAADA</b><b>EXPLAINS</b><p>A promise to show you what's inside</p></div></div>""", path, w, h)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    square = f'<rect width="400" height="400" fill="{INDIGO}"/>'
    inner = f'<g transform="translate(28 20) scale(.86)">{mark()}</g>'         # stays clear of the round crop
    (OUT / "logo.svg").write_text(svg(f'<rect width="400" height="400" rx="88" fill="{INDIGO}"/>{inner}'), encoding="utf-8")
    (OUT / "mark.svg").write_text(svg(mark(), "31 90 338 273"), encoding="utf-8")
    shot(svg(square + inner, size='width="1080" height="1080" style="display:block"'), OUT / "1_profile_picture.png", 1080, 1080)
    # YouTube shows only the middle strip: 1546x423 on phones, 1855x423 on tablets, 2560x423 on computers. The words fit the smallest.
    banner(OUT / "2_youtube_banner.png", 2560, 1440, 330)
    banner(OUT / "3_facebook_cover.png", 1640, 624, 235)
