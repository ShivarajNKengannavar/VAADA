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
WEB = {"css": "text/css", "ttf": "font/ttf", "js": "text/javascript"}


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
    """How far each unfinished video has rendered, scene by scene."""
    out = []
    for path in sorted((ROOT / "queue").glob("*.json")):
        build, item = ROOT / "build" / path.stem, json.loads(path.read_text(encoding="utf-8"))
        if (ROOT / item["video"]).exists() or not (build / "timing.json").exists():
            continue
        plan = json.loads((build / "timing.json").read_text())["shots"]
        total = sum(s["frames"] for s in plan)
        files = {int(f.stem[2:]): f.stat().st_mtime for f in (build / "frames").glob("f_*.png")}
        shots, first = [], 0
        for s in plan:
            done = sum(n in files for n in range(first, first + s["frames"]))
            shots.append({"name": s["shot"].capitalize(), "frames": s["frames"], "done": 100 * done // s["frames"]})
            first += s["frames"]
        recent = sorted(files.values())[-31:]
        active = bool(recent) and time.time() - recent[-1] < 300
        left = f"{len(files)} of {total} frames"
        if len(files) >= total:
            left = "Adding the voice, sound and subtitles"
        elif active and len(recent) > 5:
            minutes = (total - len(files)) * (recent[-1] - recent[0]) / (len(recent) - 1) / 60
            left += f", about {max(1, round(minutes / 5) * 5)} minutes left"
        out.append({"key": path.stem, "title": clean(item["title"]), "percent": 100 * len(files) // total,
                    "active": active, "left": left, "shots": shots})
    return out


def autopilot():
    """What the background program is doing, or None when it is not running."""
    try:
        now = json.loads((ROOT / "state/autopilot.json").read_text(encoding="utf-8"))
        return now["doing"] if time.time() - now["time"] < 180 else None
    except (OSError, ValueError, KeyError):
        return None


def newest_frame(key):
    """The latest finished frame of a video that is still rendering."""
    return max((ROOT / "build" / key / "frames").glob("f_*.png"), default=None)


def cover(file):
    """A still from the video, made once and kept in state/covers."""
    jpg = ROOT / "state/covers" / f"{file.stem}-{int(file.stat().st_mtime)}.jpg"
    if not jpg.exists():
        jpg.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "4", "-i", str(file), "-frames:v", "1", "-q:v", "3", str(jpg)],
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=30)
    return f"/cover/{jpg.name}"


def clean(title):
    """A title without hashtags and emoji."""
    return re.sub(r"\s*(#\w+|[\u2600-\u27bf\ufe0f\U0001f000-\U0001faff])", "", title).strip()


def spoken(path):
    """The narration as (start, end, text), read from the subtitle file."""
    if not path.is_file():
        return []
    def seconds(t):
        h, m, s = t.replace(",", ".").split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    return [(seconds(a), seconds(b), " ".join(text.split())) for a, b, text in re.findall(
        r"([\d:,]+) --> ([\d:,]+)\r?\n(.+?)(?:\r?\n\r?\n|\Z)", path.read_text(encoding="utf-8"), re.S)]


ICONS = {"Like": "M2 9h4v9H2zM6 9l4-7c2 0 2 2 2 3l-1 3h6l-2 10H6", "Comment": "M2 3h16v11H9l-4 4v-4H2z",
         "Share": "M11 4l7 6-7 6v-4C6 12 3 14 2 17c0-6 4-9 9-9z"}
SOON = ("linear-gradient(165deg,#e2394b,#5c0813)", "linear-gradient(165deg,#f0a868,#8f2f0c)", "linear-gradient(165deg,#5fb3e6,#0a2a4a)")


def page(pick=None):
    rows, e = videos(), html.escape
    order = ("Waiting for you", "Approved", "On YouTube")
    chosen = next((r for r in rows if r[0] == pick), None) or min(
        rows, key=lambda r: order.index(r[3]) if r[3] in order else 9, default=None)
    jobs = sorted(progress(), key=lambda p: not p["active"])

    def source(file):
        return f"/video/{e(file.name)}?v={int(file.stat().st_mtime)}"

    def live(key):
        return (f'<img class="live" data-live="{e(key)}" src="/live/{e(key)}" alt="Latest frame">' if newest_frame(key)
                else '<div class="blank">Not started yet</div>')

    art, stage = "", '<div class="now"><h1>Your first video will appear here</h1></div>'
    if chosen:
        key, title, file, status, css, note, buttons = chosen
        path, ready = ROOT / "queue" / f"{key}.json", file.exists()
        item = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        screen = controls = lines = post = ""
        if ready:
            art = f' style="--art:url({cover(file)})"'
            icons = "".join(f'<li><svg viewBox="0 0 20 20"><path d="{d}"/></svg>{n}</li>' for n, d in ICONS.items())
            screen = (f'<video id="player" playsinline preload="metadata" poster="{cover(file)}" src="{source(file)}"></video>'
                      f'<div class="yt" aria-hidden="true"><ul>{icons}</ul><div><b>{NAME}</b>{e(title)}</div></div>'
                      '<button id="play" aria-label="Play"></button>')
            controls = ('<div class="controls"><span id="time">0:00</span><input id="seek" type="range" min="0" max="1000" value="0" aria-label="Position">'
                        '<div class="tools"><button id="shorts" aria-pressed="false">See it as a YouTube Short</button>'
                        '<button id="mute">Sound on</button><button id="full">Full screen</button></div></div>')
            story = spoken(file.with_suffix(".srt"))
            if story:
                lines = '<div class="lines" aria-label="Script">' + "".join(
                    f'<button data-from="{a:.2f}" data-to="{b + .4:.2f}"><time>{int(a) // 60}:{int(a) % 60:02d}</time>{e(text)}</button>'
                    for a, b, text in story) + "</div>"
        form = (f'<form method="post" action="/decide"><input type="hidden" name="key" value="{KEY}">'
                f'<input type="hidden" name="video" value="{e(key)}"><button class="yes" name="do" value="approve">Approve</button>'
                '<button name="do" value="reject">Reject</button></form>') if buttons else ""
        if item:
            save = f'<a class="btn" href="{source(file)}" download="{e(file.name)}">Save video</a>' if ready else ""
            post = (f'<details class="post"><summary>Caption and hashtags</summary><pre id="caption">{e(item["title"])}\n\n'
                    f'{e(item["description"])}</pre><button id="copy" type="button">Copy caption</button> {save}</details>')
        stage = (f'<div id="phone"><div class="glass">{screen or live(key)}</div></div><div class="now"><span class="state {css}">{status}</span>'
                 f"<h1>{e(clean(title))}</h1>" + (f"<p>{note}</p>" if note else "") + form + controls + lines + post + "</div>")

    wall = old = ""
    for key, title, file, status, css, *_ in rows:
        pic = f'<img src="{cover(file)}" alt="">' if file.exists() else live(key)
        here = ' aria-current="true"' if chosen and key == chosen[0] else ""
        card = (f'<li><a class="poster" href="/?show={e(key)}"{here}><div class="pic">{pic}'
                f'<span class="state {css}">{status}</span></div><h3>{e(clean(title))}</h3></a></li>')
        if status == "Older version":
            old += card
        else:
            wall += card
    queued = {p.stem for p in (ROOT / "queue").glob("*.json")}
    written = [p for p in sorted((ROOT / "stories").glob("*.json")) if p.stem not in queued]
    for i, path in enumerate(written):
        title = e(json.loads(path.read_text(encoding="utf-8"))["title"])
        wall += (f'<li class="poster"><div class="pic"><span class="state">Up next</span><div class="soon" style="--bg:{SOON[i % 3]}">'
                 f"<b>{title}</b></div></div></li>")
    if old:
        old = f'<details class="old"><summary>Older versions</summary><ul class="wall">{old}</ul></details>'

    night = ""
    if jobs:
        job = jobs[0]
        shots = "".join(f'<li data-shot style="--w:{s["frames"]};--done:{s["done"]}%">{e(s["name"])}</li>' for s in job["shots"])
        night = (f'<section class="night pad" id="job" data-key="{e(job["key"])}"><div class="in">{live(job["key"])}'
                 f'<div><h2 id="jobname">{"Rendering now" if job["active"] else "Paused"}</h2><p>{e(job["title"])}</p>'
                 f'<p id="left">{job["left"]}</p></div><b id="percent">{job["percent"]}%</b><ol class="shots">{shots}</ol></div></section>')
    upcoming, slots = {f"{when:%H:%M}": item["title"] for (_, item), when in reversed(youtube.make_plan()[0])}, ""
    for t in sorted(youtube.CONFIG["post_times"]):
        clock = f"{dt.time.fromisoformat(t):%I:%M %p}".lstrip("0")
        slots += f'<li{" data-set" if t in upcoming else ""}><b>{clock}</b>{e(clean(upcoming.get(t, "Open")))}</li>'
    waiting, linked = sum(r[3] == "Waiting for you" for r in rows), youtube.TOKEN.exists()
    facts = (f'<li style="--c:{"var(--jup)" if waiting else "#7be0a8"}">{f"{waiting} waiting for your approval" if waiting else "Nothing waiting for you"}</li>'
             f'<li style="--c:{"#7be0a8" if linked else "#ffffff66"}">YouTube {"connected" if linked else "not connected yet"}</li>')
    pilot = autopilot()
    facts += f'<li style="--c:{"#7be0a8" if pilot else "#ffffff66"}">{e("Autopilot: " + pilot.lower() if pilot else "Autopilot is off")}</li>'
    stamp = {n: int((ROOT / "web" / n).stat().st_mtime) for n in ("app.css", "app.js")}
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{NAME}</title><link rel="stylesheet" href="/web/app.css?v={stamp['app.css']}"></head><body>
<main><section class="stage pad"{art}><div class="art"></div><canvas id="glow" width="18" height="32" aria-hidden="true"></canvas>
<div class="in"><header><a class="brand" href="/">{NAME}</a><ul class="facts">{facts}</ul></header><div class="show">{stage}</div></div></section>{night}
<section class="lib pad"><div class="in"><h2>Library</h2><ul class="wall">{wall}</ul>{old}</div></section>
<section class="times pad"><div class="in"><h2>Daily posting times</h2><ol>{slots}</ol></div></section></main>
<footer class="pad"><div class="in">{NAME} runs only on this laptop. Nothing is posted without your approval.</div></footer>
<script src="/web/app.js?v={stamp['app.js']}"></script></body></html>"""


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
        m = re.fullmatch(r"/live/([\w-]+)(?:\?\d+)?", self.path)
        if m and (frame := newest_frame(m[1])):
            return self.reply(200, frame.read_bytes(), "image/png")
        m = re.fullmatch(r"/web/([\w-]+\.(css|ttf|js))(?:\?v=\d+)?", self.path)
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
        self.reply(303, Location=f"/?show={form['video']}")


if __name__ == "__main__":
    with socket.socket() as s:
        s.settimeout(1)
        running = s.connect_ex(("127.0.0.1", PORT)) == 0
    if "--no-browser" not in sys.argv:
        webbrowser.open(f"http://localhost:{PORT}")
    if not running:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
