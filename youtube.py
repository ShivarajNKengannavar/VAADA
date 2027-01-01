"""Schedule finished videos on YouTube and look up what is trending.

youtube.py login       sign in once, in the browser
youtube.py plan        show what would be uploaded and when (needs no login, changes nothing)
youtube.py schedule    upload approved videos as private, with a publish time on YouTube
youtube.py trends      rank recent Shorts by how far they outperform their channel's size

Videos wait in queue/*.json. Finished uploads are recorded in state/uploads.json, so nothing
is posted twice. YouTube itself publishes at the set time, even with this computer off.
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
SECRET, TOKEN = ROOT / "secrets/client_secret.json", ROOT / "secrets/token.json"
STATE = ROOT / "state/uploads.json"
SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]


def load_state():
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(state):
    STATE.parent.mkdir(exist_ok=True)
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1), encoding="utf-8")
    tmp.replace(STATE)


def decide(key, approve, when=None):
    """Record the owner's decision about a queued video, and the posting time if they chose one."""
    path = ROOT / "queue" / f"{key}.json"
    item = json.loads(path.read_text(encoding="utf-8"))
    item["approved"] = True if approve else "rejected"
    item.pop("publish_at", None)
    if approve and when:
        item["publish_at"] = when.isoformat()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(item, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def service(interactive=False):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and not creds.valid and creds.refresh_token and not interactive:
        creds.refresh(Request())
    elif not creds or not creds.valid:
        if not interactive:
            sys.exit("Not signed in. Run: youtube.py login")
        if not SECRET.exists():
            sys.exit(f"Missing {SECRET}")
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRET), SCOPES).run_local_server(port=0)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def slots(taken, now, count):
    """The next free posting times, in this computer's time zone."""
    earliest, day, found = now + dt.timedelta(minutes=CONFIG["min_lead_minutes"]), now.date(), []
    while len(found) < count:
        for hhmm in sorted(CONFIG["post_times"]):
            when = dt.datetime.combine(day, dt.time.fromisoformat(hhmm)).astimezone()
            if when > earliest and when.isoformat() not in taken and len(found) < count:
                found.append(when)
        day += dt.timedelta(days=1)
    return found


def held_back(ready, state):
    """Parts of a story whose other parts are not approved yet. Nobody should wait for an ending that never comes."""
    there = {(i["series"], i["part"]) for _, i in ready if i.get("series")}
    for key in state:                   # parts that are on YouTube already
        path = ROOT / "queue" / f"{key}.json"
        if path.exists() and (i := json.loads(path.read_text(encoding="utf-8"))).get("series"):
            there.add((i["series"], i["part"]))
    return {key: missing for key, i in ready if i.get("series")
            and (missing := [n for n in range(1, i["parts"] + 1) if (i["series"], n) not in there])}


def make_plan(now=None):
    now = now or dt.datetime.now().astimezone()
    state, ready, waiting = load_state(), [], []
    for path in sorted((ROOT / "queue").glob("*.json")):
        item, key = json.loads(path.read_text(encoding="utf-8")), path.stem
        if key in state:
            if state[key]["status"] != "scheduled":
                waiting.append((key, "an upload was interrupted; check YouTube Studio before retrying"))
            continue
        if not (ROOT / item["video"]).exists():
            waiting.append((key, "video file missing"))
        elif len(item["title"]) > 100:
            waiting.append((key, "title is over 100 characters"))
        elif item.get("song"):          # YouTube lets nobody add a real song from outside its app, and without it the video is silent
            waiting.append((key, "you post this one by hand, with its song"))
        elif CONFIG["require_approval"] and item.get("approved") is not True:
            waiting.append((key, "not approved yet"))
        else:
            ready.append((key, item))
    for key, missing in held_back(ready, state).items():
        waiting.append((key, "waits until every part is approved; missing: " + ", ".join(map(str, missing))))
        ready = [r for r in ready if r[0] != key]
    taken, fixed, free = {v["publish_at"] for v in state.values()}, [], []
    stories = sorted((r for r in ready if r[1].get("series")), key=lambda r: (r[1]["series"], r[1]["part"]))
    ready = [r for r in ready if not r[1].get("series")]
    for key, item in ready:
        when = dt.datetime.fromisoformat(item["publish_at"]) if item.get("publish_at") else None
        if when and when > now + dt.timedelta(minutes=5) and when.isoformat() not in taken:
            fixed.append(((key, item), when))
            taken.add(when.isoformat())
        else:                           # no wish, or its time went by while the laptop was off
            free.append((key, item))
    last = {}                           # when the previous part of each story goes out
    for key, v in state.items():
        path = ROOT / "queue" / f"{key}.json"
        name = json.loads(path.read_text(encoding="utf-8")).get("series") if path.exists() else None
        if name and v.get("publish_at"):
            last[name] = max(last.get(name, now), dt.datetime.fromisoformat(v["publish_at"]))
    for key, item in stories:           # always in order: a chosen time counts only if it is after the part before it
        before = last.get(item["series"], now)
        when = dt.datetime.fromisoformat(item["publish_at"]) if item.get("publish_at") else None
        if not (when and when > max(before, now + dt.timedelta(minutes=5)) and when.isoformat() not in taken):
            when = slots(taken, max(now, before - dt.timedelta(minutes=CONFIG["min_lead_minutes"])), 1)[0]
        fixed.append(((key, item), when))
        taken.add(when.isoformat())
        last[item["series"]] = when
    return sorted(fixed + list(zip(free, slots(taken, now, len(free)))), key=lambda p: p[1]), waiting


def busy_times():
    """Every posting time that is already given to a video."""
    return {v["publish_at"] for v in load_state().values()} | {when.isoformat() for _, when in make_plan()[0]}


MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def read_time(text, now=None):
    """'7:30 pm', 'tomorrow 9 am', 'fri 18:00' or '30 dec 6 pm' as a time. Raises ValueError with a hint for the owner."""
    now = now or dt.datetime.now().astimezone()
    hint = ValueError("I could not read that. Try: 7:30 pm, tomorrow 9 am, or 30 dec 6:15 pm")
    text = text.lower().strip()
    m = re.search(r"(?<!\d)(\d{1,2})(?:[:.](\d\d))?\s*([ap])\.?m\b\.?|(?<!\d)(\d{1,2}):(\d\d)(?!\d)", text)
    if not m:
        raise hint
    hour, minute = int(m[1] or m[4]), int(m[2] or m[5] or 0)
    if m[3]:
        if not 1 <= hour <= 12:
            raise hint
        hour = hour % 12 + (12 if m[3] == "p" else 0)
    elif 1 <= hour <= 12:
        raise ValueError("Is that am or pm? For example: 7:30 pm")
    if hour > 23 or minute > 59:
        raise hint
    rest = " ".join(w for w in re.sub(r"[,.]", " ", text[:m.start()] + " " + text[m.end():]).split() if w not in ("at", "on"))
    day, step = now.date(), None
    if rest in ("tomorrow", "tmrw", "tomorow", "tommorow", "tommorrow"):
        day += dt.timedelta(days=1)
    elif re.fullmatch(r"(mon|tues?|wed(nes)?|thu(rs?)?|fri|sat(ur)?|sun)(day)?", rest):
        day += dt.timedelta(days=(DAYS.index(rest[:3]) - day.weekday()) % 7)
        step = 7
    elif d := re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? ([a-z]{3,9})|([a-z]{3,9}) (\d{1,2})(?:st|nd|rd|th)?", rest):
        month = (d[2] or d[3])[:3]
        if month not in MONTHS:
            raise hint
        try:
            day = dt.date(now.year, MONTHS.index(month) + 1, int(d[1] or d[4]))
            if day < now.date():
                day = day.replace(year=now.year + 1)
        except ValueError:
            raise hint from None
    elif rest == "":
        step = 1
    elif rest != "today":
        raise hint
    when = dt.datetime.combine(day, dt.time(hour, minute)).astimezone()
    if step and when < now + dt.timedelta(minutes=20):
        when = dt.datetime.combine(day + dt.timedelta(days=step), dt.time(hour, minute)).astimezone()
    if when < now + dt.timedelta(minutes=20):
        raise ValueError("Please pick a time at least 20 minutes from now")
    if when > now + dt.timedelta(days=60):
        raise ValueError("Please pick a time in the next 60 days")
    return when


def show(plan, waiting):
    for (key, item), when in plan:
        print(f"{when:%a %d %b %H:%M}  {key}: {item['title']}".encode("ascii", "replace").decode())
    for key, why in waiting:
        print(f"WAITING  {key}: {why}")
    if not plan:
        print("Nothing is ready to schedule.")


def schedule():
    plan, waiting = make_plan()
    show(plan, waiting)
    while plan:                         # one at a time, so a time chosen during an upload still counts
        upload(plan[:1])
        plan = make_plan()[0]
    add_covers()
    add_to_playlists()


def add_covers():
    """Put the cover on each uploaded video, once YouTube has finished processing it."""
    from googleapiclient.http import MediaFileUpload
    state = load_state()
    todo = {k: ROOT / "output" / f"{k}_cover.jpg" for k, v in state.items()
            if v["status"] == "scheduled" and not v.get("cover") and v.get("cover_tries", 0) < 3}
    todo = {k: f for k, f in todo.items() if f.is_file()}
    if not todo:
        return
    yt = service()
    found = yt.videos().list(part="processingDetails", id=",".join(state[k]["video_id"] for k in todo)).execute(num_retries=3)
    ready = {v["id"] for v in found["items"] if v["processingDetails"].get("processingStatus") == "succeeded"}
    for key, file in todo.items():
        if state[key]["video_id"] not in ready:
            continue
        try:
            yt.thumbnails().set(videoId=state[key]["video_id"],
                                media_body=MediaFileUpload(str(file), mimetype="image/jpeg")).execute(num_retries=3)
            state[key]["cover"] = True
            print(f"  cover added: {key}")
        except Exception as e:          # the video itself is fine without it
            state[key]["cover_tries"] = state[key].get("cover_tries", 0) + 1
            print(f"  cover not added: {key}: {e}")
        save_state(state)


def add_to_playlists():
    """One public playlist per story, with its parts in order."""
    state, saved = load_state(), ROOT / "state/playlists.json"
    lists, todo = json.loads(saved.read_text(encoding="utf-8")) if saved.exists() else {}, []
    for key, v in state.items():
        path = ROOT / "queue" / f"{key}.json"
        if v["status"] == "scheduled" and not v.get("listed") and path.exists():
            item = json.loads(path.read_text(encoding="utf-8"))
            if item.get("series"):
                todo.append((item["series"], item["part"], key))
    if not todo:
        return
    yt = service()
    for name, _, key in sorted(todo):
        try:
            if name not in lists:
                made = yt.playlists().insert(part="snippet,status", body={"snippet": {"title": name, "description": "A story in parts, by VAADA."},
                                                                          "status": {"privacyStatus": "public"}}).execute(num_retries=3)
                lists[name] = made["id"]
                saved.write_text(json.dumps(lists, indent=1), encoding="utf-8")
            yt.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": lists[name], "resourceId": {
                "kind": "youtube#video", "videoId": state[key]["video_id"]}}}).execute(num_retries=3)
        except Exception as e:          # tried again at the next upload round
            print(f"  not in the playlist yet: {key}: {e}")
            return
        state[key]["listed"] = True
        save_state(state)


def upload(plan):
    from googleapiclient.http import MediaFileUpload
    yt, state = service(), load_state()
    for (key, item), when in plan:
        # Written before the upload starts, so a crash can never lead to a second copy.
        state[key] = {"status": "uploading", "publish_at": when.isoformat()}
        save_state(state)
        body = {
            "snippet": {"title": item["title"], "description": item["description"],
                        "tags": item["tags"], "categoryId": item.get("category", "27"),
                        "defaultLanguage": "en", "defaultAudioLanguage": "en"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                       "publishAt": when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                       "containsSyntheticMedia": item.get("synthetic", True)},
        }
        request = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(
            str(ROOT / item["video"]), mimetype="video/mp4", chunksize=8 << 20, resumable=True))
        response = None
        while response is None:
            _, response = request.next_chunk(num_retries=5)
        state[key].update(status="scheduled", video_id=response["id"])
        save_state(state)
        print(f"  uploaded https://youtu.be/{response['id']} for {when:%a %d %b %H:%M}")
        srt = ROOT / item.get("captions", "")
        if srt.is_file():
            try:
                yt.captions().insert(part="snippet", body={"snippet": {
                    "videoId": response["id"], "language": "en", "name": "English"}},
                    media_body=MediaFileUpload(str(srt), mimetype="application/octet-stream")).execute(num_retries=3)
            except Exception as e:      # the video itself is fine without the extra subtitle track
                print(f"  subtitle file not added: {e}")


def seconds(iso):
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    d, h, mi, s = (int(x or 0) for x in m.groups()) if m else (0, 0, 0, 0)
    return d * 86400 + h * 3600 + mi * 60 + s


def rank(videos, subscribers, now):
    """Views per day, set against channel size: a small channel with a big hit is the best signal."""
    rows = []
    for v in videos:
        if not 5 <= seconds(v["contentDetails"]["duration"]) <= 90:
            continue
        born = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
        days = max((now - born).total_seconds() / 86400, 1)
        views, subs = int(v["statistics"].get("viewCount", 0)), subscribers.get(v["snippet"]["channelId"], 0)
        rows.append({"score": round(views / days / max(subs, 1000) ** .5, 1), "views": views,
                     "views_per_day": round(views / days), "subscribers": subs,
                     "id": v["id"], "channel": v["snippet"]["channelId"], "title": v["snippet"]["title"], "url": f"https://youtube.com/shorts/{v['id']}"})
    return sorted(rows, key=lambda r: -r["score"])


def find_trends():
    yt, now = service(), dt.datetime.now(dt.timezone.utc)
    after = (now - dt.timedelta(days=21)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = set()
    for q in CONFIG["trend_searches"]:
        found = yt.search().list(part="id", q=q, type="video", videoDuration="short", order="viewCount",
                                 publishedAfter=after, regionCode=CONFIG["region"], relevanceLanguage="en",
                                 maxResults=50).execute(num_retries=3)
        ids |= {i["id"]["videoId"] for i in found["items"]}
    ids, videos = sorted(ids), []
    for i in range(0, len(ids), 50):
        videos += yt.videos().list(part="snippet,statistics,contentDetails",
                                   id=",".join(ids[i:i + 50])).execute(num_retries=3)["items"]
    channels, subs = sorted({v["snippet"]["channelId"] for v in videos}), {}
    for i in range(0, len(channels), 50):
        for c in yt.channels().list(part="statistics", id=",".join(channels[i:i + 50])).execute(num_retries=3)["items"]:
            subs[c["id"]] = int(c["statistics"].get("subscriberCount", 0))
    rows = rank(videos, subs, now)
    out = ROOT / "state/trends.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    return rows


def trends():
    for r in find_trends()[:25]:
        print(f"{r['score']:9} {r['views']:>12,} views {r['subscribers']:>11,} subs  "
              + r["title"].encode("ascii", "ignore").decode())


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "plan"
    if command == "plan":
        show(*make_plan())
    elif command == "login":
        mine = service(interactive=True).channels().list(part="snippet", mine=True).execute()
        print("Signed in to channel:", ", ".join(c["snippet"]["title"] for c in mine.get("items", [])) or "NONE FOUND")
    elif command in ("schedule", "trends"):
        globals()[command]()
    else:
        sys.exit(__doc__)
