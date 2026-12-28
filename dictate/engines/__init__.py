"""Speech-to-text engines. Pick one with `engine = "..."` in config.toml or --engine.

To add an engine later: write a module with a class that subclasses Engine,
then add one line to ENGINES below. Nothing else needs to change.
"""
from __future__ import annotations

import importlib
import importlib.util

from dictate.engines.base import Engine, EngineNotInstalled

# name -> ("module", "ClassName", "pip package that provides it", "one-line description")
ENGINES = {
    "faster-whisper": ("dictate.engines.whisper", "WhisperEngine", "faster-whisper",
                       "OpenAI Whisper, runs locally. Accurate, 99 languages incl. Hindi. Default."),
    "moonshine": ("dictate.engines.moonshine", "MoonshineEngine", "moonshine-voice",
                  "Moonshine, runs locally. Very fast on CPU, best for English."),
    "parakeet": ("dictate.engines.parakeet", "ParakeetEngine", "onnx-asr[hub]",
                 "NVIDIA Parakeet v3, runs locally. Accurate and fast on CPU; English + 24 European languages."),
}


def engine_for(settings: dict) -> str:
    """The engine to use. With faster-whisper (the default), the chosen model decides:
    the Balanced model (Parakeet) runs on its own engine."""
    name = settings["engine"]
    if name == "faster-whisper":
        from dictate import models

        m = models.info(models.resolve(settings["model"], settings.get("model_dir", "")))
        if m is not None and m.engine == "parakeet":
            return "parakeet"
    return name


def create_engine(settings: dict) -> Engine:
    name = engine_for(settings)
    if name not in ENGINES:
        raise SystemExit(f"Unknown engine {name!r}. Choose one of: {', '.join(ENGINES)}")
    module_name, class_name, package, _ = ENGINES[name]
    module = importlib.import_module(module_name)
    try:
        return getattr(module, class_name)(settings)
    except EngineNotInstalled:
        raise SystemExit(
            f"The '{name}' engine is not installed. Install it with:\n"
            f"    pip install {package}\n"
            f"(run that in CMD with the .venv activated, then start dictate again)"
        )


def installed(name: str) -> bool:
    package_module = {"faster-whisper": "faster_whisper", "moonshine": "moonshine_voice",
                      "parakeet": "onnx_asr"}[name]
    return importlib.util.find_spec(package_module) is not None
