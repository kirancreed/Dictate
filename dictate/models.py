"""Speech models: which ones exist, which suits this PC, and which are on disk.

  base            Fast           ~145 MB   Whisper base: all languages, quickest, less accurate
  parakeet-v3     Balanced       ~630 MB   NVIDIA Parakeet v3: English + 24 European languages,
                                           accurate, with punctuation, about 1 s on a laptop CPU
  large-v3-turbo  Most accurate  ~1.6 GB   Whisper turbo: all languages incl. Hindi, the most
                                           accurate; fast with an NVIDIA GPU, slower without one

Balanced is the default. With an NVIDIA graphics card, Most accurate is recommended instead.
A model is downloaded only when you pick it (or the installer fetches the recommended one).
All are free and work offline once downloaded.
"""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ModelInfo:
    key: str          # what goes in config.toml: model = "..."
    title: str
    repo: str         # Hugging Face repository it downloads from
    size_mb: int      # approximate download size
    min_ram_gb: int
    note: str
    engine: str = "whisper"          # whisper (faster-whisper) | parakeet (onnx-asr)
    heavy: bool = False              # slow without an NVIDIA GPU
    languages: str = "All languages"
    files: tuple = field(default=("config.json", "preprocessor_config.json", "model.bin",
                                  "tokenizer.json", "vocabulary.*"))


PARAKEET_FILES = ("config.json", "config.yaml", "vocab.txt",
                  "encoder-model.int8.onnx*", "decoder_joint-model.int8.onnx*")

MODELS = [
    ModelInfo("base", "Fast", "Systran/faster-whisper-base", 145, 2,
              "Quickest results, with more mistakes. Good for short notes."),
    ModelInfo("parakeet-v3", "Balanced", "istupakov/parakeet-tdt-0.6b-v3-onnx", 630, 4,
              "Accurate and fast on any laptop, with punctuation built in.",
              engine="parakeet", languages="English and 24 European languages", files=PARAKEET_FILES),
    ModelInfo("large-v3-turbo", "Most accurate", "mobiuslabsgmbh/faster-whisper-large-v3-turbo", 1620, 8,
              "The highest accuracy, including Hindi and other Indian languages.", heavy=True),
]
BY_KEY = {m.key: m for m in MODELS}
ALIASES = {"turbo": "large-v3-turbo", "parakeet": "parakeet-v3", "balanced": "parakeet-v3",
           "fast": "base", "accurate": "large-v3-turbo"}
DEFAULT = "parakeet-v3"
SCAN_VERSION = 2


def info(key: str) -> ModelInfo | None:
    return BY_KEY.get(ALIASES.get(key, key))


def size_text(mb: float) -> str:
    return f"{mb / 1024:.1f} GB" if mb >= 1000 else f"{mb:.0f} MB"


# --------------------------------------------------------------------------- scan my PC
@dataclass
class PCInfo:
    ram_gb: float
    cores: int
    cpu: str
    gpu: str
    free_disk_gb: float
    nvidia: bool = False   # an NVIDIA card that Whisper can use

    @property
    def fast_gpu(self) -> bool:
        return self.nvidia

    def summary(self) -> str:
        parts = [f"{self.ram_gb:.0f} GB memory", f"{self.cores} processor threads"]
        if self.gpu:
            parts.append(self.gpu)
        return ", ".join(parts)


def _ram_gb() -> float:
    if sys.platform == "win32":
        import ctypes

        class MEMSTATUS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        st = MEMSTATUS()
        st.dwLength = ctypes.sizeof(MEMSTATUS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
        return st.ullTotalPhys / 1024 ** 3
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3
    except (ValueError, OSError, AttributeError):
        return 8.0


def _windows_names(cls: str) -> list[str]:
    """Names of CPUs or graphics cards from Windows (PowerShell, no window shown)."""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"(Get-CimInstance {cls}).Name"],
            capture_output=True, text=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return [ln.strip() for ln in out.stdout.splitlines() if ln.strip()]
    except Exception:
        return []


def scan_pc(model_dir: str = "") -> PCInfo:
    cpu, gpu = "", ""
    if sys.platform == "win32":
        cpus = _windows_names("Win32_Processor")
        cpu = cpus[0] if cpus else ""
        gpus = [g for g in _windows_names("Win32_VideoController") if "basic display" not in g.lower()]
        gpu = " + ".join(gpus[:2])
    try:
        free = shutil.disk_usage(cache_root(model_dir) if cache_root(model_dir).exists() else Path.home()).free
    except Exception:
        free = 0
    try:
        from dictate.engines.gpu import cuda_ready_for_whisper, nvidia_gpu_name

        nvidia = bool(nvidia_gpu_name()) and cuda_ready_for_whisper()
    except Exception:
        nvidia = False
    return PCInfo(ram_gb=_ram_gb(), cores=os.cpu_count() or 2, cpu=cpu, gpu=gpu,
                  free_disk_gb=free / 1024 ** 3, nvidia=nvidia)


def recommend(pc: PCInfo) -> str:
    """Balanced for everyone; Most accurate when an NVIDIA GPU makes it fast; Fast on very small PCs."""
    if pc.nvidia and pc.ram_gb >= 7.5:
        return "large-v3-turbo"
    if pc.ram_gb < 3.5:
        return "base"
    return DEFAULT


def slow_here(key: str, pc: PCInfo | None) -> bool:
    """True when this model will take noticeably longer on this PC (heavy, and no NVIDIA GPU)."""
    m = info(key)
    return bool(m and m.heavy and pc is not None and not pc.nvidia)


def recommended_model(model_dir: str = "") -> tuple[str, PCInfo]:
    """Scan once and remember the answer (scanning takes a second or two)."""
    from dictate import state

    saved = state.get("scan")
    if saved and saved.get("v") == SCAN_VERSION:
        try:
            pc = PCInfo(**saved["pc"])
            return saved["model"], pc
        except Exception:
            pass
    pc = scan_pc(model_dir)
    model = recommend(pc)
    state.set("scan", {"v": SCAN_VERSION, "model": model, "pc": pc.__dict__})
    return model, pc


def rescan(model_dir: str = "") -> tuple[str, PCInfo]:
    from dictate import state

    state.set("scan", None)
    return recommended_model(model_dir)


def resolve(model: str, model_dir: str = "") -> str:
    """config value -> model name. "auto" means the standard model, the same on every PC."""
    model = (model or "auto").strip().lower()
    if model in ("auto", ""):
        return DEFAULT
    return ALIASES.get(model, model)


# --------------------------------------------------------------------------- on disk
def cache_root(model_dir: str = "") -> Path:
    if model_dir:
        return Path(model_dir)
    try:
        from huggingface_hub.constants import HF_HUB_CACHE

        return Path(HF_HUB_CACHE)
    except Exception:
        home = os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface"
        return Path(home) / "hub"


def repo_dir(key: str, model_dir: str = "") -> Path:
    m = info(key)
    repo = m.repo if m else key
    return cache_root(model_dir) / ("models--" + repo.replace("/", "--"))


def _files(folder: Path):
    for root, _dirs, files in os.walk(folder):
        for f in files:
            p = Path(root) / f
            try:
                if not p.is_symlink():
                    yield p
            except OSError:
                continue


def snapshot_dir(key: str, model_dir: str = "") -> Path | None:
    """The downloaded model's folder, if it's complete."""
    snaps = repo_dir(key, model_dir) / "snapshots"
    if not snaps.exists():
        return None
    m = info(key)
    must = ("encoder-model.int8.onnx", "vocab.txt") if m and m.engine == "parakeet" else ("model.bin",)
    for snap in snaps.iterdir():
        if all((snap / name).exists() for name in must):
            return snap
    return None


def installed(key: str, model_dir: str = "") -> bool:
    return snapshot_dir(key, model_dir) is not None


def size_on_disk_mb(key: str, model_dir: str = "") -> float:
    folder = repo_dir(key, model_dir)
    if not folder.exists():
        return 0.0
    return sum(p.stat().st_size for p in _files(folder)) / 1024 ** 2


def delete(key: str, model_dir: str = "") -> None:
    shutil.rmtree(repo_dir(key, model_dir), ignore_errors=False)


# Bytes downloaded so far, reported by the downloader (newer huggingface_hub versions).
_bytes = {"key": None, "done": 0, "total": 0}


def _quiet_hub_logs() -> None:
    import logging
    import warnings

    logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore", module="huggingface_hub")


def download(key: str, model_dir: str = "") -> str:
    """Download a model (blocking) into the same place faster-whisper looks. Returns its folder."""
    import huggingface_hub
    from tqdm.auto import tqdm

    _quiet_hub_logs()
    # Plain HTTPS downloads: steady progress and resume after a dropped connection. The newer
    # Xet transfer can sit still for minutes on some networks before it writes anything.
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    try:
        from huggingface_hub import constants as hub_constants

        hub_constants.HF_HUB_DISABLE_XET = True
    except (ImportError, AttributeError):
        pass
    m = info(key)
    repo = m.repo if m else key
    if "/" not in repo:
        from faster_whisper.utils import _MODELS

        repo = _MODELS.get(repo, repo)
    files = list(m.files) if m else list(ModelInfo.__dataclass_fields__["files"].default)

    class Progress(tqdm):
        """A real tqdm bar that draws into nothing: we only read how many bytes are done."""

        def __init__(self, *args, **kwargs):
            kwargs["file"] = io.StringIO()
            kwargs.pop("name", None)
            super().__init__(*args, **kwargs)
            if kwargs.get("unit") == "B":
                bars.append(self)

    bars: list = []

    def watch():  # newer huggingface_hub reports bytes received and bytes written: show the larger
        while _bytes["key"] == key:
            sized = [b for b in bars if b.total]
            if sized:
                total = max(int(b.total) for b in sized)
                done = max(int(b.n or 0) for b in sized if int(b.total) == total)
                _bytes["done"], _bytes["total"] = min(done, total), total
            time.sleep(0.25)

    _bytes.update(key=key, done=0, total=0)
    threading.Thread(target=watch, daemon=True).start()
    try:
        return huggingface_hub.snapshot_download(
            repo,
            allow_patterns=files,
            cache_dir=model_dir or None,
            tqdm_class=Progress,
        )
    finally:
        _bytes.update(key=None, done=0, total=0)


def progress_mb(key: str, model_dir: str = "") -> tuple[float, float]:
    """(MB done, MB in total) of a download, from the downloader or else from what's on disk."""
    m = info(key)
    total = m.size_mb if m else 0
    done = size_on_disk_mb(key, model_dir)
    if _bytes["key"] == key and _bytes["total"] > 0:
        done = max(done, _bytes["done"] / 1024 ** 2)
        if not total or _bytes["total"] / 1024 ** 2 >= total * 0.8:  # until every file has started
            total = _bytes["total"] / 1024 ** 2
    return min(done, total * 0.995 if total else done), total


def _mb_text(mb: float) -> str:
    return f"{mb / 1024:.2f} GB" if mb >= 1000 else f"{mb:.0f} MB"


def _console_width() -> int:
    """Characters that fit on one row of the command window, minus one.

    A line that fills the row wraps onto the next one, and then a carriage return only goes back
    to the start of that second row, so every update would print a new copy of the line."""
    try:
        cols = shutil.get_terminal_size((80, 24)).columns
    except (OSError, ValueError):
        cols = 80
    return max(40, cols - 1)


def _console_line(text: str) -> None:
    width = _console_width()
    sys.stdout.write("\r" + text[:width].ljust(width))
    sys.stdout.flush()


def download_in_console(key: str, model_dir: str = "") -> None:
    """Download with one line in the command window that updates in place:
        Downloading [##########----------]  52%  328 of 629 MB  9.8 MB/s  1 min left"""
    result: dict = {}

    def work():
        try:
            download(key, model_dir)
        except BaseException as exc:  # shown after the progress line is finished
            result["error"] = exc

    t = threading.Thread(target=work, daemon=True)
    t.start()
    start = last_move = time.time()
    last_done = -1.0
    samples: list[tuple[float, float]] = []
    while t.is_alive():
        t.join(0.5)
        done, total = progress_mb(key, model_dir)
        now = time.time()
        if done > last_done + 0.01:
            last_done, last_move = done, now
        samples.append((now, done))
        samples = [x for x in samples if now - x[0] <= 5] or samples[-1:]
        speed = (samples[-1][1] - samples[0][1]) / max(0.5, samples[-1][0] - samples[0][0])
        frac = min(0.99, done / total) if total else 0
        bar = "#" * int(frac * 20) + "-" * (20 - int(frac * 20))
        amount = f"{done:.0f} of {total:.0f} MB" if total and total < 1000 else \
            f"{_mb_text(done)} of {_mb_text(total)}"
        parts = [f"  Downloading [{bar}] {int(frac * 100):3d}%", amount]
        if now - start >= 2:
            if speed > 0.05:
                left = (total - done) / speed
                parts += [f"{speed:.1f} MB/s",
                          f"{int(left // 60) + 1} min left" if left >= 60 else f"{int(left) + 1} s left"]
            elif done < 1:
                parts.append("connecting...")
            elif now - last_move >= 15:
                parts.append("waiting for data...")
        line = parts[0]
        for part in parts[1:]:  # in a narrow window, leave out whole parts from the end
            if len(line) + 2 + len(part) > _console_width():
                break
            line += "  " + part
        _console_line(line)
    if "error" in result:
        sys.stdout.write("\n")
        raise result["error"]
    total = size_on_disk_mb(key, model_dir)
    _console_line(f"  Downloading [{'#' * 20}] 100%  {_mb_text(total)}  done")
    sys.stdout.write("\n")
    sys.stdout.flush()


# Downloads started from Settings keep going when the window is closed, so the next window
# must find them here (and never start a second download of the same model).
_downloads: dict = {}   # key -> {"thread": Thread, "error": Exception | None}


def start_download(key: str, model_dir: str = "") -> None:
    if downloading():
        return
    job = {"error": None}

    def work():
        try:
            download(key, model_dir)
        except Exception as exc:
            job["error"] = exc
            print(f"[model] download of {key} failed: {exc}")

    job["thread"] = threading.Thread(target=work, daemon=True, name=f"download-{key}")
    _downloads[key] = job
    job["thread"].start()


def downloading() -> str | None:
    """The model being downloaded right now, if any."""
    for key, job in _downloads.items():
        if job["thread"].is_alive():
            return key
    return None


def download_error(key: str):
    """The error of the last download of this model (None if it worked or never ran). Read once."""
    job = _downloads.get(key)
    if job and not job["thread"].is_alive():
        return job.pop("error", None)
    return None


def partly_downloaded(key: str, model_dir: str = "") -> bool:
    """Something is on disk but not the whole model (a download that stopped half-way)."""
    return not installed(key, model_dir) and size_on_disk_mb(key, model_dir) >= 1


def download_progress(key: str, model_dir: str = "") -> float:
    """0..1, by comparing what's on disk with the expected size (for a progress bar)."""
    done, total = progress_mb(key, model_dir)
    return min(0.99, done / total) if total else 0.0
