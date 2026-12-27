"""Works through the queue on its own, using no AI service: renders, then uploads what was approved.

Starts at sign-in from a shortcut in the Windows Startup folder. Delete that shortcut to turn it off.
  - renders one queued video at a time, and only while the charger is connected
  - continues an unfinished render from its last saved frame
  - sends finished videos to the owner's phone for approval, if a Telegram bot is set up
  - uploads only approved videos, and only once YouTube is connected
What it is doing: state/autopilot.json. History: state/autopilot.log
"""
import ctypes
import datetime as dt
import json
import msvcrt
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import telegram_bot

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state"
PYTHON = ROOT / "venv/Scripts/python.exe"
HIDDEN = subprocess.CREATE_NO_WINDOW
GENTLE = HIDDEN | subprocess.BELOW_NORMAL_PRIORITY_CLASS       # the laptop stays usable while it renders
PAUSE, UPLOAD_EVERY, MAX_FAILURES, ALERT_AFTER = 30, 5 * 60, 2, 2 * 60


def log(text):
    path = STATE / "autopilot.log"
    if path.exists() and path.stat().st_size > 500_000:
        path.replace(path.with_suffix(".old.log"))
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")


def status(text, _last=[None]):
    if text != _last[0]:
        log(text)
        _last[0] = text
    tmp = STATE / "autopilot.tmp"
    tmp.write_text(json.dumps({"doing": text, "time": time.time()}), encoding="utf-8")
    tmp.replace(STATE / "autopilot.json")


class Power(ctypes.Structure):
    _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte),
                ("saver", ctypes.c_ubyte), ("left", ctypes.c_ulong), ("full", ctypes.c_ulong)]


def charging():
    p = Power()
    return bool(ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p))) and p.ac == 1


def keep_awake(on):
    """Stop Windows from sleeping when idle, so approvals and uploads get through. The screen may still turn off."""
    return ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if on else 0)) & 0xFFFFFFFF


_wait = {"since": None, "told": False}


def charger_alert(title):
    """Tell the owner once when a video has been waiting for the charger; None means nothing is waiting."""
    if title is None:
        _wait.update(since=None, told=False)
        return
    if _wait["since"] is None:
        _wait["since"] = time.monotonic()
    if not _wait["told"] and time.monotonic() - _wait["since"] >= ALERT_AFTER:
        _wait["told"] = True
        telegram_bot.notify(f"🔌 Please plug in the charger. \"{title}\" is waiting to render.")


def failures():
    path = STATE / "failures.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def record_failure(key):
    seen = failures()
    seen[key] = seen.get(key, 0) + 1
    (STATE / "failures.json").write_text(json.dumps(seen), encoding="utf-8")


def next_video():
    """The oldest queued video that has a script but no finished file."""
    seen = failures()
    for path in sorted((ROOT / "queue").glob("*.json"), key=lambda p: p.stat().st_mtime):
        item = json.loads(path.read_text(encoding="utf-8"))
        if (not (ROOT / item["video"]).exists() and (ROOT / "stories" / path.name).exists()
                and item.get("approved") != "rejected" and not item.get("hold") and seen.get(path.stem, 0) < MAX_FAILURES):
            return path.stem, item
    return None


def someone_else_renders():
    """True while a video is being made by hand; two at once would run out of memory."""
    query = ("@(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'blender.exe' -or "
             "($_.Name -like 'python*' -and $_.CommandLine -like '*make_video.py*') }).Count")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", query], capture_output=True, text=True,
                         creationflags=HIDDEN, timeout=90)
    return out.stdout.strip() != "0"


def looks_right(key, item):
    """The finished file has sound, and is as long as its narration."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json",
                          str(ROOT / item["video"])], capture_output=True, text=True, creationflags=HIDDEN)
    try:
        info = json.loads(out.stdout)
        want = json.loads((ROOT / "build" / key / "timing.json").read_text())["total"]
        return {s["codec_type"] for s in info["streams"]} >= {"video", "audio"} and abs(float(info["format"]["duration"]) - want) < 1
    except (ValueError, KeyError, OSError):
        return False


def stop_tree(process):
    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, creationflags=HIDDEN)
    process.wait()


def render(key, item):
    for leftover in (ROOT / "build" / key).glob("**/_partial_*.png"):
        leftover.unlink(missing_ok=True)
    with open(STATE / "render.log", "a", encoding="utf-8") as out:
        job = subprocess.Popen([str(PYTHON), str(ROOT / "make_video.py"), str(ROOT / "stories" / f"{key}.json")],
                               stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=GENTLE)
        try:
            unplugged = 0
            while job.poll() is None:
                status(f"Rendering {key}")
                time.sleep(min(PAUSE, 10))
                unplugged = 0 if charging() else unplugged + 1
                if unplugged >= 3:                 # ignores a loose plug that comes straight back
                    stop_tree(job)
                    keep_awake(False)
                    log(f"Charger removed, {key} paused; it continues from its last frame")
                    return
        except BaseException:
            stop_tree(job)
            raise
    if job.returncode == 0 and looks_right(key, item):
        log(f"Finished {key}; waiting for approval")
    else:
        (ROOT / item["video"]).exists() and (ROOT / item["video"]).replace(STATE / f"{key}.failed.mp4")
        record_failure(key)
        log(f"{key} failed (code {job.returncode}); see build/{key}/*.log and state/render.log")
        telegram_bot.notify(f"Problem: the video \"{key}\" did not render properly.")


def upload():
    if not (ROOT / "secrets/token.json").exists():
        return
    try:
        out = subprocess.run([str(PYTHON), str(ROOT / "youtube.py"), "schedule"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", creationflags=HIDDEN, timeout=3600)
    except subprocess.TimeoutExpired:
        log("Upload took too long; check YouTube Studio")
        return
    for line in out.stdout.splitlines():
        if "uploaded" in line:
            log(line.strip())
            telegram_bot.notify("Scheduled on YouTube: " + line.strip().removeprefix("uploaded "))
        elif "cover" in line and "added" in line:
            log(line.strip())
    if out.returncode:
        log("Upload did not work: " + (out.stderr.strip().splitlines() or ["unknown reason"])[-1][:300])


def insights():
    """Reports on our videos and the weekly winners; insights.py decides what is due."""
    if not (ROOT / "secrets/token.json").exists():
        return
    out = subprocess.run([str(PYTHON), str(ROOT / "insights.py"), "tick"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", creationflags=HIDDEN, timeout=900)
    for line in out.stdout.splitlines():
        if line.startswith("NOTIFY "):
            telegram_bot.notify(json.loads(line[7:]))
            log("Sent a report to the phone")
    if out.returncode:
        raise RuntimeError("insights: " + (out.stderr.strip().splitlines() or ["unknown reason"])[-1][:300])


def upload_loop():
    """Uploads run beside the renders, which take hours. Reports are checked every hour."""
    checked = None
    while True:
        try:
            upload()
            if checked is None or time.monotonic() - checked >= 3600:
                checked = time.monotonic()
                insights()
        except Exception as e:
            log(f"Upload problem: {type(e).__name__}: {e}")
        time.sleep(UPLOAD_EVERY)


def open_page():
    with socket.socket() as s:
        s.settimeout(1)
        if s.connect_ex(("127.0.0.1", 8765)) == 0:
            return
    subprocess.Popen([str(ROOT / "venv/Scripts/pythonw.exe"), str(ROOT / "dashboard.py"), "--no-browser"],
                     creationflags=subprocess.DETACHED_PROCESS)


def main():
    STATE.mkdir(exist_ok=True)
    lock = open(STATE / "autopilot.lock", "w")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return                                     # already running
    log("Started")
    threading.Thread(target=telegram_bot.run, args=(log,), daemon=True).start()
    threading.Thread(target=upload_loop, daemon=True).start()
    while True:
        try:
            open_page()
            keep_awake(charging())
            job = next_video()
            charger_alert(job[1].get("title", job[0]).split(" #")[0] if job and not charging() else None)
            if not job:
                status("Nothing to render")
            elif not charging():
                status("Waiting for the charger")
            elif someone_else_renders():
                status("Waiting for another render to finish")
            else:
                render(*job)
        except Exception as e:                     # one bad moment must not end the night
            log(f"Problem: {type(e).__name__}: {e}")
        time.sleep(PAUSE)


if __name__ == "__main__":
    sys.exit(main())
