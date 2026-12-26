"""VAADA: a private page on this computer to watch, approve and reject videos.

Opens http://localhost:8765 . Only this computer can reach it.
"""
import datetime as dt
import html
import json
import re
import secrets
import socket
import subprocess
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import youtube

ROOT, PORT = Path(__file__).resolve().parent, 8765
KEY = secrets.token_urlsafe(16)          # buttons only work from the page itself

NAME = "VAADA"
WEB = {"css": "text/css", "ttf": "font/ttf"}


def videos():
    """Every queued video with its status; then finished files that are not in the queue."""
    state, times, rows, used = youtube.load_state(), {}, [], set()
    for (key, _), when in youtube.make_plan()[0]:
        times[key] = f"{when:%a %d %b, %I:%M %p}"
    for path in sorted((ROOT / "queue").glob("*.json"), key=lambda p: -p.stat().st_mtime):
        item, key = json.loads(path.read_text(encoding="utf-8")), path.stem
        file = ROOT / item["video"]
        used.add(file.name)
        done, note, buttons = state.get(key), "", False
        if done and done["status"] == "scheduled":
            status, css = "On YouTube", "ok"
            note = f'<a href="https://youtu.be/{done["video_id"]}">Open on YouTube</a> (posts {done["publish_at"][:16].replace("T", " ")})'
        elif done:
            status, css, note = "Upload interrupted", "no", "Check YouTube Studio before trying again."
        elif not file.exists():
            status, css, note = "Being made", "", "It will appear here when it is finished."
        elif item.get("approved") is True:
            status, css, buttons = "Approved", "ok", True
            note = f"Next free slot: {times.get(key, 'to be set')}. Uploads once YouTube is connected."
        elif item.get("approved") == "rejected":
            status, css, note, buttons = "Rejected", "no", "It will not be posted.", True
        else:
            status, css, buttons = "Waiting for you", "wait", True
        rows.append((key, item["title"], file, status, css, note, buttons))
    for file in sorted((ROOT / "output").glob("*.mp4"), key=lambda p: -p.stat().st_mtime):
        if file.name not in used and ".partial" not in file.name:
            rows.append((file.stem, file.stem.replace("_", " "), file, "Older version", "", "", False))
    return rows


def progress():
    """How far each unfinished video has rendered."""
    out = []
    for path in sorted((ROOT / "queue").glob("*.json")):
        build, item = ROOT / "build" / path.stem, json.loads(path.read_text(encoding="utf-8"))
        if (ROOT / item["video"]).exists() or not (build / "timing.json").exists():
            continue
        total = sum(s["frames"] for s in json.loads((build / "timing.json").read_text())["shots"])
        made = [f.stat().st_mtime for f in (build / "frames").glob("f_*.png")]
        out.append({"key": path.stem, "title": clean(item["title"]), "percent": 100 * len(made) // total,
                    "active": bool(made) and time.time() - max(made) < 300})
    return out


def cover(file):
    """A still from the video, made once and kept in state/covers."""
    jpg = ROOT / "state/covers" / f"{file.stem}-{int(file.stat().st_mtime)}.jpg"
    if not jpg.exists():
        jpg.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "4", "-i", str(file), "-frames:v", "1", "-q:v", "3", str(jpg)],
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=30)
    return f"/cover/{jpg.name}"


def clean(title):
    return re.sub(r"\s*#\w+", "", title).strip()


def valance():
    """The scalloped cloth along the top of the stage."""
    n, w = 12, 100
    cloth = "".join(f'<path d="M{i * w} 0h{w}v44q-50 62-100 0z" fill="url(#cloth)"/>'
                    f'<path d="M{i * w} 44q50 62 100 0" fill="none" stroke="#ffc53d" stroke-width="7"/>' for i in range(n))
    return (f'<svg class="valance" viewBox="0 0 {n * w} 84" preserveAspectRatio="none" aria-hidden="true"><defs>'
            '<linearGradient id="cloth"><stop stop-color="#7d0a24"/><stop offset=".5" stop-color="#e5304f"/>'
            f'<stop offset="1" stop-color="#7d0a24"/></linearGradient></defs>{cloth}</svg>')


def page(pick=None):
    rows, e = videos(), html.escape
    order = ("Waiting for you", "Approved", "On YouTube")
    chosen = next((r for r in rows if r[0] == pick), None) or min(
        rows, key=lambda r: order.index(r[3]) if r[3] in order else 9, default=None)
    making = {p["key"]: p for p in progress()}

    def source(file):
        return f"/video/{e(file.name)}?v={int(file.stat().st_mtime)}"

    stage = '<div class="now"><h1>Your first video will appear here</h1></div>'
    if chosen:
        key, title, file, status, css, note, buttons = chosen
        screen = (f'<video id="player" controls playsinline preload="none" poster="{cover(file)}" src="{source(file)}"></video>' if file.exists()
                  else f'<div class="dark"><b class="pct">{making.get(key, {}).get("percent", 0)}%</b>Still being made</div>')
        form = (f'<form method="post" action="/decide"><input type="hidden" name="key" value="{KEY}">'
                f'<input type="hidden" name="video" value="{e(key)}"><button class="yes" name="do" value="approve">Approve</button>'
                '<button name="do" value="reject">Reject</button></form>') if buttons else ""
        path, text = ROOT / "queue" / f"{key}.json", ""
        if path.is_file():
            item = json.loads(path.read_text(encoding="utf-8"))
            tags = " ".join(dict.fromkeys(re.findall(r"#\w+", item["title"] + " " + item["description"])))
            save = f'<a class="btn" href="{source(file)}" download="{e(file.name)}">Save video</a>' if file.exists() else ""
            text = (f'<details class="post"><summary>Caption and hashtags</summary><pre id="caption">{e(item["title"])}\n\n'
                    f'{e(item["description"])}</pre><button id="copy" type="button">Copy caption</button> {save}</details>'
                    f'<p class="tags">{e(tags)}</p>')
        stage = (f'<div class="screen">{screen}</div><div class="now"><span class="state {css}">{status}</span>'
                 f"<h1>{e(clean(title))}</h1>" + (f"<p>{note}</p>" if note else "") + form + text + "</div>")
    wall = ""
    for key, title, file, status, css, *_ in rows:
        pic = (f'<img src="{cover(file)}" alt="">' if file.exists()
               else f'<div class="dark"><b>{making.get(key, {}).get("percent", 0)}%</b></div>')
        here = ' aria-current="true"' if chosen and key == chosen[0] else ""
        wall += (f'<a class="poster" href="/?show={e(key)}"{here}><div class="pic screenless">{pic}'
                 f'<span class="state {css}">{status}</span></div><h3>{e(clean(title))}</h3></a>')
    job = next(iter(sorted(making.values(), key=lambda p: not p["active"])), None)
    night = ""
    if job:
        night = (f'<section class="band night"><div class="in"><b id="jobname">{"Rendering now" if job["active"] else "Paused"}</b>'
                 f'<div><p>{e(job["title"])}</p><div class="track"><i id="bar" style="width:{job["percent"]}%"></i></div></div>'
                 f'<b class="pct">{job["percent"]}%</b></div></section>')
    planned, slots = youtube.make_plan()[0], ""
    upcoming = {f"{when:%H:%M}": item["title"] for (_, item), when in reversed(planned)}
    for t in sorted(youtube.CONFIG["post_times"]):
        slots += f'<li><b>{dt.time.fromisoformat(t):%I:%M %p}</b>{e(clean(upcoming.get(t, "Open")))}</li>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{NAME}</title><link rel="stylesheet" href="/web/style.css?v={int((ROOT / 'web/style.css').stat().st_mtime)}"></head><body>
<main><section class="stage"><div class="boards"></div><div class="beam a"></div><div class="beam b"></div>
<div class="curtain l"></div><div class="curtain r"></div><div class="tie l"></div><div class="tie r"></div>{valance()}
<p class="brand">{NAME}</p><div class="show">{stage}</div></section>{night}
<section class="band"><div class="in"><h2>All videos</h2><div class="wall">{wall}</div></div></section>
<section class="band times"><div class="in"><h2>Daily show times</h2><ol>{slots}</ol></div></section></main>
<footer><div class="in">{NAME} runs only on this laptop. Nothing is posted without your approval.</div></footer>
<script>{{
const copy=document.getElementById('copy'),bar=document.getElementById('bar'),player=document.getElementById('player');
if(copy)copy.onclick=async()=>{{await navigator.clipboard.writeText(document.getElementById('caption').textContent);copy.textContent='Copied'}};
if(bar)setInterval(async()=>{{try{{
 const jobs=await(await fetch('/status')).json(),j=jobs.sort((a,b)=>b.active-a.active)[0];
 if(!j){{if(!player||player.paused)location.reload();return}}
 bar.style.width=j.percent+'%';document.querySelector('.night .pct').textContent=j.percent+'%';
 document.getElementById('jobname').textContent=j.active?'Rendering now':'Paused';
}}catch{{}}}},15000);
}}</script></body></html>"""

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def reply(self, code, body=b"", kind="text/html; charset=utf-8", **extra):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in extra.items():
            self.send_header(k.replace("_", "-"), v)
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Refuse requests that reach this server under any other name."""
        return self.headers.get("Host", "") in (f"localhost:{PORT}", f"127.0.0.1:{PORT}")

    def do_GET(self):
        if not self.local():
            return self.reply(403)
        if self.path == "/":
            return self.reply(200, page().encode())
        if m := re.fullmatch(r"/\?show=([\w-]+)", self.path):
            return self.reply(200, page(m[1]).encode())
        if self.path == "/status":
            return self.reply(200, json.dumps(progress()).encode(), "application/json")
        m = re.fullmatch(r"/cover/([\w-]+\.jpg)", self.path)
        if m and (ROOT / "state/covers" / m[1]).is_file():
            return self.reply(200, (ROOT / "state/covers" / m[1]).read_bytes(), "image/jpeg")
        m = re.fullmatch(r"/web/([\w-]+\.(css|ttf))(?:\?v=\d+)?", self.path)
        if m and (ROOT / "web" / m[1]).is_file():
            return self.reply(200, (ROOT / "web" / m[1]).read_bytes(), WEB[m[2]])
        m = re.fullmatch(r"/video/([\w-]+\.mp4)(?:\?v=\d+)?", self.path)
        file = ROOT / "output" / m[1] if m else None
        if not file or not file.is_file():
            return self.reply(404)
        size = file.stat().st_size
        want = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        start = int(want[1]) if want else 0
        end = min(int(want[2]) if want and want[2] else size - 1, size - 1)
        if start > end:
            return self.reply(416, Content_Range=f"bytes */{size}")
        self.send_response(206 if want else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if want:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with open(file, "rb") as f:
                f.seek(start)
                left = end - start + 1
                while left > 0 and (chunk := f.read(min(left, 1 << 18))):
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except ConnectionError:
            self.close_connection = True       # the browser skipped ahead or closed the video

    def do_POST(self):
        from urllib.parse import parse_qs
        length = int(self.headers.get("Content-Length") or 0)
        if not self.local() or self.path != "/decide" or length > 2000:
            self.close_connection = True
            return self.reply(403)
        form = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode()).items()}
        path = ROOT / "queue" / f"{form.get('video', '')}.json"
        if (not secrets.compare_digest(form.get("key", ""), KEY) or not re.fullmatch(r"[\w-]+", form.get("video", ""))
                or form.get("do") not in ("approve", "reject") or not path.is_file()):
            return self.reply(403, b"This page is out of date. Go back and refresh it.")
        item = json.loads(path.read_text(encoding="utf-8"))
        item["approved"] = True if form["do"] == "approve" else "rejected"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(item, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
        self.reply(303, Location="/")


if __name__ == "__main__":
    with socket.socket() as s:
        s.settimeout(1)
        running = s.connect_ex(("127.0.0.1", PORT)) == 0
    if "--no-browser" not in sys.argv:
        webbrowser.open(f"http://localhost:{PORT}")
    if not running:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
