"""Transcribe while you talk (always on; live_transcribe = false in config.toml turns it off).

Short dictations (under about 15 seconds) are written in one pass when you stop: one pass
over the whole sentence is the most accurate, and it takes about a second.
In longer dictations, the recording is cut at a natural pause after every 15-25 seconds and
each finished part is turned into text in the background. When you stop, only the last part
is left to do, so even a long dictation appears a second or two after you finish.

The parts are joined into one text, and clean-up (fillers, repeats, hidden words, smart
mode) runs on the whole text, so the result is the same as before, just sooner.
It works with every engine. Set live_transcribe = false to transcribe everything at the end.
"""
from __future__ import annotations

import threading
import time

import numpy as np

RATE = 16000
MIN_PART = 15.0     # seconds: don't cut parts shorter than this (short speech: one pass, most accurate)
MAX_PART = 25.0     # seconds: cut here even without a clear pause
PAUSE = 0.45        # seconds of quiet that count as a pause between phrases
FRAME = 0.03        # seconds per loudness measurement
TAIL_GUARD = 0.25   # never cut in the last moment of audio (words may still be arriving)


def _frame_levels(audio: np.ndarray) -> np.ndarray:
    n = int(FRAME * RATE)
    usable = len(audio) // n * n
    if usable == 0:
        return np.zeros(0)
    frames = audio[:usable].reshape(-1, n).astype(np.float64)
    return np.sqrt(np.mean(frames * frames, axis=1))


def find_cut(audio: np.ndarray, force: bool = False) -> int | None:
    """Where to cut `audio` (sample index), at the middle of the last good pause after MIN_PART,
    or None. With force=True (part too long), the quietest moment of the last 5 s."""
    lv = _frame_levels(audio)
    if lv.size == 0:
        return None
    loud = np.percentile(lv, 90)
    quiet = max(np.percentile(lv, 10) * 2.0, loud * 0.12, 0.002)
    first = int(MIN_PART / FRAME)
    last = len(lv) - int(TAIL_GUARD / FRAME)
    need = int(PAUSE / FRAME)
    best, run_start = None, None
    for i in range(first, max(first, last)):
        if lv[i] < quiet:
            if run_start is None:
                run_start = i
            if i - run_start + 1 >= need:
                best = (run_start + i) // 2  # middle of the pause so far
        else:
            run_start = None
    if best is None and force:
        lo = max(first, len(lv) - int(5 / FRAME))
        if last > lo:
            best = lo + int(np.argmin(lv[lo:last]))
    return None if best is None else int((best + 0.5) * FRAME * RATE)


class LiveSession:
    """One recording. Call finish(full_audio) after the recording stopped to get the text."""

    def __init__(self, recorder, transcribe, engine_lock: threading.Lock):
        self.recorder = recorder
        self.transcribe = transcribe    # transcribe(audio, prompt) -> str
        self.lock = engine_lock
        self.cut = 0                    # 16 kHz samples already turned into text
        self.parts: list[str] = []
        self.input_id = recorder.input_id
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True, name="live")
        self._thread.start()

    def _run(self) -> None:
        while not self._stop.wait(0.4):
            try:
                self._step()
            except Exception as exc:  # live mode is only a speed-up: the end result still comes
                print(f"[live] {exc}")
                return

    def _step(self) -> None:
        inp, audio = self.recorder.audio_since(self.cut)
        if inp is None:
            return
        if inp != self.input_id:  # the microphone was switched: start again with the new one
            self.input_id, self.cut, self.parts = inp, 0, []
            return
        seconds = len(audio) / RATE
        if seconds < MIN_PART + PAUSE:
            return
        at = find_cut(audio, force=seconds >= MAX_PART)
        if at is None:
            return
        part = audio[:at]
        t0 = time.time()
        with self.lock:
            text = self.transcribe(part, " ".join(self.parts))
        self.cut += at
        if text:
            self.parts.append(text)
        print(f"[live] part {len(self.parts)}: {at / RATE:.1f}s of audio in {time.time() - t0:.1f}s")

    def finish(self, full_audio: np.ndarray) -> str:
        """The whole text. full_audio is what the recorder returned when it stopped."""
        self._stop.set()
        self._thread.join()
        if getattr(self.recorder, "last_input_id", self.input_id) != self.input_id:
            self.cut, self.parts = 0, []  # the microphone switched after the last part
        if self.cut > len(full_audio):  # shouldn't happen; be safe and do it all again
            self.cut, self.parts = 0, []
        rest = full_audio[self.cut:]
        with self.lock:
            tail = self.transcribe(rest, " ".join(self.parts))
        if self.parts:
            print(f"[live] {len(self.parts)} part(s) done while you talked; last {len(rest) / RATE:.1f}s now")
        return " ".join([p for p in self.parts + [tail] if p]).strip()

    def abandon(self) -> None:
        self._stop.set()
