"""Choose the most popular hashtags that also fit the video.

hashtags.py refresh     count the hashtags on this week's top Shorts (state/hashtags.json); the autopilot does this weekly
hashtags.py apply KEY   put the best ones on queue/KEY.json, which names its "themes" and its own "topic_tags"
YouTube may remove videos with hashtags that have nothing to do with them, so only words listed here or in the queue file are used.
"""
import json
import os
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA, COUNT, MIN_CHANNELS = ROOT / "state/hashtags.json", 8, 6
FITS = {                                                   # what each kind of video may honestly use
    "any": "3danimation animation science sciencefacts facts didyouknow amazingfacts interestingfacts youtubeshorts educationalshorts explained",
    "machines": "engineering howitworks mechanicalengineering technology physics howthingswork mechanics",
    "space": "space astronomy universe solarsystem spacefacts physics planet",
    "body": "humanbody medicalanimation biology anatomy humananatomy 3dmedicalanimation",
    "earth": "earth geography earthscience",
    "ocean": "ocean deepsea",
    "size": "sizecomparison",
    "whatif": "whatif",
    "story": "animation storytime animatedstory psychologyfacts humanbehavior facts lifelessons youtubeshorts",      # drawn fables: not 3D, not science news
    "funny": "animation funny comedy cartoon funnyanimation 2danimation facts didyouknow youtubeshorts",      # the interviews
    "drawnfacts": "animation 2danimation facts didyouknow sciencefacts amazingfacts interestingfacts youtubeshorts",
}


def count(videos):
    """videos: YouTube's own records. Returns hashtag -> how many channels use it, usual views, and a score."""
    seen = {}
    for v in videos:
        s, views = v["snippet"], int(v["statistics"].get("viewCount", 0))
        for tag in set(re.findall(r"#(\w+)", (s["title"] + " " + s["description"]).lower())):
            seen.setdefault(tag, {}).setdefault(s["channelId"], []).append(views)
    out = {}
    for tag, channels in seen.items():
        if len(channels) >= MIN_CHANNELS:                  # one busy channel does not make a trend
            usual = statistics.median(max(v) for v in channels.values())
            out[tag] = {"channels": len(channels), "usual_views": round(usual), "score": round(len(channels) * usual)}
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["score"]))


def refresh():
    import youtube
    rows, yt, videos = json.loads((ROOT / "state/trends.json").read_text(encoding="utf-8")), youtube.service(), []
    for i in range(0, len(rows), 50):
        videos += yt.videos().list(part="snippet,statistics", id=",".join(r["id"] for r in rows[i:i + 50])).execute(num_retries=3)["items"]
    found = count(videos)
    if found:                                              # keep last week's list if something went wrong
        tmp = DATA.with_suffix(".tmp")
        tmp.write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8")
        tmp.replace(DATA)
    return found


def pick(themes, topic=(), data=None):
    data = data if data is not None else json.loads(DATA.read_text(encoding="utf-8")) if DATA.is_file() else {}
    allowed = list(dict.fromkeys(w for t in (themes if {"story", "funny", "drawnfacts"} & set(themes) else [*themes, "any"]) for w in FITS[t].split()))
    allowed.sort(key=lambda w: -data.get(w, {"score": 0})["score"])
    best = [w for w in allowed if w not in topic][:COUNT - len(topic)]
    return [*best[:3], *topic, *best[3:]]                  # the strongest three come first


def apply(path):
    """Replace the hashtag line at the end of the description. Returns the tags, or None if the video names no themes."""
    path = Path(path)
    item = json.loads(path.read_text(encoding="utf-8"))
    if not item.get("themes"):
        return None
    tags, times = pick(item["themes"], item.get("topic_tags", ())), path.stat()
    text = re.sub(r"\s*(#\w+\s*)+$", "", item["description"])
    item["description"] = text + "\n\n" + " ".join("#" + t for t in tags)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(item, indent=2, ensure_ascii=False), encoding="utf-8")
    os.utime(tmp, (times.st_atime, times.st_mtime))        # the queue is worked through by file date
    tmp.replace(path)
    return tags


if __name__ == "__main__":
    if sys.argv[1:2] == ["refresh"]:
        for tag, d in list(refresh().items())[:40]:
            print(f"{d['score']:>12,}  {d['channels']:>4} channels  {d['usual_views']:>10,} views  #{tag}".encode("ascii", "ignore").decode())
    elif sys.argv[1:2] == ["apply"] and len(sys.argv) == 3:
        print(apply(ROOT / "queue" / f"{sys.argv[2]}.json"))
    else:
        sys.exit(__doc__)
