"""The small interface every speech engine follows."""
from __future__ import annotations

import numpy as np

SAMPLE_RATE = 16000  # the recorder always gives 16 kHz mono float32


class EngineNotInstalled(Exception):
    """Raised by an engine whose Python package is missing."""


class Engine:
    """Load a model in __init__, then turn audio into text with transcribe()."""

    name = "engine"

    def __init__(self, settings: dict):
        raise NotImplementedError

    def transcribe(self, audio: np.ndarray, prompt: str = "") -> str:
        """audio: 16 kHz mono float32 numpy array. Returns the text ('' if nothing said).
        prompt: the words said just before this audio (engines may ignore it)."""
        raise NotImplementedError

    @staticmethod
    def too_short(audio) -> bool:
        return isinstance(audio, np.ndarray) and audio.size < SAMPLE_RATE * 0.3  # under 0.3 s
