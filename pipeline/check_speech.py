"""Transcribe finished videos, to check the voice is clear over the sound: python check_speech.py VOICE_DIR a.mp4 ..."""
import subprocess
import sys
import numpy as np
from faster_whisper import WhisperModel

m = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=4, download_root=sys.argv[1] + "/whisper")
for path in sys.argv[2:]:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    words = [w for s in m.transcribe(np.frombuffer(raw, np.float32), word_timestamps=True)[0] for w in s.words]
    print(path, f"confidence {np.mean([w.probability for w in words]):.3f}\n  ", "".join(w.word for w in words))