"""Sends each finished video to the owner's phone with Approve and Reject buttons. Runs inside autopilot.py.

The bot obeys one person only: whoever first sends the code in secrets/telegram_code.txt.
Telegram keeps button taps for about a day, so a tap made while the laptop is off still counts later.
"""
import datetime as dt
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
_sending = {"busy": False, "news": []}              # the video on its way to the phone, and what became of it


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
    base = {"owner": None, "offset": 0, "sent": {}, "covers": {}, "tries": {}, "asking": None, "wrong": 0}
    return base | (json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {})


def undelivered(hours=3):
    """Is a freshly finished video still on its way to the phone, or an approved one on its way to YouTube?

    Only for a few hours after it was finished or approved, so a day without internet does not empty the battery."""
    state, uploaded = load(), youtube.load_state()
    for path in (ROOT / "queue").glob("*.json"):
        item = json.loads(path.read_text(encoding="utf-8"))
        file = ROOT / item["video"]
        if path.stem in uploaded or not file.is_file() or time.time() - max(file.stat().st_mtime, path.stat().st_mtime) > hours * 3600:
            continue
        if item.get("approved") is False and state["owner"] and token() and state["sent"].get(path.stem) != int(file.stat().st_mtime):
            return True
    return any(time.time() - (ROOT / "queue" / f"{key}.json").stat().st_mtime < hours * 3600 for (key, _), _ in youtube.make_plan()[0])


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
    pick = [one("\U0001f552 Change the time" if chosen == "a" else "\U0001f552 Choose the time", "c")]
    return {"inline_keyboard": [row.get(chosen, [one("\u2705 Approve", "a"), one("\u274c Reject", "r")]), pick]}


def time_buttons(key, version):
    """The next free posting times, two in a row."""
    now = dt.datetime.now().astimezone()
    free = [{"text": f"{w:%a %d %b}, {w:%I:%M %p}".replace(", 0", ", "), "callback_data": f"t:{version}:{key}:{w:%Y%m%d%H%M}"}
            for w in youtube.slots(youtube.busy_times(), now, 8)]
    return {"inline_keyboard": [free[i:i + 2] for i in range(0, len(free), 2)]
            + [[{"text": "\u2328 Type another time", "callback_data": f"o:{version}:{key}"}, {"text": "\u2b05 Back", "callback_data": f"b:{version}:{key}"}]]}


def by_hand(item):
    """What to do with a video that needs a real song, which only the apps themselves may add."""
    return (f"\U0001f3b5 Post this one yourself, with the song \"{item['song']}\". In the Instagram or YouTube app: "
            f"choose this video, tap Add music (or Add sound), pick the song and move it until {item['song_at']}. Keep the original sound on.")


def describe(item, line):
    tags = " ".join(dict.fromkeys(re.findall(r"#\w+", item["title"] + " " + item["description"])))
    title = re.sub(r"\s*#\w+", "", item["title"]).strip()
    return f"{title}\n\n{line}\n\n{tags}"[:1000]


def posting_time(key):
    return next((f"{when:%a %d %b, %I:%M %p}" for (k, _), when in youtube.make_plan()[0] if k == key), None)


def start(job):
    threading.Thread(target=job, daemon=True).start()


def report(*news):
    with _guard:
        _sending["news"].append(news)


def deliver(owner, key, version, text, file, cover, keyboard):
    """Send one video. Runs beside the bot, because on a slow connection it can take many minutes."""
    try:
        if cover:
            call("sendPhoto", photo=cover, wait=120, chat_id=str(owner), caption="Cover for the next video." + (" Approving the video approves this too." if keyboard else ""))
            report("cover", key, version)
        if file.stat().st_size > MAX_BYTES:
            call("sendMessage", chat_id=owner, text=text + "\n\nToo big to send here. Watch it on the laptop first.", **keyboard)
        else:
            call("sendVideo", video=file, wait=900, chat_id=str(owner), caption=text, width="1080", height="1920",
                 supports_streaming="true", **keyboard)
        report("sent", key, version)
    except Exception as e:
        report("failed", key, f"{e}" if isinstance(e, (RuntimeError, ConnectionError)) else type(e).__name__)
    finally:
        _sending["busy"] = False


def collect(state, log):
    """Write down what became of the videos that were on their way."""
    with _guard:
        news, _sending["news"] = _sending["news"], []
    for what, key, detail in news:
        if what == "failed":
            tries = state["tries"].get(key, [0, 0])[0] + 1
            state["tries"][key] = [tries, time.time() + 60 * min(tries, 10)]
            log(f"Telegram: {key} not sent yet, try {tries}: {detail}")
            if tries == 2:
                notify(f"\u23f3 The video \"{key}\" is ready, but the connection is too weak to send it. I keep trying.")
        else:
            state["sent" if what == "sent" else "covers"][key] = detail
            if what == "sent":
                state["tries"].pop(key, None)
                log(f"Sent {key} to the phone")
    if news:
        save(state)


def send_new_videos(state, log):
    collect(state, log)
    uploaded = youtube.load_state()
    for path in sorted((ROOT / "queue").glob("*.json"), key=lambda p: p.stat().st_mtime):
        key, item = path.stem, json.loads(path.read_text(encoding="utf-8"))
        file = ROOT / item["video"]
        if key in uploaded or item.get("approved") is not False or not file.is_file():
            continue
        version = int(file.stat().st_mtime)
        if state["sent"].get(key) == version or state["tries"].get(key, [0, 0])[1] > time.time():
            continue
        if _sending["busy"]:
            return
        cover = ROOT / "output" / f"{key}_cover.jpg"
        cover = cover if cover.is_file() and state["covers"].get(key) != version else None
        _sending["busy"] = True
        text = describe(item, by_hand(item) if item.get("song") else "Ready for you to watch. Post it?")
        keyboard = {} if item.get("song") else {"reply_markup": buttons(key, version)}
        start(lambda: deliver(state["owner"], key, version, text, file, cover, keyboard))
        collect(state, log)
        return


def refresh(place, key, version, line, keyboard):
    """Rewrite the message that holds the buttons."""
    item = json.loads((ROOT / "queue" / f"{key}.json").read_text(encoding="utf-8"))
    edit, field = ("editMessageCaption", "caption") if place["video"] else ("editMessageText", "text")
    try:
        call(edit, chat_id=place["chat"], message_id=place["id"], reply_markup=keyboard, **{field: describe(item, line)})
    except RuntimeError as e:
        if "not modified" not in str(e):            # the same button tapped twice
            raise


def approve(key, when=None):
    youtube.decide(key, True, when)
    when = posting_time(key)
    line = f"\u2705 Approved. Posting time: {when}." if when else "\u2705 Approved."
    if not when and json.loads((ROOT / "queue" / f"{key}.json").read_text(encoding="utf-8")).get("series"):
        return line + " This story is posted once every part is approved."
    return line if youtube.TOKEN.exists() else line + " It uploads once YouTube is connected."


def problem(key, version):
    """Why this button no longer works, or None."""
    path = ROOT / "queue" / f"{key}.json"
    if not path.is_file():
        return "That video is no longer in the queue"
    file = ROOT / json.loads(path.read_text(encoding="utf-8"))["video"]
    if key in youtube.load_state():
        return "Too late to change here: it is already on YouTube"
    if not file.is_file() or int(file.stat().st_mtime) != int(version):
        return "This is an old version. Please use the newest message"


def decide(tap, state):
    """Handle a tap on a button; returns the short text shown on the phone."""
    m = re.fullmatch(r"([arcob]):(\d+):([\w-]+)|(t):(\d+):([\w-]+):(\d{12})", tap.get("data", ""))
    if not m:
        return "That button no longer works"
    do, version, key = (m[1], m[2], m[3]) if m[1] else (m[4], m[5], m[6])
    if wrong := problem(key, version):
        return wrong
    message = tap.get("message")
    place = {"chat": message["chat"]["id"], "id": message["message_id"], "video": "video" in message} if message else None
    if do in "cob" and not place:
        return "This message is too old. Please use Approve or Reject"
    if do == "c":
        refresh(place, key, version, "\U0001f552 When should it be posted? Choosing a time also approves the video.", time_buttons(key, version))
        return "Choose a time"
    if do == "o":
        state["asking"] = {"key": key, "version": version, "place": place}
        save(state)
        call("sendMessage", chat_id=state["owner"], text="Send me the time, for example:\n7:30 pm\ntomorrow 9 am\n30 dec 6:15 pm")
        return "Type the time in the chat"
    if do == "b":
        item = json.loads((ROOT / "queue" / f"{key}.json").read_text(encoding="utf-8"))
        chosen = {True: "a", "rejected": "r"}.get(item.get("approved"))
        line = f"\u2705 Approved. Posting time: {posting_time(key)}." if chosen == "a" else "\u274c Rejected. It will not be posted." if chosen else "Ready for you to watch. Post it?"
        state["asking"] = None
        refresh(place, key, version, line, buttons(key, version, chosen))
        return "OK"
    when = None
    if do == "t":
        when = dt.datetime.strptime(m[7], "%Y%m%d%H%M").astimezone()
        if when < dt.datetime.now().astimezone() + dt.timedelta(minutes=20):
            return "That time has passed. Please choose another"
        own = json.loads((ROOT / "queue" / f"{key}.json").read_text(encoding="utf-8")).get("publish_at")
        if when.isoformat() in youtube.busy_times() and when.isoformat() != own:
            return "Another video has that time now. Please choose another"
    state["asking"] = None
    if do == "r":
        youtube.decide(key, False)
        line = "\u274c Rejected. It will not be posted."
    else:
        line = approve(key, when)
    if place:
        refresh(place, key, version, line, buttons(key, version, "r" if do == "r" else "a"))
    return "Rejected" if do == "r" else "Approved"


def typed_time(text, state):
    """The owner typed a posting time; returns the answer."""
    ask = state["asking"]
    if wrong := problem(ask["key"], ask["version"]):
        state["asking"] = None
        return wrong
    try:
        when = youtube.read_time(text)
    except ValueError as e:
        return str(e)
    if when.isoformat() in youtube.busy_times():
        return "Another video already has that time. Please send a different one"
    line = approve(ask["key"], when)
    state["asking"] = None
    try:
        refresh(ask["place"], ask["key"], ask["version"], line, buttons(ask["key"], ask["version"], "a"))
    except RuntimeError:
        pass                                        # the message was deleted; the answer below still says it
    return line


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
        save(state)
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
        asked = state["asking"] and text and not text.startswith("/")
        call("sendMessage", chat_id=who, text=typed_time(text, state) if asked else summary())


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


def step(state, wait=25, log=print):
    """Send what is waiting, then listen for taps for a while."""
    if state["owner"]:
        send_new_videos(state, log)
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
                step(load(), log=log)
                last = None
            else:
                time.sleep(30)
        except Exception as e:
            now = f"Telegram: {e}" if isinstance(e, (RuntimeError, ConnectionError)) else f"Telegram: {type(e).__name__}"
            if now != last:
                log(now)
                last = now
            time.sleep(30)
