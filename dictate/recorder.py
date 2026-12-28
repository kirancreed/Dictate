"""Microphone recording with no time limit, plus automatic microphone choice.

With microphone = "auto" (the default) the tool asks Windows which microphone is the
default *each time you start recording*, so plugging in a headset or switching to Bluetooth
earbuds is picked up without restarting. If that microphone gives pure silence (muted,
privacy-blocked or disconnected), the tool tries the other microphones and switches to one
that hears sound.
"""
from __future__ import annotations

import re
import sys
import threading
import time

import numpy as np

SAMPLE_RATE = 16000  # what the speech engines expect

# A working microphone always has some background hiss. Below this level (RMS, about -70 dBFS)
# the input is treated as dead: muted, blocked by Windows privacy settings, or not connected.
DEAD_LEVEL = 0.0003
SPEECH_LEVEL = 0.006  # about -44 dBFS: quieter than this is never counted as speech
SPEECH_SECONDS = 0.25  # this much speech-like sound means "the user is talking"
CHECK_AFTER = 1.5    # seconds of audio to look at before deciding the mic is dead
PROBE_SECONDS = 0.6  # how long the other microphones are listened to when looking for sound

# Inputs that record the computer's own sound, or are just aliases. Never picked automatically.
_NOT_A_MIC = re.compile(r"stereo mix|what u hear|loopback|wave out|sound mapper|primary sound capture", re.I)


def _sd():
    import sounddevice as sd

    return sd


def refresh_devices() -> None:
    """Make PortAudio re-read the device list, so newly plugged-in or newly default mics show up.
    PortAudio reads the list only once at start-up, so without this, switches are never seen."""
    sd = _sd()
    try:
        sd._terminate()
        sd._initialize()
    except Exception as exc:  # never fatal: the old list is still usable
        print(f"[mic] Could not refresh the device list ({exc})")


def _preferred_hostapi() -> int | None:
    """On Windows, WASAPI lists each real microphone once, with its full name, and its default
    follows the Windows sound settings. Elsewhere, use PortAudio's default host API."""
    sd = _sd()
    if sys.platform == "win32":
        for i, api in enumerate(sd.query_hostapis()):
            if "WASAPI" in api["name"]:
                return i
    return None


def list_microphones(all_apis: bool = False) -> list[tuple[int, str]]:
    """(index, name) for each input. By default one entry per real microphone (no duplicates)."""
    sd = _sd()
    api = None if all_apis else _preferred_hostapi()
    mics, seen = [], set()
    for idx, dev in enumerate(sd.query_devices()):
        if dev.get("max_input_channels", 0) <= 0:
            continue
        if api is not None and dev["hostapi"] != api:
            continue
        name = dev["name"].strip()
        if not all_apis and name.lower() in seen:
            continue
        seen.add(name.lower())
        mics.append((idx, name))
    return mics


def default_microphone() -> int | None:
    """Index of the microphone Windows (or the OS) currently uses as its default."""
    sd = _sd()
    api = _preferred_hostapi()
    if api is not None:
        idx = sd.query_hostapis(api).get("default_input_device", -1)
        if idx is not None and idx >= 0:
            return idx
    idx = sd.default.device[0]
    if idx is None or idx < 0:
        try:
            idx = sd.query_devices(kind="input")["index"]
        except Exception:
            return None
    return idx


def device_name(idx: int | None) -> str:
    if idx is None:
        return "system default"
    try:
        return _sd().query_devices(idx)["name"].strip()
    except Exception:
        return f"#{idx}"


def auto_candidates(skip: int | None = None) -> list[int]:
    """Microphones worth trying when the default one is silent."""
    return [idx for idx, name in list_microphones() if idx != skip and not _NOT_A_MIC.search(name)]


def resolve_microphone(choice) -> int | None:
    """None means "auto". Otherwise an index or part of a name from --list-mics."""
    if choice in ("", None) or str(choice).strip().lower() in ("auto", "default"):
        return None
    if isinstance(choice, int) or str(choice).strip().isdigit():
        return int(choice)
    wanted = str(choice).strip().lower()
    names = list_microphones() + list_microphones(all_apis=True)
    whole_word = re.compile(r"(?<![a-z0-9])" + re.escape(wanted) + r"(?![a-z0-9])")
    for test in (lambda n: n == wanted, whole_word.search, lambda n: wanted in n):
        for idx, name in names:
            if test(name.lower()):
                return idx
    raise SystemExit(f"No microphone matches {choice!r}. Run with --list-mics to see them.")


def rms(audio: np.ndarray) -> float:
    return float(np.sqrt(np.mean(np.square(audio, dtype=np.float64)))) if audio.size else 0.0


def resample(audio: np.ndarray, rate: float) -> np.ndarray:
    """Convert to 16 kHz. A short moving average first stops high pitches folding down into noise."""
    if audio.size == 0 or int(rate) == SAMPLE_RATE:
        return audio.astype(np.float32, copy=False)
    ratio = rate / SAMPLE_RATE
    if ratio > 1.5:
        width = int(round(ratio))
        audio = np.convolve(audio, np.ones(width) / width, mode="same")
    n = int(len(audio) / ratio)
    x_new = np.arange(n) * ratio
    return np.interp(x_new, np.arange(len(audio)), audio).astype(np.float32)


class _Input:
    """One open microphone stream. Records at the mic's own rate and channel count,
    which works with every Windows audio system, and converts to 16 kHz mono afterwards."""

    def __init__(self, device: int | None):
        sd = _sd()
        info = sd.query_devices(device if device is not None else sd.default.device[0], "input")
        self.device = device
        native_rate = float(info.get("default_samplerate") or 48000)
        native_ch = max(1, min(int(info.get("max_input_channels", 1)), 2))
        self.rate, self.channels = native_rate, native_ch
        self.chunks: list[np.ndarray] = []
        self.level = 0.0  # recent loudness, for the on-screen indicator
        self.total = 0    # samples recorded (at self.rate)
        self.floor = 0.002  # background noise level (quiet room); adapts as it records
        self.voiced = 0.0  # seconds that sounded like speech

        self._lock = threading.Lock()
        self.stream = None
        last_exc: Exception | None = None
        # Try the mic's own format first, then fall back to plain 16 kHz mono.
        for rate, ch in ((native_rate, native_ch), (native_rate, 1), (SAMPLE_RATE, 1)):
            try:
                self.stream = sd.InputStream(samplerate=rate, channels=ch, dtype="float32",
                                             device=device, callback=self._callback)
                self.rate, self.channels = rate, ch
                break
            except Exception as exc:
                last_exc = exc
        if self.stream is None:
            raise last_exc or RuntimeError("could not open the microphone")
        self.stream.start()

    def _callback(self, indata, frames, time_info, status):
        mono = indata.mean(axis=1) if indata.shape[1] > 1 else indata[:, 0].copy()
        with self._lock:
            self.chunks.append(mono)
            self.total += len(mono)
        loud = rms(mono)
        self.level = 0.7 * self.level + 0.3 * loud
        # Speech = clearly louder than the background noise (which is tracked as it changes).
        self.floor = min(loud, self.floor * 1.003) if loud > 0 else self.floor
        if loud > max(SPEECH_LEVEL, self.floor * 3.5):
            self.voiced += len(mono) / self.rate

    def samples(self, seconds: float | None = None) -> np.ndarray:
        with self._lock:
            audio = np.concatenate(self.chunks) if self.chunks else np.zeros(0, dtype=np.float32)
        if seconds is not None:
            audio = audio[: int(seconds * self.rate)]
        return audio

    def since(self, start16k: int) -> np.ndarray:
        """16 kHz audio from sample `start16k` (16 kHz count) up to now."""
        first = int(start16k * self.rate / SAMPLE_RATE)
        with self._lock:
            chunks, pos, out = self.chunks, 0, []
            for c in chunks:
                end = pos + len(c)
                if end > first:
                    out.append(c[max(0, first - pos):])
                pos = end
        audio = np.concatenate(out) if out else np.zeros(0, dtype=np.float32)
        return resample(audio, self.rate)

    def seconds(self) -> float:
        with self._lock:
            return sum(len(c) for c in self.chunks) / self.rate

    def close(self) -> np.ndarray:
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass
        return resample(self.samples(), self.rate)


class Recorder:
    """start() / stop(). With microphone "auto", follows the current Windows default mic and
    skips a dead one. on_event(kind, mic_name) hears about "mic", "dead" and "switched"."""

    def __init__(self, microphone="auto", fallback: bool = True, on_event=None):
        self.fixed = resolve_microphone(microphone)
        self.auto = self.fixed is None
        self.fallback = fallback
        self.on_event = on_event or (lambda kind, name: None)
        self._input: _Input | None = None
        self.last_input_id = None
        self._lock = threading.Lock()
        self.mic_name = ""
        self._dead_default: str | None = None  # Windows default mic that gave no sound last time
        self._last_good: int | None = None     # ... and the mic we switched to instead
        self._known: set[str] | None = None    # mic names seen at the last recording
        self._newest: str | None = None        # a mic connected since then: it wins
        if self.auto:
            try:
                self._known = self._mic_names()
            except Exception:
                self._known = None

    @property
    def recording(self) -> bool:
        return self._input is not None

    @property
    def level(self) -> float:
        inp = self._input
        return inp.level if inp is not None else 0.0

    @property
    def speech_heard(self) -> bool:
        """True once something that sounds like a voice was recorded."""
        inp = self._input
        return inp is not None and inp.voiced >= SPEECH_SECONDS

    def audio_since(self, start16k: int):
        """(input id, 16 kHz audio from start16k). The id changes if the microphone switched."""
        inp = self._input
        if inp is None:
            return None, np.zeros(0, dtype=np.float32)
        return id(inp), inp.since(start16k)

    @property
    def input_id(self):
        return id(self._input) if self._input is not None else None

    def start(self) -> None:
        with self._lock:
            if self._input is not None:
                return
            note = ""
            if self.auto:
                refresh_devices()
                device = default_microphone()
                name = device_name(device)
                newest = self._check_new_mics()
                if newest is not None and newest[1] != name:
                    # A headset or earphones were connected: use them, even if Windows
                    # didn't make them the default, until they are disconnected.
                    device, name = newest
                    note = " (connected after Dictate started)"
                if self._dead_default == name and self._last_good is not None:
                    # Same silent default as last time: go straight to the mic that worked.
                    device, note = self._last_good, f" (your default, {name}, was silent last time)"
                elif self._dead_default != name:
                    self._dead_default, self._last_good = None, None  # the default changed: trust it again
            else:
                device = self.fixed
            try:
                self._input = _Input(device)
            except Exception as exc:
                if not self.auto:
                    raise
                print(f"[mic] Could not open {device_name(device)} ({exc}); trying the others")
                self._input = self._first_that_opens(skip=device)
                if self._input is None:
                    raise
            inp = self._input
            self.mic_name = device_name(inp.device)
        print(f"[mic] using: {self.mic_name}{note}")
        self.on_event("mic", self.mic_name)
        if self.auto and self.fallback:
            threading.Thread(target=self._watch_for_silence, args=(inp,), daemon=True).start()

    @staticmethod
    def _mic_names() -> set[str]:
        return {name for _idx, name in list_microphones() if not _NOT_A_MIC.search(name)}

    def _check_new_mics(self) -> tuple[int, str] | None:
        """Notices mics connected since the last recording. Returns (index, name) of the most
        recently connected one that is still there, or None to follow the Windows default."""
        mics = [(i, n) for i, n in list_microphones() if not _NOT_A_MIC.search(n)]
        names = {n for _i, n in mics}
        if self._known is not None:
            added = [n for _i, n in mics if n not in self._known]
            if added:
                self._newest = added[-1]
                print(f"[mic] newly connected: {', '.join(added)}")
        self._known = names
        if self._newest is not None and self._newest not in names:
            print(f"[mic] {self._newest} was disconnected; back to the Windows default")
            self._newest = None
        if self._newest is None:
            return None
        for i, n in mics:
            if n == self._newest:
                return i, n
        return None

    @staticmethod
    def _first_that_opens(skip):
        for idx in auto_candidates(skip):
            try:
                return _Input(idx)
            except Exception:
                continue
        return None

    def _watch_for_silence(self, inp: _Input) -> None:
        """After CHECK_AFTER seconds, if the mic is dead, listen to the others and switch."""
        while self._input is inp and inp.seconds() < CHECK_AFTER:
            time.sleep(0.1)
        if self._input is not inp:
            return
        if rms(inp.samples(CHECK_AFTER)) >= DEAD_LEVEL:
            return  # it is alive, even if you have not spoken yet
        print(f"[mic] {self.mic_name} gives no sound at all. Looking for a microphone that does...")
        self.on_event("dead", self.mic_name)
        probes = []
        for idx in auto_candidates(skip=inp.device):
            try:
                probes.append(_Input(idx))
            except Exception:
                continue
        time.sleep(PROBE_SECONDS)
        best, best_level = None, DEAD_LEVEL
        for p in probes:
            p.close()
            level = rms(p.samples())
            if level > best_level:
                best, best_level = p.device, level
        with self._lock:
            if self._input is not inp:
                return  # recording already stopped
            if best is None:
                print("[mic] No microphone is giving sound. Check it isn't muted, and that "
                      "Windows Settings > Privacy > Microphone allows desktop apps.")
                return
            try:
                new = _Input(best)
            except Exception as exc:
                print(f"[mic] Could not switch to {device_name(best)} ({exc})")
                return
            inp.close()  # its audio was silence, so it is dropped
            self._input = new
            if self._dead_default is None:
                self._dead_default = self.mic_name
            self._last_good = best
            self.mic_name = device_name(best)
        print(f"[mic] switched to: {self.mic_name} (say your first words again)")
        self.on_event("switched", self.mic_name)

    def stop(self) -> np.ndarray:
        with self._lock:
            inp, self._input = self._input, None
        if inp is None:
            return np.zeros(0, dtype=np.float32)
        self.last_input_id = id(inp)
        return inp.close()
