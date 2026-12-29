"""Make one finished Short from a story file. Safe to re-run: finished work is skipped.

venv\\Scripts\\python.exe make_video.py stories/jupiter.json
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "pipeline"))
from blender_run import repeated, run_scene  # noqa: E402
import hashtags  # noqa: E402

story = Path(sys.argv[1]).resolve()
name = story.stem
build, output = ROOT / "build" / name, ROOT / "output" / f"{name}.mp4"
build.mkdir(parents=True, exist_ok=True)
if os.name == "nt":      # keep the laptop awake, only while this script is running
    import ctypes
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)


def step(label, action):
    t = time.time()
    with open(build / f"{label}.log", "w", encoding="utf-8") as log:
        code = action(log)
    if code:
        tail = (build / f"{label}.log").read_text(encoding="utf-8", errors="replace")[-1500:]
        sys.exit(f"{label} FAILED (exit {code})\n{tail}")
    print(f"{label}: done in {time.time() - t:.0f}s", flush=True)


def python(script, *args):
    cmd = [sys.executable, "-W", "ignore", str(ROOT / "pipeline" / script), *map(str, args)]
    return lambda log: subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode


def scene(script, *args):
    return lambda log: run_scene(script, args, log)


timing = build / "timing.json"
if not (timing.exists() and (build / "bed.wav").exists()):     # bed.wav is written last
    step("narrate", python("narrate.py", story, ROOT / "voices", build))
told = json.loads(story.read_text(encoding="utf-8"))
custom, width = told.get("scene"), told.get("width", 1080)     # a story with its own Blender scene, and how wide it is drawn
shots = {s["shot"]: s["frames"] for s in json.loads(timing.read_text())["shots"]}
if custom:
    if told.get("drawn"):                                        # flat drawings, made without Blender
        step("frames", python(f"../scenes/{custom}", "--timing", timing, "--out", build / "frames", "--width", width))
    else:
        step("frames", scene(custom, "--timing", timing, "--out", build / "frames", "--width", width))
    if repeated(build / "frames") > .1:
        sys.exit("frames FAILED: too many identical pictures, so something went wrong in the render")
    item = ROOT / "queue" / story.name
    if item.exists() and "cover" in json.loads(item.read_text(encoding="utf-8")):      # a video without a cover is still fine
        with open(build / "cover.log", "w", encoding="utf-8") as log:
            print("cover:", "made" if python("cover.py", item)(log) == 0 else "not made, see cover.log", flush=True)
    if item.exists():                                                                  # before the video appears, so the owner sees them
        try:
            print("hashtags:", *(hashtags.apply(item) or ["kept"]), flush=True)
        except (OSError, ValueError, KeyError) as e:
            print("hashtags: kept,", e, flush=True)
    step("assemble", python("assemble.py", build, ROOT / "fonts", output))
    shutil.copy2(build / "captions.srt", output.with_suffix(".srt"))
    sys.exit(print(f"FINISHED {output}"))
planet = ("--engine", "eevee", "--width", 720, "--samples", 16, "--no-blur")
step("astronaut", scene("astronaut.py", "--out", build / "astronaut"))
step("probe", scene("probe.py", "--timing", timing, "--out", build / "probe"))
step("fall", python("fall.py", timing, build / "fall", "--probe", build / "probe",
                    "--astronaut", build / "astronaut", "--jobs", 2))     # two workers: 8 GB laptop
step("dive", scene("jupiter_dive.py", *planet, "--move", "plunge", "--total", shots["dive"],
                   "--out", build / "dive"))
step("outro", scene("jupiter_dive.py", *planet, "--move", "pullback", "--total", shots["outro"],
                    "--out", build / "outro"))
step("assemble", python("assemble.py", build, ROOT / "fonts", output))
shutil.copy2(build / "captions.srt", output.with_suffix(".srt"))
print(f"FINISHED {output}")
