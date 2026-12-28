"""faster-whisper engine: local Whisper. Accurate, many languages (incl. Hindi), offline after download."""
from __future__ import annotations

import time

from dictate.engines.base import Engine, EngineNotInstalled
from dictate.engines.gpu import cuda_ready_for_whisper, nvidia_gpu_name

def pick_device(settings: dict) -> tuple[str, str]:
    """Returns (device, compute_type), resolving "auto"."""
    device, compute = settings["device"], settings["compute_type"]
    if device == "auto":
        if cuda_ready_for_whisper():
            device = "cuda"
        else:
            device = "cpu"
            gpu = nvidia_gpu_name()
            if gpu:
                print(f"[gpu] Found {gpu}, but the CUDA libraries faster-whisper needs are missing, "
                      "so using the CPU.")
    if compute == "auto":
        compute = "float16" if device == "cuda" else "int8"
    return device, compute


class WhisperEngine(Engine):
    name = "faster-whisper"

    def __init__(self, settings: dict):
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise EngineNotInstalled from exc

        lang = settings["language"]
        self.language = None if lang in ("", "auto") else lang
        device, compute = pick_device(settings)
        from dictate import models

        model = models.resolve(settings["model"], settings["model_dir"])
        self.model_name = model
        self.model = self._load(WhisperModel, model, device, compute, settings["model_dir"])
        self.on_gpu = self.model is not None and device != "cpu"
        if self.model is None:  # the GPU failed to load: fall back to the CPU once
            self.model = self._load(WhisperModel, model, "cpu", "int8", settings["model_dir"], final=True)
        # On the processor, greedy decoding is about 2-3x faster with almost the same accuracy.
        self.beam_size = 5 if self.on_gpu else 1

    @staticmethod
    def _load(WhisperModel, model, device, compute, model_dir, final=False):
        print(f"[model] Loading the speech model '{model}' on {device} ({compute})...")
        t0 = time.time()
        try:
            from dictate.engines.parakeet import physical_cores

            m = WhisperModel(model, device=device, compute_type=compute, download_root=model_dir or None,
                             cpu_threads=physical_cores() if device == "cpu" else 0)
        except Exception as exc:
            if final or device == "cpu":
                raise
            print(f"[gpu] Could not use the GPU ({exc}). Falling back to the CPU.")
            return None
        print(f"[model] Ready in {time.time() - t0:.1f}s")
        return m

    def transcribe(self, audio, prompt: str = "") -> str:
        """prompt: the text said just before (live transcription), so the next part flows on."""
        if self.too_short(audio):
            return ""
        segments, _info = self.model.transcribe(
            audio,
            language=self.language,
            initial_prompt=prompt[-200:] or None,
            vad_filter=True,       # skip silence, which also stops "Thank you." hallucinations
            beam_size=self.beam_size,
            condition_on_previous_text=False,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
