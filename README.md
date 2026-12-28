# VAADA

*Vaada (वादा): a promise. Ours is something amazing, explained in 3D, every day.*

![Three VAADA films side by side: falling into Jupiter, a jet engine opening, and a probe turning to vapor](docs/media/vaada.gif)

**[Visit the website](https://shivarajnkengannavar.github.io/VAADA/)**

**[Watch on YouTube](https://www.youtube.com/@VaadaExplains)**

Turns a short script into a narrated, subtitled 3D Short, then queues it for approval and scheduled posting. It runs on one ordinary laptop with free tools: Blender, Kokoro, faster-whisper and FFmpeg.

| Part | What it does |
|---|---|
| `stories/` | Scripts, with cues that tell the animation when to act |
| `scenes/` | Blender scenes built entirely in Python |
| `pipeline/` | Narration, sound, subtitles and final assembly |
| `make_video.py` | Makes one video: `make_video.py stories/jet_engine.json` |
| `autopilot.py` | Works through the queue by itself, on the charger or on battery down to 15% |
| `telegram_bot.py` | Sends finished videos to the owner's phone with Approve and Reject buttons |
| `dashboard.py` | Private page to watch, approve or reject videos |
| `youtube.py` | Schedules approved videos on YouTube and ranks trending Shorts |
| `insights.py` | Finds Shorts that beat their own channel's usual views, and reports how each video did after three days |
| `queue/` | Title, description, hashtags and approval for each video |

Keys belong in `secrets/`, which is never committed. Blender, voices, renders and finished videos are not in this repository either.
