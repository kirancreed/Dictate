"""Start / stop sounds. sound = "soft" (default, a quiet short tone), "beep" (the old beep) or "off"."""
from __future__ import annotations

import io
import sys
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np

RATE = 22050


def _tone(freqs: list[float], ms: int, volume: float) -> bytes:
    """A short sine "pop" with a smooth fade in and out, so it never clicks or sounds harsh."""
    n = int(RATE * ms / 1000)
    t = np.arange(n) / RATE
    wave_ = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
    env = np.sin(np.pi * np.linspace(0, 1, n)) ** 2  # soft rise and fall
    data = (wave_ * env * volume * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data)
    return buf.getvalue()


class Sounds:
    def __init__(self, mode: str = "soft", volume: int = 30):
        self.mode = mode if mode in ("soft", "beep", "off") else "soft"
        self.files: dict[str, str] = {}
        if self.mode == "soft" and sys.platform == "win32":
            vol = max(0, min(int(volume), 100)) / 100 * 0.5
            folder = Path(tempfile.gettempdir()) / "dictate-sounds"
            folder.mkdir(exist_ok=True)
            for name, freqs, ms in (("start", [660, 990], 90), ("stop", [520, 780], 90),
                                    ("cancel", [400], 60), ("lock", [780, 1170], 70)):
                path = folder / f"{name}-{int(vol * 100)}.wav"
                if not path.exists():
                    path.write_bytes(_tone(freqs, ms, vol))
                self.files[name] = str(path)

    def play(self, name: str) -> None:
        if self.mode == "off" or sys.platform != "win32":
            return
        import winsound

        if self.mode == "beep":
            freq = {"start": 880, "stop": 440, "lock": 1100, "cancel": 300}.get(name, 600)
            threading.Thread(target=winsound.Beep, args=(freq, 110), daemon=True).start()
            return
        path = self.files.get(name)
        if path:
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
