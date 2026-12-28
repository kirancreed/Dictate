"""NVIDIA Parakeet TDT 0.6B v3 (via onnx-asr): the "Balanced" model.

Very accurate for English (and 24 European languages), adds punctuation and capitals by
itself, and runs fast on an ordinary laptop processor: about a second for a long sentence.
It is free (CC-BY-4.0) and works offline once downloaded. Hindi and other Indian languages
are not supported: use the "Most accurate" model (Whisper turbo) for those.
"""
from __future__ import annotations

import os
import time

from dictate.engines.base import SAMPLE_RATE, Engine, EngineNotInstalled

MODEL_KEY = "parakeet-v3"
ONNX_ASR_NAME = "nemo-parakeet-tdt-0.6b-v3"


def physical_cores() -> int:
    try:
        import psutil

        n = psutil.cpu_count(logical=False)
        if n:
            return n
    except Exception:
        pass
    return max(1, (os.cpu_count() or 2) // 2)


class ParakeetEngine(Engine):
    name = "parakeet"

    def __init__(self, settings: dict):
        try:
            import onnx_asr
            import onnxruntime as rt
        except ImportError as exc:
            raise EngineNotInstalled from exc
        from dictate import models

        md = settings.get("model_dir", "")
        folder = models.snapshot_dir(MODEL_KEY, md)
        if folder is None:  # not downloaded yet: get it now (shows progress on the pill)
            print("[model] Downloading the speech model…")
            models.download(MODEL_KEY, md)
            folder = models.snapshot_dir(MODEL_KEY, md)
            if folder is None:
                raise FileNotFoundError("The speech model download did not complete.")
        opts = rt.SessionOptions()
        opts.intra_op_num_threads = physical_cores()
        opts.log_severity_level = 3
        print(f"[model] Loading Parakeet v3 (int8) on the processor, {opts.intra_op_num_threads} cores…")
        t0 = time.time()
        self.model = onnx_asr.load_model(ONNX_ASR_NAME, str(folder), quantization="int8", sess_options=opts)
        self.model_name = MODEL_KEY
        print(f"[model] Ready in {time.time() - t0:.1f}s")

    def transcribe(self, audio, prompt: str = "") -> str:
        if self.too_short(audio):
            return ""
        result = self.model.recognize(audio.astype("float32", copy=False), sample_rate=SAMPLE_RATE)
        text = result if isinstance(result, str) else getattr(result, "text", str(result))
        return " ".join(text.split()).strip()
