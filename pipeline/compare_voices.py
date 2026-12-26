"""Read a story in several Kokoro voices and see how well speech recognition hears each one.

python compare_voices.py STORY.json VOICE_DIR OUT_DIR voice [voice ...]
"""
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
text = " ".join(l["text"].replace("|", "") for l in story["lines"])
kokoro = Kokoro(str(voice_dir / "kokoro-v1.0.onnx"), str(voice_dir / "voices-v1.0.bin"))
whisper = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=4,
                       download_root=str(voice_dir / "whisper"))
rng = np.random.default_rng(1)

for name in sys.argv[4:]:
    x, sr = kokoro.create(text, voice=name, speed=1.0, lang="en-gb" if name[0] == "b" else "en-us")
    x = x / np.abs(x).max() * .9
    with wave.open(str(out / f"{name}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    n = int(len(x) * 16000 / sr)
    y = np.interp(np.arange(n) * sr / 16000, np.arange(len(x)), x).astype(np.float32)
    noisy = y + rng.standard_normal(n).astype(np.float32) * np.sqrt(np.mean(y ** 2)) * .7
    line = [f"{name:12} {len(x) / sr:5.1f}s"]
    for label, audio in (("clean", y), ("noisy", noisy)):
        words = [w for s in whisper.transcribe(audio, word_timestamps=True, beam_size=1)[0] for w in s.words]
        line.append(f"{label} confidence {np.mean([w.probability for w in words]):.3f}")
        if label == "clean":
            heard = re.sub(r"\s+", " ", "".join(w.word for w in words)).strip()
    print("  ".join(line), "\n   heard:", heard, flush=True)
