"""Sends each finished video to the owner's phone with Approve and Reject buttons. Runs inside autopilot.py.

The bot obeys one person only: whoever first sends the code in secrets/telegram_code.txt.
Telegram keeps button taps for about a day, so a tap made while the laptop is off still counts later.
"""
import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import youtube

ROOT = Path(__file__).resolve().parent
MAX_BYTES, MAX_WRONG, BEAT_EVERY = 49_000_000, 10, 600
_outbox, _guard = [], threading.Lock()


def notify(text):
    """Queue a short message for the owner; it is sent when there is internet."""
    with _guard:
        _outbox.append(text)


def pending():
    """Messages that have not reached the phone yet."""
    with _guard:
        return len(_outbox)


def token():
    path = ROOT / "secrets/telegram_token.txt"
    text = path.read_text(encoding="utf-8-sig").strip() if path.is_file() else ""
    return text if re.fullmatch(r"\d{8,12}:[\w-]{30,}", text) else None


def pairing_code():
    path = ROOT / "secrets/telegram_code.txt"
    if not path.is_file():
        path.write_text(f"{secrets.randbelow(900000) + 100000}", encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


def load():
    path = ROOT / "state/telegram.json"
    base = {"owner": None, "offset": 0, "sent": {}, "wrong": 0}
    return base | (json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {})


def save(state):
    tmp = ROOT / "state/telegram.tmp"
    tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
    tmp.replace(ROOT / "state/telegram.json")


def call(method, video=None, photo=None, document=None, wait=30, **fields):
    """One request to Telegram. Errors never contain the token."""
    url = f"https://api.telegram.org/bot{token()}/{method}"
    file = video or photo or document
    if file:
        mark = secrets.token_hex(16)
        body = b"".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n'.encode()
                        + (v if isinstance(v, str) else json.dumps(v)).encode() + b"\r\n" for k, v in fields.items())
        body += (f'--{mark}\r\nContent-Disposition: form-data; name="{"video" if video else "photo" if photo else "document"}"; filename="{file.name}"\r\n'
                 f"Content-Type: {'video/mp4' if video else 'image/jpeg' if photo else 'application/octet-stream'}\r\n\r\n").encode() + file.read_bytes() + f"\r\n--{mark}--\r\n".encode()
        kind = f"multipart/form-data; boundary={mark}"
    else:
        body, kind = json.dumps(fields).encode(), "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, {"Content-Type": kind}), timeout=wait) as r:
            return json.load(r)["result"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Telegram refused {method}: {json.load(e).get('description', e.code)}") from None
    except OSError as e:
        raise ConnectionError(f"No connection to Telegram ({type(e).__name__})") from None


def buttons(key, version, chosen=None):
    def one(label, do):
        return {"text": label, "callback_data": f"{do}:{version}:{key}"}
    row = {"a": [one("Reject instead", "r")], "r": [one("Approve instead", "a")]}
    return {"inline_keyboard": [row.get(chosen, [one("✅ Approve", "a"), one("❌ Reject", "r")])]}


def describe(item, line):
    tags = " ".join(dict.fromkeys(re.findall(r"#\w+", item["title"] + " " + item["description"])))
    title = re.sub(r"\s*#\w+", "", item["title"]).strip()
    return f"{title}\n\n{line}\n\n{tags}"[:1000]


def posting_time(key):
    return next((f"{when:%a %d %b, %I:%M %p}" for (k, _), when in youtube.make_plan()[0] if k == key), None)


def send_new_videos(state):
    uploaded = youtube.load_state()
    for path in sorted((ROOT / "queue").glob("*.json"), key=lambda p: p.stat().st_mtime):
        key, item = path.stem, json.loads(path.read_text(encoding="utf-8"))
        file = ROOT / item["video"]
        if key in uploaded or item.get("approved") is not False or not file.is_file():
            continue
        version = int(file.stat().st_mtime)
        if state["sent"].get(key) == version:
            continue
        text = describe(item, "Ready for you to watch. Post it?")
        cover = ROOT / "output" / f"{key}_cover.jpg"
        if cover.is_file():
            call("sendPhoto", photo=cover, wait=300, chat_id=str(state["owner"]), caption="Cover for the next video. Approving the video approves this too.")
        if file.stat().st_size > MAX_BYTES:
            call("sendMessage", chat_id=state["owner"], text=text + "\n\nToo big to send here. Watch it on the laptop first.",
                 reply_markup=buttons(key, version))
        else:
            call("sendVideo", video=file, wait=900, chat_id=str(state["owner"]), caption=text, width="1080", height="1920",
                 supports_streaming="true", reply_markup=buttons(key, version))
        state["sent"][key] = version
        save(state)


def decide(tap, state):
    """Handle a tap on Approve or Reject; returns the short text shown on the phone."""
    m = re.fullmatch(r"([ar]):(\d+):([\w-]+)", tap.get("data", ""))
    path = ROOT / "queue" / f"{m[3]}.json" if m else None
    if not path or not path.is_file():
        return "That video is no longer in the queue"
    item, key = json.loads(path.read_text(encoding="utf-8")), m[3]
    file = ROOT / item["video"]
    if key in youtube.load_state():
        return "Too late to change here: it is already on YouTube"
    if not file.is_file() or int(file.stat().st_mtime) != int(m[2]):
        return "This is an old version. Please use the newest message"
    youtube.decide(key, m[1] == "a")
    if m[1] == "a":
        when = posting_time(key)
        line = f"✅ Approved. Next free posting time: {when}." if when else "✅ Approved."
        if not youtube.TOKEN.exists():
            line += " It uploads once YouTube is connected."
    else:
        line = "❌ Rejected. It will not be posted."
    message = tap.get("message")
    if message:
        edit = "editMessageCaption" if "video" in message else "editMessageText"
        field = {"caption" if "video" in message else "text": describe(item, line)}
        call(edit, chat_id=message["chat"]["id"], message_id=message["message_id"],
             reply_markup=buttons(key, m[2], m[1]), **field)
    return "Approved" if m[1] == "a" else "Rejected"


def summary():
    try:
        doing = json.loads((ROOT / "state/autopilot.json").read_text(encoding="utf-8"))["doing"]
    except (OSError, ValueError, KeyError):
        doing = "Unknown"
    if doing.startswith("Rendering "):
        try:
            build = ROOT / "build" / doing.split()[1]
            total = sum(s["frames"] for s in json.loads((build / "timing.json").read_text(encoding="utf-8"))["shots"])
            doing += f", {len(list((build / 'frames').glob('f_*.png')))} of {total} pictures"
        except (OSError, ValueError, KeyError):
            pass
    waiting = [k for k, why in youtube.make_plan()[1] if why == "not approved yet"]
    return f"Laptop: {doing}\nWaiting for you: {', '.join(waiting) or 'nothing'}"


def handle(update, state):
    if tap := update.get("callback_query"):
        if tap["from"]["id"] != state["owner"]:
            return
        answer = decide(tap, state)
        try:
            call("answerCallbackQuery", callback_query_id=tap["id"], text=answer)
        except RuntimeError:
            pass                                    # the tap is old; the message itself already shows the result
        return
    message = update.get("message") or {}
    chat, text = message.get("chat", {}), message.get("text", "")
    if chat.get("type") != "private":
        return
    who = message["from"]["id"]
    if state["owner"] is None:
        words = text.replace("/start", " ").split()
        if state["wrong"] < MAX_WRONG and words and secrets.compare_digest(words[0].encode(), pairing_code().encode()):
            state["owner"] = who
            save(state)
            call("sendMessage", chat_id=who, text="Connected. Finished videos will arrive here for your approval.\n\n"
                                                  "Send /status any time to see what the laptop is doing.")
        elif words:
            state["wrong"] += 1
        else:
            call("sendMessage", chat_id=who, text="This is a private bot. Send your 6-digit code to connect.")
    elif who == state["owner"]:
        call("sendMessage", chat_id=who, text=summary())


def heartbeat(state, now=None):
    """Keep one pinned message fresh, so the owner can see from anywhere whether the laptop is still working."""
    now = now or time.time()
    beat = state.setdefault("heartbeat", {"id": None, "at": 0})
    if 0 <= now - beat["at"] < BEAT_EVERY:
        return
    text = (f"\U0001f7e2 Working at {time.strftime('%I:%M %p, %d %b', time.localtime(now))}\n{summary()}\n\n"
            "This updates every 10 minutes. If the time is old, the laptop is asleep, off or without internet.")
    beat["at"] = now                                # counted before trying, so a refusal can never cause a flood of messages
    try:
        if beat["id"] is None:
            raise RuntimeError("no message yet")
        call("editMessageText", chat_id=state["owner"], message_id=beat["id"], text=text)
    except RuntimeError:                            # first time, or the owner deleted it
        save(state)
        beat["id"] = call("sendMessage", chat_id=state["owner"], text=text, disable_notification=True).get("message_id")
        save(state)
        try:
            call("pinChatMessage", chat_id=state["owner"], message_id=beat["id"], disable_notification=True)
        except RuntimeError:
            pass                                    # it still works unpinned
    save(state)


def step(state, wait=25):
    """Send what is waiting, then listen for taps for a while."""
    if state["owner"]:
        send_new_videos(state)
        while _outbox:
            call("sendMessage", chat_id=state["owner"], text=_outbox[0])
            with _guard:
                _outbox.pop(0)
        heartbeat(state)
    for update in call("getUpdates", wait=wait + 15, offset=state["offset"], timeout=wait,
                       allowed_updates=["message", "callback_query"]):
        try:
            handle(update, state)
        finally:
            state["offset"] = update["update_id"] + 1
            save(state)


def run(log):
    """Runs for ever in its own thread; waits quietly while there is no token or no internet."""
    last = None
    while True:
        try:
            if token():
                pairing_code()
                step(load())
                last = None
            else:
                time.sleep(30)
        except Exception as e:
            problem = f"Telegram: {e}" if isinstance(e, (RuntimeError, ConnectionError)) else f"Telegram: {type(e).__name__}"
            if problem != last:
                log(problem)
                last = problem
            time.sleep(30)
