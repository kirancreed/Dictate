"""Small things Dictate remembers between runs that aren't settings: the PC scan result and
where the Settings window was. Kept in %LOCALAPPDATA%\\dictate\\state.json."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

FILE = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache")) / "dictate" / "state.json"
_lock = threading.Lock()


def _load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def get(key: str, default=None):
    with _lock:
        return _load().get(key, default)


def set(key: str, value) -> None:  # noqa: A001
    with _lock:
        data = _load()
        if value is None:
            data.pop(key, None)
        else:
            data[key] = value
        try:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp = FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=1), encoding="utf-8")
            tmp.replace(FILE)
        except Exception as exc:
            print(f"[state] could not save ({exc})")
