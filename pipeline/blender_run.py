"""Run a Blender scene script, restarting it if the graphics driver crashes.

The scene scripts skip frames that are already on disk, so a restart carries on where it stopped.
Python errors in a scene (exit code 1) are real bugs and are not retried.
"""
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAUSE = 10       # seconds for the driver to recover


def repeated(folder):
    """Share of frames that are byte-for-byte the same size as another: near zero for a real animation."""
    sizes = [f.stat().st_size for f in Path(folder).glob("f_*.png")]
    return max(map(sizes.count, set(sizes))) / len(sizes) if sizes else 1.0


def blender_path():
    if os.environ.get("BLENDER"):
        return os.environ["BLENDER"]
    exe = "blender.exe" if os.name == "nt" else "blender"
    return str(next((ROOT / "tools").glob(f"blender-*/{exe}")))


def finished_frames(args):
    out = Path(str(args[list(args).index("--out") + 1]))
    return sum(1 for f in out.glob("*.png") if not f.name.startswith("_partial"))


def drop_damaged(folder):
    """A power cut or crash can leave half-written pictures; remove them so they are drawn again."""
    for f in Path(folder).glob("f_*.png"):
        with open(f, "rb") as h:
            h.seek(max(0, f.stat().st_size - 12))
            whole = h.read() == b"\0\0\0\0IEND\xaeB`\x82"
        if not whole:
            f.unlink()
            print(f"  {f.name} was damaged, drawing it again", flush=True)


def run_scene(script, args, log, tries=4):
    """tries counts crashes in a row that produced no new frame."""
    cmd = [blender_path(), "-b", "--factory-startup", "--python-exit-code", "1",
           "-P", str(ROOT / "scenes" / script), "--", *map(str, args)]
    drop_damaged(args[list(args).index("--out") + 1])
    stuck, before = 0, finished_frames(args)
    while stuck < tries:
        code = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT).returncode
        if code in (0, 1):
            return code
        now = finished_frames(args)
        stuck, before = (0 if now > before else stuck + 1), now
        print(f"  Blender crashed (code {code}) with {now} frames done, restarting", flush=True)
        time.sleep(PAUSE)
    return code
