"""Is there an NVIDIA GPU we can use? Used by the "auto" model and device settings."""
from __future__ import annotations

import shutil
import subprocess
import sys


def nvidia_gpu_name() -> str | None:
    """Name of the first NVIDIA GPU, found with nvidia-smi (comes with the NVIDIA driver)."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
        out = subprocess.run([exe, "--query-gpu=name", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=5, creationflags=flags)
        name = out.stdout.strip().splitlines()[0].strip() if out.returncode == 0 and out.stdout.strip() else ""
        return name or None
    except Exception:
        return None


def cuda_ready_for_whisper() -> bool:
    """True when faster-whisper's backend (CTranslate2) can actually use CUDA."""
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False
