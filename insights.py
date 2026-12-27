"""Learn what works, using only YouTube's own numbers and no AI service.

insights.py winners     find Shorts with 3x or more their channel's usual views, and which title styles win
insights.py report      how our own videos did three days after going public
insights.py tick        what the autopilot runs: report when due, winners once a week
Lines starting with NOTIFY are sent to the owner's phone. Results: state/winners.json, hooks.json, results.json
"""
import datetime as dt
import json
import re
import statistics
import sys

import hashtags
import youtube

HIT, FLOP, CHECK_DAYS, WEEK, MAX_CHANNELS = 3, .5, 3, 7, 45
STYLES = [("What if...", r"^what if\b"), ("What's inside...", r"\binside\b"), ("What happens...", r"\bwhat (actually |really )?happens\b"),
          ("Why...", r"^why\b"), ("How it works", r"^how\b|\bworks?\b"), ("Which / biggest", r"^(which|whose)\b|\b(biggest|largest|smallest|comparison)\b"),
          ("Myth / mistake", r"\b(wrong|myth|never|stop|don'?t)\b"), ("Other question", r"\?")]


def read(name, default):
    path = youtube.ROOT / "state" / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def write(name, data):
    path = youtube.ROOT / "state" / name
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def notify(text):
    print("NOTIFY " + json.dumps(text))            # plain ASCII, so any console can carry it


def plain(title):
    return re.sub(r"\s+", " ", re.sub(r"#\w+", "", title)).strip(" |-")


def style(title):
    return next((name for name, pattern in STYLES if re.search(pattern, plain(title).lower())), "Statement")


def usual_views(yt, channel, skip):
    """The middle view count of a channel's recent Shorts, without the video being judged."""
    from googleapiclient.errors import HttpError
    for prefix in ("UUSH", "UU"):                  # its Shorts, or all its uploads when that list is missing
        try:
            items = yt.playlistItems().list(part="contentDetails", playlistId=prefix + channel[2:], maxResults=30).execute(num_retries=2)["items"]
        except HttpError:
            continue
        ids = [i["contentDetails"]["videoId"] for i in items if i["contentDetails"]["videoId"] != skip]
        if len(ids) >= 5:
            found = yt.videos().list(part="statistics", id=",".join(ids)).execute(num_retries=2)["items"]
            views = [int(v["statistics"]["viewCount"]) for v in found if "viewCount" in v["statistics"]]
            if len(views) >= 5:
                return statistics.median(views)
    return None


def winners():
    rows, yt, seen, out = youtube.find_trends(), youtube.service(), set(), []
    for r in rows:
        if r["channel"] in seen:
            continue
        seen.add(r["channel"])
        usual = usual_views(yt, r["channel"], r["id"])
        if usual is not None:
            out.append(r | {"usual": round(usual), "times": round(r["views"] / max(usual, 1), 1), "style": style(r["title"])})
        if len(seen) >= MAX_CHANNELS:
            break
    hits = sorted((r for r in out if r["times"] >= HIT), key=lambda r: -r["times"])
    groups = {}
    for r in out:
        groups.setdefault(r["style"], []).append(r)
    hooks = sorted(({"style": k, "videos": len(g), "winners": sum(r["times"] >= HIT for r in g),
                     "middle_times": round(statistics.median(r["times"] for r in g), 1),
                     "examples": [plain(r["title"]) for r in sorted(g, key=lambda r: -r["times"])[:4]]} for k, g in groups.items()),
                   key=lambda h: (-h["winners"], -h["middle_times"]))
    write("winners.json", hits)
    write("hooks.json", hooks)
    return hits, hooks


def report(now=None):
    """Judge each of our videos once, three days after it went public, against our earlier ones."""
    now, results = now or dt.datetime.now().astimezone(), read("results.json", {})
    due = {k: v for k, v in youtube.load_state().items() if v["status"] == "scheduled" and k not in results
           and now - dt.datetime.fromisoformat(v["publish_at"]) >= dt.timedelta(days=CHECK_DAYS)}
    if not due:
        return
    found = youtube.service().videos().list(part="snippet,statistics,status", id=",".join(v["video_id"] for v in due.values())).execute(num_retries=3)
    by_id = {v["id"]: v for v in found["items"]}
    for key, entry in sorted(due.items(), key=lambda kv: kv[1]["publish_at"]):
        v = by_id.get(entry["video_id"])
        if not v or v["status"]["privacyStatus"] != "public":
            continue
        s, days = v["statistics"], (now - dt.datetime.fromisoformat(entry["publish_at"])).total_seconds() / 86400
        views, rate = int(s.get("viewCount", 0)), int(s.get("viewCount", 0)) / days
        before = [r["per_day"] for r in results.values()]
        text = (f"\U0001f4ca {plain(v['snippet']['title'])}\nAfter {days:.0f} days: {views:,} views, {int(s.get('likeCount', 0)):,} likes, "
                f"{int(s.get('commentCount', 0)):,} comments.\n")
        usual, times = statistics.median(before) if len(before) >= 3 else None, None
        if usual is None:
            text += "Too early to compare: we need three earlier videos first."
        elif usual == 0:
            text += "Your earlier videos have no views yet, so there is nothing to compare with."
        else:
            times = round(rate / usual, 1)
            text += f"That is {times}x your usual" + (": a hit. Make more like this." if times >= HIT else
                                                      ": weaker than usual. Try a different topic or first line." if times <= FLOP else ": about normal.")
        results[key] = {"title": v["snippet"]["title"], "style": style(v["snippet"]["title"]), "days": round(days, 1), "views": views,
                        "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0)), "per_day": round(rate, 2), "times": times}
        write("results.json", results)
        notify(text)


def tick(now=None):
    now = now or dt.datetime.now().astimezone()
    report(now)
    last = read("insights.json", {}).get("winners")
    if last and now - dt.datetime.fromisoformat(last) < dt.timedelta(days=WEEK):
        return
    hits, hooks = winners()
    write("insights.json", {"winners": now.isoformat()})
    hashtags.refresh()
    if hits:
        lines = [f"{i}. {plain(r['title'])[:80]}\n   {r['views']:,} views, {r['times']:,.0f}x that channel's usual" for i, r in enumerate(hits[:5], 1)]
        notify("\U0001f525 This week's winning Shorts\n\n" + "\n".join(lines) + f"\n\nBest title style: {hooks[0]['style']}\n\nOpen Claude and say \"suggest topics\" to use these.")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "winners":
        found, kinds = winners()
        for r in found[:30]:
            print(f"{r['times']:>10,.1f}x {r['views']:>12,} views  usual {r['usual']:>9,}  {r['style']:<17} {plain(r['title'])[:90]}".encode("ascii", "ignore").decode())
        for h in kinds:
            print(f"{h['style']:<18} {h['winners']} winners of {h['videos']}, middle {h['middle_times']}x")
    elif command in ("report", "tick"):
        globals()[command]()
    else:
        sys.exit(__doc__)
