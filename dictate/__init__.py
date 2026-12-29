"""Free, offline, hotkey voice dictation."""
import os as _os

__version__ = "1.0.1"

# Keep the model downloader quiet: no "set a HF_TOKEN" or symlink warnings in the console.
# Dictate downloads public models without an account, which is fine (just a lower rate limit).
_os.environ.setdefault("HF_HUB_VERBOSITY", "error")
_os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
_os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
