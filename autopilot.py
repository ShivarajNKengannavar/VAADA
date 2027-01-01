"""Works through the queue on its own, using no AI service: renders, then uploads what was approved.

Starts at sign-in from a shortcut in the Windows Startup folder. Delete that shortcut to turn it off.
  - renders one queued video at a time, on the charger or on battery, until the battery is nearly empty
  - continues an unfinished render from its last saved frame
  - sends finished videos to the owner's phone for approval, if a Telegram bot is set up
  - uploads only approved videos, and only once YouTube is connected
What it is doing: state/autopilot.json. History: state/autopilot.log
"""
import ctypes
import datetime as dt
import json
import msvcrt
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import telegram_bot

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state"
PYTHON = ROOT / "venv/Scripts/python.exe"
HIDDEN = subprocess.CREATE_NO_WINDOW
GENTLE = HIDDEN | subprocess.BELOW_NORMAL_PRIORITY_CLASS       # the laptop stays usable while it renders
PAUSE, UPLOAD_EVERY, MAX_FAILURES, SIGNAL_EVERY = 30, 5 * 60, 2, 5 * 60
STOP_AT, START_AT = 15, 20                                    # battery percent: stop rendering, and enough to start one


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


def battery():
    """(charger connected, percent left). A computer without a battery counts as connected."""
    p = Power()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p)) or p.percent > 100:
        return True, 100
    return p.ac == 1, p.percent


def enough_power(least):
    plugged, percent = battery()
    return plugged or percent > least


def keep_awake(on):
    """Stop Windows from sleeping when idle, so approvals and uploads get through. The screen may still turn off."""
    return ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if on else 0)) & 0xFFFFFFFF


class PowerWatch:
    """Tells the owner at once when the charger stops, when the battery is nearly empty, and when power is back."""
    def __init__(self):
        self.off = self.told = self.low = False
        self.count = 0

    def look(self, plugged, percent, waiting):
        """Called every few seconds. waiting: is there a video to render?"""
        self.count = self.count + 1 if plugged == self.off else 0          # the opposite of what we last believed
        if self.count >= 3:                                                # ignores a loose plug that comes straight back
            self.off, self.count = not plugged, 0
            log(f"Charger {'stopped' if self.off else 'connected'}, battery {percent}%")
            if self.off and waiting:
                self.told = True
                telegram_bot.notify(f"\U0001f50c The charger stopped at {dt.datetime.now():%I:%M %p}. Battery: {percent}%.\n"
                                    f"I keep rendering on battery and stop at {STOP_AT}%. Please check the plug or the power.")
            elif not self.off:
                if self.told:
                    telegram_bot.notify(f"\u2705 The charger is back. Battery: {percent}%.")
                self.told = self.low = False
        if self.off and percent <= STOP_AT and not self.low:
            self.low = True
            if waiting:
                self.told = True
                telegram_bot.notify(f"\U0001faab Battery {percent}%: rendering is paused and the laptop may go to sleep. Nothing is lost.\n"
                                    "Plug in the charger and wake the laptop to continue.")


def watch_power():
    watch = PowerWatch()
    while True:
        try:
            watch.look(*battery(), next_video() is not None)
        except Exception as e:
            log(f"Power watch problem: {type(e).__name__}: {e}")
        time.sleep(10)


def alive_signal():
    """Tell the online monitor that the laptop is on. It alerts the owner when these signals stop.

    The address is in secrets/monitor_url.txt; without it nothing is sent. The signal carries no details."""
    path = ROOT / "secrets/monitor_url.txt"
    url = path.read_text(encoding="utf-8-sig").strip() if path.exists() else ""
    if not re.fullmatch(r"https://hc-ping\.com/[0-9a-fA-F-]{36}", url):
        return False
    request = urllib.request.Request(url, headers={"User-Agent": "laptop"})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return answer.status == 200


def signal_loop():
    last = None
    while True:
        try:
            now = "Online monitor: connected" if alive_signal() else None
        except Exception as e:                     # no internet; never log the address
            now = f"Online monitor: no connection ({type(e).__name__})"
        if now != last and now:
            log(now)
        last = now
        time.sleep(SIGNAL_EVERY if now and now.endswith(" connected") else 60)


def rest():
    """Let Windows sleep, after giving the last messages up to two minutes to reach the phone."""
    end = time.monotonic() + 120
    while telegram_bot.pending() and time.monotonic() < end and not battery()[0]:
        time.sleep(2)
    keep_awake(False)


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
    """The finished file has sound, and is as long as its narration, or a little longer with the logo at the end."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration", "-of", "json",
                          str(ROOT / item["video"])], capture_output=True, text=True, creationflags=HIDDEN)
    try:
        info = json.loads(out.stdout)
        want = json.loads((ROOT / "build" / key / "timing.json").read_text())["total"]
        return {s["codec_type"] for s in info["streams"]} >= {"video", "audio"} and -1 < float(info["format"]["duration"]) - want < 3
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
            while job.poll() is None:
                status(f"Rendering {key}")
                time.sleep(min(PAUSE, 10))
                if not enough_power(STOP_AT):
                    stop_tree(job)
                    log(f"Battery nearly empty, {key} paused; it continues from its last frame")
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
    threading.Thread(target=watch_power, daemon=True).start()
    threading.Thread(target=signal_loop, daemon=True).start()
    while True:
        try:
            open_page()
            job = next_video()
            if battery()[0] or ((job or telegram_bot.undelivered()) and enough_power(START_AT)):
                keep_awake(True)
            else:                                  # on battery with nothing to make or deliver, or nearly empty
                rest()
            if not job:
                status("Nothing to render")
            elif not enough_power(START_AT):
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
