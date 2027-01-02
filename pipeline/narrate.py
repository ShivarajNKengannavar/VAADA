"""Narration, word timings, subtitles and sound bed for one story.

python narrate.py STORY.json VOICE_DIR OUT_DIR
Writes voice.wav, bed.wav, captions.ass, captions.srt and timing.json.

Markup inside a line:  |  ends a subtitle phrase,  {shot:x} starts shot x at the next word,
{cue:x} records the time of the next word so the animation can act on it.
"""
import difflib
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from kokoro_onnx import Kokoro

story = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
voice_dir, out = Path(sys.argv[2]), Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
FPS, LEAD, GAP, TAIL = 30, 0.2, 0.3, story.get("tail", 1.1)     # tail: seconds after the last word; the logo fades in over its end
name = story["voice"]
kokoro = Kokoro(str(voice_dir / "kokoro-v1.0.onnx"), str(voice_dir / "voices-v1.0.bin"))
whisper = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=4,
                       download_root=str(voice_dir / "whisper"))


def save(path, x):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def parse(text):
    """Words, the index of the last word of every phrase, and marks as (kind, name, word index)."""
    words, breaks, marks = [], [], []
    for tok in re.findall(r"\{\w+:\w+\}|\||[^\s|{}]+", text):
        if tok == "|":
            breaks.append(len(words) - 1)
        elif tok[0] == "{":
            kind, value = tok[1:-1].split(":")
            marks.append((kind, value, len(words)))
        else:
            words.append(tok)
    if not breaks or breaks[-1] != len(words) - 1:
        breaks.append(len(words) - 1)
    return words, breaks, marks


def word_times(x, words):
    """Start and end of every script word. Speech recognition gives anchors; numbers it writes
    differently ("100,000") are filled in between the anchors by word length."""
    n = int(len(x) * 16000 / sr)
    y = np.interp(np.arange(n) * sr / 16000, np.arange(len(x)), x).astype(np.float32)
    heard = [w for s in whisper.transcribe(y, word_timestamps=True, beam_size=5)[0] for w in s.words]

    def key(w):
        return re.sub(r"[^a-z0-9]", "", w.lower())

    a, b = [key(w) for w in words], [key(w.word) for w in heard]
    times = [None] * len(words)
    for i, j, size in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(size):
            times[i + k] = [heard[j + k].start, heard[j + k].end]
    i, length = 0, len(x) / sr
    while i < len(words):
        if times[i]:
            i += 1
            continue
        j = i
        while j < len(words) and not times[j]:
            j += 1
        lo, hi = times[i - 1][1] if i else 0.03, times[j][0] if j < len(words) else length - .03
        size = np.array([len(w) + 1.5 for w in words[i:j]])
        cuts = lo + np.concatenate([[0], np.cumsum(size) / size.sum()]) * max(hi - lo, .05)
        for k in range(i, j):
            times[k] = [cuts[k - i], cuts[k - i + 1]]
        i = j
    return times


# ---------- narration, one line at a time ----------
sr, t = 24000, LEAD
parts, phrases, shots, cues, lines = [np.zeros(int(LEAD * sr))], [], [], {}, []
for line in story["lines"]:
    words, breaks, marks = parse(line["text"])
    part = story.get("cast", {}).get(line.get("who"), {})            # a show with several speakers: each has a voice, a speed and a pitch
    who, pitch = part.get("voice", name), part.get("pitch", 1.0)
    x, sr = kokoro.create(" ".join(words), voice=who, speed=line.get("speed", part.get("speed", story.get("speed", 1.0))) / pitch,
                          lang="en-gb" if who[0] == "b" else "en-us")
    if pitch != 1:                                                   # played faster or slower, so higher or lower
        x = np.interp(np.arange(0, len(x) - 1, pitch), np.arange(len(x)), x).astype(np.float32)
    x = x * (.12 / max(1e-4, np.sqrt(np.mean(x[np.abs(x) > .01] ** 2)))) if part else x
    loud = np.flatnonzero(np.abs(x) > .01)
    x = x[max(0, loud[0] - int(.03 * sr)): loud[-1] + int(.06 * sr)]
    times = [(t + s, t + e) for s, e in word_times(x, words)]
    for kind, value, i in marks:
        when = times[i][0]
        if kind == "cue":
            cues[value] = float(when)
        else:
            shots.append({"shot": value, "start": max(0, when - .1) if shots else 0.0})
    first = 0
    for last in breaks:
        phrases.append([(words[i], *times[i]) for i in range(first, last + 1)])
        first = last + 1
    lines.append((" ".join(words), t, t + len(x) / sr))
    pause = line.get("pause", GAP)
    parts += [x, np.zeros(int(pause * sr))]
    t += len(x) / sr + pause
total = lines[-1][2] + TAIL
narration = np.concatenate(parts + [np.zeros(int((TAIL + 1) * sr))])[: int(total * sr)]
save(out / "voice.wav", narration * .9 / np.abs(narration).max())

edges = [round(s["start"] * FPS) for s in shots] + [round(total * FPS)]
for s, a, b in zip(shots, edges, edges[1:]):
    s["start"], s["frames"] = a / FPS, b - a
at = {s["shot"]: s["start"] for s in shots}
flashes = []
if "storm" in at:
    flashes += [at["storm"] + .55, at["storm"] + 1.75]
if "lost" in cues:
    flashes.append(cues["lost"] + .25)
json.dump({"fps": FPS, "total": edges[-1] / FPS, "shots": shots, "cues": cues, "flashes": flashes,
           "punch": [c for c in story.get("punch", []) if c in cues], "quiet": story.get("sound") == "quiet",
           "lines": [{**{k: v for k, v in line.items() if k not in ("text", "pause")}, "start": a, "end": b} for line, (_, a, b) in zip(story["lines"], lines)]},
          open(out / "timing.json", "w"), indent=1)


# ---------- subtitles: a phrase at a time, with the spoken word in yellow ----------
def stamp(s, srt=False):
    if srt:
        ms = round(s * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    cs = round(s * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def rows(words):
    """Split into two balanced rows when one would be too wide."""
    if len(" ".join(words)) <= 17:
        return len(words)
    return min(range(1, len(words)), key=lambda i: max(len(" ".join(words[:i])), len(" ".join(words[i:]))))


ass = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 720", "PlayResY: 1280", "WrapStyle: 2",
       "[V4+ Styles]",
       "Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,"
       "BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV",
       "Style: Cap,Anton,112,&H00FFFFFF,&H00000000,&H80000000,0,1,8,3,5,30,30,0",
       "Style: Info,Anton,52,&H00FFFFFF,&H00000000,&H80000000,0,1,5,2,8,40,40,0",
       "[Events]", "Format: Layer,Start,End,Style,Text"]
one_word = story.get("captions") == "word"      # drawn stories: one calm word at a time, in the middle
if one_word:
    ass.insert(-2, "Style: Word,Anton,74,&H00EAF4FC,&H00000000,&H80000000,0,1,6,2,5,30,30,0")
    spoken = [w for ph in phrases for w in ph]
    for (w, s, e), after in zip(spoken, spoken[1:] + [("", total, total)]):
        stop = after[1] if after[1] - e < .30 else e + .25
        ass.append(f"Dialogue: 1,{stamp(s)},{stamp(max(stop, s + .06))},Word," + r"{\pos(360,590)}" + w)
talk = story.get("captions") == "talk"          # a conversation: up to three words at a time, each speaker in an own colour
if talk:
    ass.insert(-2, "Style: Talk,Anton,82,&H00FFFFFF,&H00201410,&H80000000,0,1,8,2,5,30,30,0")
    for line, (_, a, b) in zip(story["lines"], lines):
        said = [w for ph in phrases for w in ph if a - .2 <= w[1] < b + .05]
        groups, now = [], []
        for w in said:
            now.append(w)
            if len(now) == 3 or w[0][-1] in ".,?!" or len(" ".join(v[0] for v in now)) > 13:
                groups, now = groups + [now], []
        groups += [now] if now else []
        for k, q in enumerate(groups):
            stop = groups[k + 1][0][1] if k + 1 < len(groups) else b + .25
            tint = r"\c&H4AD2FF&" if line.get("who") == "guest" else ""
            ass.append(f"Dialogue: 1,{stamp(q[0][1])},{stamp(stop)},Talk," + r"{\pos(360,985)\fscx84\fscy84\t(0,90,\fscx100\fscy100)" + tint + "}" + " ".join(w[0] for w in q).upper().strip(".,"))
for n, ph in enumerate([] if one_word or talk or story.get("captions") == "none" else phrases):
    shown = [w.upper().strip(".,") for w, _, _ in ph]
    split = rows(shown)
    limit = phrases[n + 1][0][1] if n + 1 < len(phrases) else total
    stop = min(ph[-1][2] + .30, limit)
    for i, (_, s, _) in enumerate(ph):
        e = ph[i + 1][1] if i + 1 < len(ph) else stop
        body = ""
        for k, w in enumerate(shown):
            body += (r"\N" if k == split else " " if k else "")
            body += r"{\c&H2FD9FF&}" + w + r"{\c&HFFFFFF&}" if k == i else w
        pop = r"{\pos(360,860)" + (r"\fscx90\fscy90\t(0,100,\fscx100\fscy100)" if i == 0 else "") + "}"
        ass.append(f"Dialogue: 1,{stamp(s)},{stamp(max(e, s + .03))},Cap,{pop}{body}")
if {"timer", "lost"} <= cues.keys():     # on-screen clock: the probe sent data for 58 minutes
    a, b, end = cues["timer"], cues["lost"] + .25, at["deep"] - .05
    steps = 58
    for m in range(steps + 1):
        s = a + (b - a) * m / (steps + 1)
        e = a + (b - a) * (m + 1) / (steps + 1)
        ass.append(f"Dialogue: 0,{stamp(s)},{stamp(e)},Info,"
                   + r"{\pos(360,150)}PROBE DATA\N{\fs96}" + f"{m} MIN")
    ass.append(f"Dialogue: 0,{stamp(b)},{stamp(end)},Info,"
               + r"{\pos(360,150)\c&H4040FF&}SIGNAL LOST\N{\fs96}58 MIN")
(out / "captions.ass").write_text("\n".join(ass) + "\n", encoding="utf-8")
(out / "captions.srt").write_text("\n".join(
    f"{i}\n{stamp(s, True)} --> {stamp(e, True)}\n{text}\n" for i, (text, s, e) in enumerate(lines, 1)),
    encoding="utf-8")

# ---------- sound bed: kept out of the range where speech lives ----------
rng = np.random.default_rng(7)
N = int(total * sr)
time = np.arange(N) / sr


def band(lo, hi):
    f = np.fft.rfftfreq(N, 1 / sr)
    shape = np.exp(-(np.log((f + 1) / np.sqrt(lo * hi)) / np.log(hi / lo)) ** 2 * 4)
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(N)) * shape, N)
    return x / np.abs(x).max()


def fade(a, b, soft=.4):
    return np.clip((time - a) / soft + 1, 0, 1) * np.clip((b - time) / soft + 1, 0, 1)


drone = sum(a * np.sin(2 * np.pi * f * time + 1.5 * np.sin(2 * np.pi * .07 * k * time))
            for k, (f, a) in enumerate([(55, .5), (82.4, .3), (110.3, .22), (164.8, .1)], 1))
bed = .20 * drone
if "clouds" in at:
    bed += fade(at["clouds"], at["outro"]) * .32 * band(45, 170)
if "storm" in at:
    howl = .65 + .35 * np.sin(2 * np.pi * .8 * time + 2 * np.sin(2 * np.pi * .23 * time))
    bed += fade(at["storm"], cues.get("dark", at["probe"])) * howl * .38 * band(180, 700)


def hit(when, sound):
    i = int(max(0, when) * sr)
    m = min(len(sound), N - i)
    if m > 0:
        bed[i:i + m] += sound[:m]


d = np.arange(int(2.4 * sr)) / sr
rumble = band(35, 220)[: len(d)]
for f in flashes:
    hit(f, .75 * rumble * np.exp(-1.9 * d) * np.minimum(1, d * 30))
boom = np.sin(2 * np.pi * (38 * d + 9 * (1 - np.exp(-6 * d)))) * np.exp(-2.4 * d)
rise = np.linspace(0, 1, int(.8 * sr))
for shot in ("clouds", "outro"):
    if shot in at:
        hit(at[shot] - .8, .22 * band(300, 1500)[: len(rise)] * rise ** 3)
        hit(at[shot], .6 * boom)
if "crush" in cues:
    for off, f in ((0, 92), (.13, 121), (.31, 77)):     # metal giving way
        ring = sum(np.sin(2 * np.pi * f * h * d) / h for h in (1, 2.76, 5.4)) * np.exp(-9 * d)
        hit(cues["crush"] + off, .4 * ring)
if "vapor" in cues:
    hit(cues["vapor"], .30 * band(500, 2500)[: len(d)] * np.exp(-3 * d) * np.minimum(1, d * 12))
if story.get("sound") == "engine":       # turbine whine that spools up, rushing air, ignition
    spool = .55 + .45 * np.clip(time / 5, 0, 1) ** 2
    turn = 2 * np.pi * np.cumsum(spool) / sr
    bed += .05 * np.sin(410 * turn) + .035 * np.sin(617 * turn) + .10 * np.sin(103 * turn)
    air = fade(cues["suck"], cues["push"] + 1.2, .6)
    bed += (.16 + .30 * air) * band(160, 620) + .16 * band(45, 150)
    fire = np.clip((time - cues["ignite"]) / .15, 0, 1) * np.clip((at["finale"] + .6 - time) / .8, 0, 1)
    bed += .34 * fire * band(50, 260)
    hit(cues["ignite"], .8 * boom)
    hit(cues["open"], .22 * band(400, 1600)[: len(d)] * np.exp(-5 * d) * np.minimum(1, d * 20))
    hit(cues["cool"], .20 * band(900, 2600)[: len(d)] * np.exp(-2 * d) * np.minimum(1, d * 6))
if story.get("sound") == "body":         # a heartbeat that races at the cut, then calms down
    beat, pace = .3, 0
    lub = np.sin(2 * np.pi * (46 * d + 5 * (1 - np.exp(-9 * d)))) * np.exp(-11 * d)
    while beat < total - .4:
        hit(beat, .75 * lub)
        hit(beat + .20, .45 * lub)
        beat += .62 + .34 * np.clip((beat - cues["plug"]) / 6, 0, 1)
    bed += fade(cues["leak"], cues["plug"] + .6, .5) * .20 * band(120, 480)
    hit(cues["cut"], .40 * band(900, 3000)[: len(d)] * np.exp(-14 * d) * np.minimum(1, d * 60))
    for cue, size in (("squeeze", .5), ("plug", .5), ("clot", .7), ("gone", .6)):
        hit(cues[cue], size * boom)
if story.get("sound") == "wind":         # wind over the peaks, with a deep hit for every reveal
    gust = .60 + .40 * np.sin(2 * np.pi * .21 * time + 1.4 * np.sin(2 * np.pi * .09 * time))
    bed += .26 * gust * band(170, 700) + .12 * band(45, 160)
    for cue, size in (("tower", .5), ("everest", .7), ("olympus", 1.0), ("arizona", .6), ("tiny", .6)):
        hit(cues[cue], size * boom)
    for k in range(3):
        hit(cues["stack"] + .50 * k, .55 * boom)
if story.get("sound") == "pump":         # a motor hum and rushing fuel that stop dead at the click
    on = fade(cues["flow"], cues["click"] - .02, .05) * np.clip((time - cues["flow"]) / .4 + 1, 0, 1)
    bed += on * (.30 * band(220, 900) + .10 * np.sin(2 * np.pi * 98 * time) + .05 * np.sin(2 * np.pi * 196 * time))
    climb = np.clip((time - cues["rise"]) / (cues["cover"] - cues["rise"]), 0, 1)       # the tone rises as the tank fills
    bed += on * (climb > 0) * .10 * np.sin(2 * np.pi * np.cumsum(180 + 260 * climb ** 2) / sr)
    snap = band(1200, 4200)[: len(d)] * np.exp(-55 * d) + .7 * np.sin(2 * np.pi * 150 * d) * np.exp(-26 * d)
    hit(cues["click"], 1.5 * snap)
    hit(cues["click"] + .085, .6 * snap)
    for cue, size in (("open", .5), ("cover", .6), ("click", .7)):
        hit(cues[cue], size * boom)
if story.get("sound") == "metal":        # steel ringing: a knock, a ball at a time, the cage, then a fast smooth whirr
    def ring(f, size, fall):
        return size * sum(np.sin(2 * np.pi * f * h * d) / (1 + k) for k, h in enumerate((1, 2.76, 5.4))) * np.exp(-fall * d)
    for k in range(3):
        hit(cues["try"] + .16 + .62 * k, ring(1150, .30, 22))
    first, gap = cues["drop"] - .15, (at["center"] - .75 - cues["drop"] + .15) / 7      # the same times as scenes/bearing.py
    for k in range(8):
        hit(first + gap * k + .39, ring(1500 + 90 * k, .34, 14))
    hit(cues["slide"] + .40, ring(620, .45, 12))
    hit(cues["push"] + .45, ring(540, .40, 12))
    hit(cues["snap"] + .10, ring(820, .60, 9))
    for cue, size in (("small", .6), ("apart", .5), ("gap", .7), ("snap", .8)):
        hit(cues[cue], size * boom)
    whirr = np.clip((time - cues["spin"] + .3) / 1.5, 0, 1)
    bed += whirr * (.14 * band(500, 1500) + .06 * np.sin(2 * np.pi * np.cumsum(120 + 150 * whirr) / sr))
if story.get("sound") == "city":         # cartoon physics: slips, a long slide, bumps, a house coming down, a light rhythm
    def tone(f0, f1, length, size, fall=3.0):
        n = d[: int(length * sr)]
        return size * np.sin(2 * np.pi * np.cumsum(f0 + (f1 - f0) * n / length) / sr) * np.exp(-fall * n) * np.minimum(1, n * 80) * np.minimum(1, (length - n) * 40)
    def knock(f, size):
        return size * (np.sin(2 * np.pi * f * d) * np.exp(-26 * d) + .5 * band(300, 1400)[: len(d)] * np.exp(-40 * d))
    bed *= .5
    step = .46
    for k in range(int(total / step)):   # soft plucked notes keep it moving
        f = 220 * 2 ** ((0, 7, 12, 7, 3, 7, 10, 7)[k % 8] / 12)
        hit(k * step, .13 * (np.sin(2 * np.pi * f * d) + .4 * np.sin(4 * np.pi * f * d)) * np.exp(-7 * d))
        if k % 2 == 0:
            hit(k * step, .16 * np.sin(2 * np.pi * 70 * d) * np.exp(-16 * d))
    hit(cues["friction"], .6 * boom)
    for k in range(9):                   # feet that find no grip
        hit(cues["push"] + .15 * k, tone(700, 1100, .10, .12))
    hit(cues["slip"] - .12, tone(900, 260, .40, .40, 1.5))
    hit(cues["slip"] + .22, knock(110, .9))
    hit(cues["brake"], tone(320, 300, .5, .14, 1))
    hit(cues["lock"], knock(210, .5))
    glide = fade(cues["lock"], at["hill"], .3)
    bed += glide * .16 * band(700, 2200)
    slide = np.clip((time - cues["slide"] + .6) / 1.8, 0, 1) * np.clip((at["house"] - time) / .3, 0, 1)
    bed += slide * .26 * band(250, 1100)
    hit(cues["slide"], tone(1000, 300, 1.5, .22, .8))
    for k, (gap, f, size) in enumerate(((-.35, 150, .6), (-.05, 95, .9), (.22, 180, .6), (.40, 80, 1.0), (.62, 130, .7), (.85, 100, .8))):
        hit(cues["bottom"] + gap, knock(f, size))
    for k in range(5):                   # nails creaking out
        hit(cues["grip"] + .16 * k, tone(1500 + 120 * k, 1800 + 120 * k, .09, .12))
    hit(cues["bird"] + .12, tone(1900, 2600, .12, .25))
    hit(cues["bird"] + .27, tone(2100, 2900, .12, .22))
    hit(cues["fall"], .9 * boom)
    for k in range(16):
        hit(cues["fall"] + .20 + .055 * k + .03 * rng.random(), knock(140 + 160 * rng.random(), .55 - .02 * k))
    hit(cues["start"], tone(500, 760, .9, .12, .8))
if story.get("sound") == "heavy":        # every hour a heavier weight lands: deeper thuds, a slow heart, a falling city
    def thud(size, low):
        fall = low * (1 + 1.6 * np.exp(-14 * d))
        return size * (np.sin(2 * np.pi * np.cumsum(fall) / sr) * np.exp(-4.2 * d) + .45 * band(60, 700)[: len(d)] * np.exp(-9 * d))
    bed *= .45
    step = .5
    for k in range(int(total / step)):   # a ticking clock, and a low string that sinks with every hour
        hit(k * step, .10 * np.sin(2 * np.pi * (1900 if k % 2 else 1500) * d) * np.exp(-70 * d))
    hours = [0, at["two"], at["four"], at["eight"], at["sixteen"], at["end"], total]
    for k in range(6):
        f = 98 * 2 ** (-k * 2 / 12)
        bed += .09 * fade(hours[k], hours[k + 1], .25) * (np.sin(2 * np.pi * f * time) + .5 * np.sin(4 * np.pi * f * time) + .25 * np.sin(6 * np.pi * f * time))
    for when, size, low in ((cues["doubles"], 1.0, 62), (cues["carry"], .7, 75), (cues["four"], 1.15, 54), (cues["barely"] + .75, .6, 80), (at["eight"] + .35, 1.2, 48),
                            (cues["brain"] + .62, .8, 70), (at["sixteen"] + .30, 1.35, 43), (cues["cars"] + .12, .8, 85), (cues["million"], 1.5, 38), (cues["again"], 1.5, 34)):
        hit(when, thud(size, low))
    beat = at["eight"] + .8              # the heart gets slower
    for gap in (.55, .6, .7, .85, 1.0):
        for lag, size in ((0, .55), (.16, .38)):
            if beat + lag < cues["brain"] + .5:
                hit(beat + lag, size * np.sin(2 * np.pi * 58 * d) * np.exp(-17 * d))
        beat += gap
    bed += .55 * fade(cues["crush"] + .1, cues["crush"] + 1.6, .35) * band(35, 420)
    for k in range(18):
        hit(cues["crush"] + .15 + .075 * k + .03 * rng.random(), (.5 - .015 * k) * np.sin(2 * np.pi * (90 + 160 * rng.random()) * d) * np.exp(-20 * d))
if story.get("sound") == "horror":       # a low drone that beats against itself, clicking legs, wet growth, and silence before the bite
    def tone_at(f, wobble=0.0):
        return np.sin(2 * np.pi * np.cumsum(f * (1 + wobble * np.sin(2 * np.pi * .13 * time))) / sr)
    bed *= .35
    bed += .15 * (tone_at(49, .01) + .8 * tone_at(51.9, .012) + .45 * tone_at(98.6, .01) + .22 * tone_at(139, .02)) * (.8 + .2 * np.sin(2 * np.pi * .21 * time))
    whisper_ = band(1800, 5200)
    bed += .035 * whisper_ * (.5 + .5 * np.sin(2 * np.pi * .33 * time)) ** 2
    def click(size, f):
        return size * np.sin(2 * np.pi * f * d) * np.exp(-150 * d)
    def riser(end, length, size):
        k = np.clip((time - end + length) / length, 0, 1) * (time < end)
        return size * k ** 2.2 * (.5 * band(500, 3000) + .5 * np.sin(2 * np.pi * np.cumsum(180 + 620 * k ** 2) / sr))
    for a_, b_, gap in ((0.0, at["spore"], .085), (at["climb"], cues["lock"] - .45, .075), (at["rain"] + .4, total, .10)):
        when = a_ + .1
        while when < b_ - .05:            # six legs on a hard floor
            hit(when, click(.11 + .10 * rng.random(), 1700 + 1900 * rng.random()))
            when += gap * (.5 + rng.random())
    bed += riser(cues["isnt"], .9, .16) + riser(cues["never"], 1.1, .13) + riser(cues["lock"], .9, .17)
    low = np.sin(2 * np.pi * np.cumsum(46 * (1 + 1.4 * np.exp(-12 * d))) / sr) * np.exp(-3.2 * d)
    for when, size in ((cues["isnt"], .95), (cues["network"], .7), (cues["never"], .6), (cues["lock"], 1.1), (cues["grows"], .8), (cues["walk"] + .15, .7)):
        hit(when, size * low)
    wet = band(180, 900)
    def ooze(a_, b_, size):
        return size * fade(a_, b_, .15) * wet * (.35 + .65 * np.clip(np.sin(2 * np.pi * 7.5 * time + 2 * np.sin(2 * np.pi * 1.7 * time)), 0, 1))
    bed += ooze(cues["drill"] - .3, cues["shell"] + .5, .34) + ooze(at["inside"], cues["network"], .24) + ooze(cues["grows"] - .4, cues["head"] + .5, .36)
    hit(cues["lock"], .5 * band(900, 3800)[: len(d)] * np.exp(-26 * d))
    hit(cues["lock"] + .06, .35 * band(1500, 5000)[: len(d)] * np.exp(-40 * d))
    beat = at["brain"] + .2               # a heartbeat while we look at the brain
    while beat < at["climb"] - .3:
        for lag, size in ((0, .40), (.17, .26)):
            hit(beat + lag, size * np.sin(2 * np.pi * 55 * d) * np.exp(-18 * d))
        beat += .82
if story.get("sound") == "dread":        # for any story: "punch" cues get a riser and a deep hit, "wet" cues a squelch, "heart" shots a heartbeat
    def low_tone(f, wobble=.01, slow=.11):
        return np.sin(2 * np.pi * np.cumsum(f * (1 + wobble * np.sin(2 * np.pi * slow * time))) / sr)
    bed *= .28
    bed += .15 * (low_tone(48.9) + .8 * low_tone(51.7, .012, .17) + .4 * low_tone(97.5, .008, .07) + .15 * low_tone(146, .015, .09)) * (.8 + .2 * np.sin(2 * np.pi * .19 * time))
    bed += .03 * band(1500, 4800) * (.5 + .5 * np.sin(2 * np.pi * .31 * time)) ** 2
    for name in story.get("punch", []):
        k = np.clip((time - cues[name] + 1.0) / 1.0, 0, 1) * (time < cues[name])
        bed += .13 * k ** 2.4 * (.5 * band(400, 2600) + .5 * np.sin(2 * np.pi * np.cumsum(150 + 520 * k ** 2) / sr))
        hit(cues[name], .95 * np.sin(2 * np.pi * np.cumsum(42 * (1 + 1.3 * np.exp(-11 * d))) / sr) * np.exp(-2.8 * d))
    squelch = band(160, 1100)
    for name in story.get("wet", []):
        k = fade(cues[name] - .1, cues[name] + .9, .2)
        bed += .30 * k * squelch * (.25 + .75 * np.clip(np.sin(2 * np.pi * 8.5 * time + 2.5 * np.sin(2 * np.pi * 2.1 * time)), 0, 1))
        for _ in range(12):
            hit(cues[name] + 1.0 * rng.random(), .10 * np.sin(2 * np.pi * np.cumsum((260 + 500 * rng.random()) * (1 + 3 * d)) / sr) * np.exp(-30 * d))
    for name in story.get("heart", []):
        at_list = [x[1] for x in sorted((v, v) for v in at.values())] + [total]
        beat, stop = at[name] + .1, min(v for v in at_list if v > at[name])
        while beat < stop - .3:
            for lag, size in ((0, .42), (.17, .27)):
                hit(beat + lag, size * np.sin(2 * np.pi * 55 * d) * np.exp(-18 * d))
            beat += .80
if story.get("sound") == "deep":         # a dive: sonar, heavy water, metal that groans, silence before the scare
    sink = np.clip(time / cues["alive"], 0, 1)                         # the sea gets darker to listen to as well
    def low_tone(f, wobble=.01, slow=.11):
        return np.sin(2 * np.pi * np.cumsum(f * (1 + wobble * np.sin(2 * np.pi * slow * time))) / sr)
    bed *= .30
    bed += (.10 + .08 * sink) * (low_tone(43.7) + .8 * low_tone(46.3, .012, .17) + .4 * low_tone(87.1, .008, .07)) * (.8 + .2 * np.sin(2 * np.pi * .19 * time))
    bed += .20 * (1 - .75 * sink) * band(120, 900) * (.6 + .4 * np.sin(2 * np.pi * .27 * time)) + .10 * band(40, 160)
    def sonar(size):
        return size * np.sin(2 * np.pi * 1180 * d) * np.exp(-2.6 * d) * np.minimum(1, d * 300) * (1 + .3 * np.sin(2 * np.pi * 6 * d))
    def groan(size, f, long=1.7):
        k = np.minimum(d / long, 1)
        q = 2 * np.pi * np.cumsum(f * (1 - .28 * k + .05 * np.sin(2 * np.pi * 3.1 * d))) / sr
        return size * (np.sin(q + 2.2 * np.sin(q * .5)) + .5 * np.sin(2.76 * q)) * np.sin(np.pi * np.clip(d / long, 0, 1)) ** 1.5
    def sub_(size, f=42):
        return size * np.sin(2 * np.pi * np.cumsum(f * (1 + 1.3 * np.exp(-11 * d))) / sr) * np.exp(-2.6 * d)
    def riser(end, length, size):
        k = np.clip((time - end + length) / length, 0, 1) * (time < end)
        return size * k ** 2.4 * (.5 * band(400, 2600) + .5 * np.sin(2 * np.pi * np.cumsum(140 + 520 * k ** 2) / sr))
    for k in range(14):                                                # bubbles at the surface
        hit(.1 + .17 * k + .1 * rng.random(), (.16 - .009 * k) * np.sin(2 * np.pi * np.cumsum((340 + 420 * rng.random()) * (1 + 2.5 * d)) / sr) * np.exp(-24 * d))
    for when, size in ((.15, .16), (at["twilight"] + .1, .14), (at["dark"] + .2, .11), (at["fish"] + .1, .09)):
        hit(when, sonar(size))
    bed += riser(cues["alive"], 1.3, .17)
    gone = cues["alive"]
    bed *= 1 - .92 * np.clip((time - gone + .30) / .08, 0, 1) * (time < gone - .02)        # nothing at all, and then it is there
    hit(gone, sub_(1.25))
    hit(gone, .30 * band(700, 3600)[: len(d)] * np.exp(-9 * d) + .16 * sum(np.sin(2 * np.pi * f * d) for f in (233, 247, 329, 349, 466)) * np.exp(-3.5 * d) * np.minimum(1, d * 60))
    for lag in (0, .62, 1.24):
        hit(gone + .35 + lag, sub_(.40, 52))
    hit(cues["everest"] + .14, sub_(1.15, 34))
    hit(cues["everest"] + .14, .55 * band(35, 260)[: len(d)] * np.exp(-2.1 * d))
    hit(cues["under"], sub_(.55, 48))
    hit(cues["fish"], sub_(.45, 50))
    for when, size, f in ((at["fish"] + 2.2, .10, 96), (at["bottom"] + .3, .15, 78), (cues["press"] - .15, .26, 64), (cues["press"] + 1.3, .13, 88)):
        hit(when, groan(size, f))
    hit(cues["press"], sub_(.95, 38))
    when = cues["moving"] - .55                                        # many small legs, more and more of them
    while when < total - .5:
        hit(when, (.05 + .09 * rng.random()) * np.sin(2 * np.pi * (1900 + 2300 * rng.random()) * d) * np.exp(-170 * d))
        when += max(.018, .11 - .05 * (when - cues["moving"])) * (.4 + rng.random())
    hit(cues["moving"] + .2, sub_(.8, 40))
if story.get("sound") == "fable":        # night wind, crickets, a low piano-like note, and everything the animals do
    def note(f, size, fall=1.6):
        return size * sum(np.sin(2 * np.pi * f * h * d) * np.exp(-fall * h ** .8 * d) / h ** 1.6 for h in (1, 2, 3, 4)) * np.minimum(1, d * 200)
    def ding(size, f=1850):
        return size * sum(np.sin(2 * np.pi * f * h * d) * np.exp(-(4 + 3 * k) * d) / (1 + k) for k, h in enumerate((1, 2.4, 3.9)))
    def wood(size, f=120):
        return size * (np.sin(2 * np.pi * f * d) * np.exp(-18 * d) + .7 * band(400, 2200)[: len(d)] * np.exp(-45 * d))
    def howl_sound(size):
        k = np.arange(int(2.6 * sr)) / sr
        f = np.interp(k, (0, .35, .8, 1.7, 2.6), (240, 430, 520, 500, 300)) * (1 + .012 * np.sin(2 * np.pi * 5.5 * k) * np.clip(k - .5, 0, 1))
        q = 2 * np.pi * np.cumsum(f) / sr
        x = (np.sin(q) + .45 * np.sin(2 * q) + .16 * np.sin(3 * q)) * np.interp(k, (0, .25, 1.8, 2.6), (0, 1, .8, 0))
        far = x.copy()
        for lag, amp in ((.19, .45), (.41, .30), (.67, .18)):      # echo from the hills
            m = int(lag * sr)
            far[m:] += amp * x[:-m]
        return size * far
    bed *= .30
    bed += (.10 + .05 * np.sin(2 * np.pi * .11 * time)) * band(140, 620)
    bed += .012 * np.sin(2 * np.pi * 4300 * time) * (np.sin(2 * np.pi * 21 * time) > 0) * (np.sin(2 * np.pi * .9 * time) > .2)
    beat, tune = 1.15, (110, 130.8, 103.8, 98)
    for k in range(int(total / beat)):   # slow and minor, two notes that never resolve
        root = tune[(k // 4) % 4]
        hit(k * beat, note(root * (1, 1.5, 2, 1.5)[k % 4], .17))
        if k % 4 == 0:
            hit(k * beat, note(root / 2, .26, .9))
    low = np.sin(2 * np.pi * np.cumsum(44 * (1 + 1.3 * np.exp(-12 * d))) / sr) * np.exp(-2.8 * d)
    for cue, when in cues.items():
        if cue in ("howl1", "howl2"):
            hit(when + .1, howl_sound(.30 if cue == "howl1" else .55))
        elif cue in ("higher1", "higher2"):
            for lag in (0, .12, .24):
                hit(when + lag, wood(.75, 105 + 20 * (cue == "higher2")))
        elif cue == "gate":
            hit(when + .08, wood(1.2, 80) + .9 * low)
        elif cue == "bells":
            for k in range(9):
                hit(when - .1 + .09 * k, ding(.13, 1500 + 170 * (k * 5 % 7)))
        elif cue in ("gone1", "whose", "dog", "quiet", "turned", "her", "threw", "pointing", "system", "seenit", "one"):
            hit(when, (.95 if cue in ("whose", "her", "pointing") else .6) * low)
    if "gone1" in cues:
        for k in range(3):
            hit(cues["gone1"] + .55 * k, ding(.16, 1700 - 200 * k))
    for a_, b_ in ((at.get("whose"), total), (at.get("stare"), total), (at.get("circle"), at.get("throw"))):
        while a_ is not None and a_ < b_ - .3:       # a heart that beats faster and faster
            for lag, size in ((0, .50), (.16, .32)):
                hit(a_ + lag, size * np.sin(2 * np.pi * 54 * d) * np.exp(-17 * d))
            a_ += .62
    for cue in ("whose", "her", "threw", "turned"):
        if cue in cues:
            k = np.clip((time - cues[cue] + 1.2) / 1.2, 0, 1) * (time < cues[cue])
            bed += .13 * k ** 2.4 * band(300, 2400)
if story.get("sound") == "thriller":     # a ticking clock and a low string; cues named peck, ping, seed, low, big, creak and so on make their own sounds
    def bells(size, f, fall=4):
        return size * sum(np.sin(2 * np.pi * f * h * d) * np.exp(-(fall + 3 * k) * d) / (1 + k) for k, h in enumerate((1, 2.4, 3.9)))
    def tap(size, f):
        return size * (np.sin(2 * np.pi * f * d) * np.exp(-34 * d) + .6 * band(700, 3000)[: len(d)] * np.exp(-70 * d))
    deep = np.sin(2 * np.pi * np.cumsum(42 * (1 + 1.5 * np.exp(-11 * d))) / sr) * np.exp(-2.4 * d)
    bed *= .28
    bed += (.08 + .05 * np.sin(2 * np.pi * .09 * time)) * band(130, 560)
    for k in range(int(total / .55)):
        hit(k * .55, tap(.055 if k % 2 else .08, 1250 if k % 2 else 1650))
    for f, size in ((73.4, .10), (77.8, .055), (146.8, .035)):       # two strings a half step apart rub against each other
        bed += size * (.65 + .35 * np.sin(2 * np.pi * .16 * time + f)) * sum(np.sin(2 * np.pi * f * h * time) / h ** 1.5 for h in (1, 2, 3))
    for k, f in enumerate((293.7, 349.2, 277.2, 220)):                # four lonely notes, again and again
        for start in np.arange(1.1 + 2.2 * k, total, 8.8):
            hit(start, bells(.075, f, 1.6))
    for cue, when in cues.items():
        kind = cue.rstrip("0123456789")
        if kind == "peck":
            hit(when + .05, tap(.85, 190))
        elif kind == "ping":
            hit(when, bells(.26, 2500, 5))
            hit(when + .12, bells(.10, 3300, 7))
        elif kind in ("seed", "lit"):
            for k, f in enumerate((1318, 1760, 2093)):
                hit(when + .09 * k, bells(.20, f))
        elif kind in ("low", "number", "zero", "soon"):
            hit(when, .75 * deep)
        elif kind == "big":                                           # everything is sucked away, then it lands
            k = np.clip((time - when + 1.1) / 1.1, 0, 1) * (time < when)
            bed += .20 * k ** 2.6 * band(300, 2600)
            bed *= 1 - .85 * np.clip((time - when + .16) / .05, 0, 1) * (time < when)
            hit(when, 1.25 * deep + .30 * band(60, 900)[: len(d)] * np.exp(-6 * d))
        elif kind == "creak":
            n = d[: int(.75 * sr)]
            f = 210 + 170 * n + 45 * np.sin(2 * np.pi * 7 * n)
            hit(when - .85, .22 * np.sign(np.sin(2 * np.pi * np.cumsum(f) / sr)) * band(400, 2400)[: len(n)] * np.sin(np.pi * n / .75) * 2)
        elif kind == "slot":
            for k in range(3):
                hit(when + .16 * k, tap(.55, 320 + 60 * k))
        elif kind == "swipe":
            hit(when - .1, .35 * band(900, 5000)[: len(d)] * np.sin(np.pi * np.clip(d / .28, 0, 1)))
    if "random" in at:                                                # the same times as in scenes/crows.py
        for k in range(9):
            hit(at["random"] + .25 + .36 * k, tap(.7, 190))
            if k in (3, 4, 8):
                hit(at["random"] + .33 + .36 * k, bells(.16, 1760))
    for shot in story.get("heart", []):
        a_, b_ = at[shot], min([v for v in at.values() if v > at[shot]] + [total])
        while a_ < b_ - .3:
            for lag, size in ((0, .50), (.16, .32)):
                hit(a_ + lag, size * np.sin(2 * np.pi * 54 * d) * np.exp(-17 * d))
            a_ += .66
if story.get("sound") == "comedy":       # a cheeky plucked bass with finger snaps; cues named pop, whack, boing, rim, buzz and so on
    def pluck(size, f, fall=7):
        return size * sum(np.sin(2 * np.pi * f * h * d) / h ** 1.3 for h in (1, 2, 3, 4)) * np.exp(-fall * d)
    def noise(size, lo, hi, fall):
        return size * band(lo, hi)[: len(d)] * np.exp(-fall * d)
    def sweep(f):
        return np.sin(2 * np.pi * np.cumsum(f) / sr)
    bed *= 0
    beat = 60 / story.get("tempo", 112)
    snap, tick_ = noise(.16, 1500, 4500, 60), noise(.05, 5000, 10000, 90)
    walk = (110, 130.8, 146.8, 155.6, 164.8, 146.8, 130.8, 98)
    for k in range(int(total / beat)):
        hit(k * beat, pluck(.30, walk[k % 8]))
        hit((k + .66) * beat, tick_)
        if k % 2:
            hit(k * beat, snap)
        if k % 8 in (3, 6):
            for f in (440, 523.3, 659.3):
                hit((k + .66) * beat, pluck(.05, f, 11))
    end_ = cues.get("stop")                                            # the music stops dead for the last joke
    if end_:
        bed *= 1 - np.clip((time - end_) / .05, 0, 1)
    for cue, when in cues.items():
        kind = cue.rstrip("0123456789")
        if kind == "pop":
            hit(when, sweep(380 + 900 * np.minimum(1, d * 14)) * np.exp(-22 * d) * .5)
        elif kind == "whack":
            hit(when, noise(1.5, 60, 1400, 13) + 1.1 * boom)
        elif kind == "boing":
            hit(when, sweep(190 + 90 * np.sin(2 * np.pi * 9 * d) * np.exp(-3 * d)) * np.exp(-4 * d) * .5)
        elif kind == "rim":                                            # ba dum tss
            for lag, s_ in ((0, noise(.6, 120, 500, 24)), (.16, noise(.7, 90, 380, 20)), (.42, noise(.5, 4000, 11000, 5))):
                hit(when + lag, s_)
        elif kind == "buzz":
            hit(when, .22 * np.sign(sweep(520 + 60 * np.sin(2 * np.pi * 3 * d))) * np.exp(-2.2 * d) * np.minimum(1, d * 10))
        elif kind == "sad":                                            # wah wah waaah
            for k, f in enumerate((311, 294, 277)):
                n = d[: int((.34 if k < 2 else 1.3) * sr)]
                hit(when + .36 * k, .24 * sum(np.sin(2 * np.pi * h * f * n + .25 * np.sin(2 * np.pi * 6 * n)) / h for h in (1, 2, 3, 4)) * np.sin(np.pi * n / n[-1]) ** .5)
        elif kind == "flush":
            hit(when, .55 * band(300, 2200)[: len(d)] * np.sin(np.pi * np.clip(d / 2.3, 0, 1)) * (1 + .5 * np.sin(2 * np.pi * (5 + 4 * d) * d)))
        elif kind == "down":                                           # a phone that switches off
            for k, f in enumerate((880, 660, 440, 220)):
                hit(when + .13 * k, pluck(.35, f, 9))
        elif kind == "chop":
            for k in range(5):
                hit(when + .17 * k, noise(.7, 300, 2500, 40))
if story.get("sound") == "quiet":        # a song is added when posting: only a breath of air before it starts
    last_ = lines[-1][2] + .42
    k = np.clip((time - last_ + 1.1) / 1.1, 0, 1) * (time < last_)
    bed = .5 * k ** 2.5 * band(300, 2400) + 1e-4 * rng.standard_normal(N)
bed *= np.minimum(1, time / .4) * np.minimum(1, (total - time) / .9)
save(out / "bed.wav", .8 * bed / np.abs(bed).max())

for s in shots:
    print(f"{s['shot']:7} {s['start']:6.2f}s  {s['frames']} frames")
print("cues", {k: round(v, 2) for k, v in cues.items()}, f"total {total:.2f}s")
for ph in phrases:
    print("  " + " ".join(f"{w}@{s:.2f}" for w, s, _ in ph))
