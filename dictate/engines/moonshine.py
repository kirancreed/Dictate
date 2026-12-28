"""Moonshine engine (pip package "moonshine-voice"): very fast on a normal CPU, made for English.

Free and offline after the first download. It runs on the CPU, so a GPU is not needed.
English models are MIT licensed. Its other languages (ar, de, es, ja, ko, uk, vi, zh)
use a non-commercial licence. It has no Hindi model: use faster-whisper for Hindi.
"""
from __future__ import annotations

import time
from pathlib import Path

from dictate.engines.base import SAMPLE_RATE, Engine, EngineNotInstalled

# Our size names -> Moonshine model names. Its own names (e.g. "small-streaming") also work.
SIZES = {"tiny": "tiny", "base": "base", "small": "small-streaming", "medium": "medium-streaming"}
AUTO_SIZE = "small"  # quick on any laptop CPU; Moonshine does not use the GPU here


class MoonshineEngine(Engine):
    name = "moonshine"

    def __init__(self, settings: dict):
        try:
            from moonshine_voice import Transcriber, get_model_for_language, string_to_model_arch
        except ImportError as exc:
            raise EngineNotInstalled from exc

        lang = settings["language"]
        if lang in ("", "auto"):
            print("[model] Moonshine can't detect the language; using English (en).")
            lang = "en"
        size = settings["model"]
        if size == "auto":
            size = AUTO_SIZE
            print(f"[model] model = auto: picked '{size}' for Moonshine.")
        arch_name = SIZES.get(size, size)
        try:
            arch = string_to_model_arch(arch_name)
        except ValueError:
            raise SystemExit(f"Moonshine has no model {size!r}. Use tiny, base, small or medium.")
        if settings["device"] == "cuda":
            print("[model] Note: Moonshine runs on the CPU; the device setting is ignored.")

        print(f"[model] Moonshine '{arch_name}' ({lang}). The first run downloads it once...")
        t0 = time.time()
        try:
            path, arch = get_model_for_language(
                lang, arch, cache_root=Path(settings["model_dir"]) if settings["model_dir"] else None)
        except Exception as exc:
            raise SystemExit(f"Moonshine could not get the '{arch_name}' model for language {lang!r}: {exc}\n"
                             "(Hindi and most other languages need engine = \"faster-whisper\".)")
        self.model = Transcriber(model_path=path, model_arch=arch)
        print(f"[model] Ready in {time.time() - t0:.1f}s")

    def transcribe(self, audio, prompt: str = "") -> str:
        if self.too_short(audio):
            return ""
        transcript = self.model.transcribe_without_streaming(audio.tolist(), sample_rate=SAMPLE_RATE)
        return " ".join(line.text.strip() for line in transcript.lines if line.text.strip()).strip()
