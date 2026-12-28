"""Settings: defaults, then config.toml, then command-line flags (last wins)."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None

DEFAULTS = {
    "hotkey": "ctrl+win",
    "mode": "smart",
    "engine": "faster-whisper",
    "language": "auto",
    "model": "auto",
    "device": "auto",
    "compute_type": "auto",
    "output": "auto",
    "popup_seconds": 8,
    "keep_on_clipboard": False,
    "microphone": "auto",
    "mic_fallback": True,
    "sound": "soft",
    "sound_volume": 30,
    "indicator": True,
    "indicator_position": "bottom",
    "tray": True,
    "cleanup": True,
    "smart": False,
    "smart_model": "gemma4:e4b",
    "smart_url": "http://127.0.0.1:11434",
    "smart_timeout": 12,
    "own_words": [],
    "model_dir": "",
    "pill_effects": True,
    "welcome": True,
    "hide_curse_words": True,
    "hidden_words": [],
    "pause_media": True,
    "live_transcribe": True,
    "handsfree_hotkey": "",
    "settings_version": 0,
}
OLD_KEYS = {"theme", "no_speech_seconds"}  # settings from earlier versions that are now ignored quietly
MODES = ("smart", "toggle", "hold")
SOUNDS = ("soft", "beep", "off")


def _config_candidates(explicit: str | None) -> list[Path]:
    if explicit:
        return [Path(explicit)]
    paths = [Path.cwd() / "config.toml", Path(__file__).resolve().parent.parent / "config.toml"]
    appdata = os.environ.get("APPDATA")
    if appdata:
        paths.append(Path(appdata) / "dictate" / "config.toml")
    paths.append(Path.home() / ".config" / "dictate" / "config.toml")
    return paths


def _load_file(explicit: str | None) -> tuple[dict, Path | None]:
    for path in _config_candidates(explicit):
        if path.is_file():
            if tomllib is None:
                sys.exit("Reading config.toml needs Python 3.11 or newer. Use command-line flags instead.")
            with path.open("rb") as fh:
                data = tomllib.load(fh)
            if "beep" in data and "sound" not in data:  # an older setting name
                data["sound"] = "beep" if data["beep"] else "off"
            data.pop("beep", None)
            unknown = set(data) - set(DEFAULTS) - OLD_KEYS
            if unknown:
                print(f"[config] Ignoring unknown settings in {path}: {', '.join(sorted(unknown))}")
            return {k: v for k, v in data.items() if k in DEFAULTS}, path
    if explicit:
        sys.exit(f"Config file not found: {explicit}")
    return {}, None


def _bool(text: str) -> bool:
    if text.lower() in ("1", "true", "yes", "on"):
        return True
    if text.lower() in ("0", "false", "no", "off"):
        return False
    raise argparse.ArgumentTypeError("use true or false")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m dictate",
        description="Press a hotkey, speak, and the text is typed where your cursor is. Free and offline.",
    )
    p.add_argument("--config", help="path to a config.toml file")
    p.add_argument("--hotkey", help='keys to press together, e.g. "ctrl+win" or "ctrl+shift" (default ctrl+win)')
    p.add_argument("--mode", choices=list(MODES),
                   help="smart = hold to talk, or double-tap for hands-free (default); "
                        "toggle = press to start/stop; hold = push-to-talk only")
    p.add_argument("--language", help='language code like "en", or "auto"')
    p.add_argument("--engine", help="speech engine: faster-whisper (default) or moonshine")
    p.add_argument("--model", help="auto (Balanced), base, parakeet-v3 or large-v3-turbo")
    p.add_argument("--device", choices=["auto", "cpu", "cuda"], help="auto = use an NVIDIA GPU if one is ready")
    p.add_argument("--compute-type", dest="compute_type", help="auto, int8, int8_float16, float16, float32")
    p.add_argument("--output", choices=["auto", "type", "popup"], help="where the text goes")
    p.add_argument("--popup-seconds", dest="popup_seconds", type=float, help="how long the popup stays open")
    p.add_argument("--keep-on-clipboard", dest="keep_on_clipboard", type=_bool, metavar="true|false")
    p.add_argument("--microphone", help='"auto" (follow the Windows default mic, the default), '
                                        "or an index or part of a name from --list-mics")
    p.add_argument("--mic-fallback", dest="mic_fallback", type=_bool, metavar="true|false",
                   help="with auto mic: switch to another mic if the default one gives no sound")
    p.add_argument("--sound", choices=list(SOUNDS), help="start/stop sound: soft (default), beep or off")
    p.add_argument("--sound-volume", dest="sound_volume", type=int, metavar="0-100")
    p.add_argument("--beep", type=_bool, metavar="true|false", help=argparse.SUPPRESS)
    p.add_argument("--indicator", type=_bool, metavar="true|false", help="show the on-screen recording pill")
    p.add_argument("--indicator-position", dest="indicator_position", choices=["bottom", "top"])
    p.add_argument("--tray", type=_bool, metavar="true|false", help="show the icon near the clock")
    p.add_argument("--cleanup", type=_bool, metavar="true|false", help="remove um/uh, fix capitals and full stops")
    p.add_argument("--all", action="store_true", help="with --list-mics: show every entry, duplicates included")
    p.add_argument("--install-shortcuts", action="store_true", help="add Start menu and desktop shortcuts, then exit")
    p.add_argument("--remove-shortcuts", action="store_true", help="remove the shortcuts and start-up entry, then exit")
    p.add_argument("--quit", action="store_true", help="close a running Dictate, then exit")
    p.add_argument("--uninstall", action="store_true",
                   help="remove shortcuts, start-up, the Installed apps entry and downloaded speech models (used by uninstall.bat)")
    p.add_argument("--startup", choices=["on", "off"], help="start Dictate by itself when Windows starts, then exit")
    p.add_argument("--setup-ai", "--setup-smart", dest="setup_smart", action="store_true",
                   help="start Ollama and download the AI clean-up model (install.bat does this), then exit")
    p.add_argument("--wait-for-old", dest="wait_for_old", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--model-dir", dest="model_dir", help="folder for downloaded models")
    p.add_argument("--hide-curse-words", dest="hide_curse_words", type=_bool, metavar="true|false",
                   help="show swear words as ****")
    p.add_argument("--welcome", action="store_true", default=None, help="show the first-run welcome again")
    p.add_argument("--settings", action="store_true", help="open the Settings window (starts Dictate if needed)")
    p.add_argument("--pause-media", dest="pause_media", type=_bool, metavar="true|false",
                   help="pause music and videos while recording (mute apps that can't pause)")
    p.add_argument("--live-transcribe", dest="live_transcribe", type=_bool, metavar="true|false",
                   help="turn speech into text while you talk, so it appears sooner (default true)")
    p.add_argument("--handsfree-hotkey", dest="handsfree_hotkey", metavar="KEYS",
                   help='an extra shortcut that starts and stops hands-free dictation, e.g. "ctrl+win+space"')
    p.add_argument("--scan", action="store_true", help="show this PC's memory, processor and graphics")
    p.add_argument("--list-models", action="store_true", help="list speech models, which are downloaded, and sizes")
    p.add_argument("--delete-model", metavar="NAME", help="delete a downloaded speech model (base, parakeet-v3, large-v3-turbo)")
    p.add_argument("--list-mics", action="store_true", help="list microphones and exit")
    p.add_argument("--list-engines", action="store_true", help="list speech engines, show which are installed, and exit")
    p.add_argument("--download-model", action="store_true", help="download the model now (for offline use later) and exit")
    p.add_argument("--file", help="transcribe an audio file and print the text, for testing")
    p.add_argument("--show-config", action="store_true", help="print the settings in use and exit")
    return p


def load_settings(argv: list[str] | None = None) -> tuple[dict, argparse.Namespace, Path | None]:
    args = build_parser().parse_args(argv)
    file_values, path = _load_file(args.config)
    settings = dict(DEFAULTS)
    settings.update(file_values)
    for key in DEFAULTS:
        value = getattr(args, key, None)
        if value is not None:
            settings[key] = value
    if args.beep is not None and args.sound is None:
        settings["sound"] = "beep" if args.beep else "off"
    if settings["mode"] not in MODES:
        sys.exit(f'mode must be one of {", ".join(MODES)}, not {settings["mode"]!r}')
    if settings["sound"] not in SOUNDS:
        sys.exit(f'sound must be one of {", ".join(SOUNDS)}, not {settings["sound"]!r}')
    settings["engine"] = str(settings["engine"]).strip().lower()
    if settings["engine"] in ("whisper", "fasterwhisper", "faster_whisper"):
        settings["engine"] = "faster-whisper"
    settings["model"] = str(settings["model"]).strip().lower()
    if settings["device"] not in ("auto", "cpu", "cuda"):
        sys.exit(f'device must be "auto", "cpu" or "cuda", not {settings["device"]!r}')
    for key in ("hidden_words", "own_words"):
        if isinstance(settings[key], str):
            settings[key] = [w.strip() for w in settings[key].split(",") if w.strip()]
    settings["theme"] = "dark"  # dark look only
    settings["sound"] = "soft"  # the soft start/stop sound is always on (no setting)
    settings["handsfree_hotkey"] = str(settings["handsfree_hotkey"] or "").strip().lower()
    if settings["output"] not in ("auto", "type", "popup"):
        sys.exit(f'output must be "auto", "type" or "popup", not {settings["output"]!r}')
    return settings, args, path


# --------------------------------------------------------------------------- saving
def _toml_value(value) -> str:
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_toml_value(v) for v in value) + "]"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def save_values(path: Path, values: dict) -> None:
    """Change settings in config.toml, keeping its comments and layout. Missing keys are added."""
    import re
    import shutil

    if not path.exists():
        example = Path(__file__).resolve().parent.parent / "config.example.toml"
        if example.exists():
            shutil.copy(example, path)
        else:
            path.write_text("", encoding="utf-8")
    with path.open(encoding="utf-8", newline="") as fh:
        raw = fh.read()
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines()
    done = set()
    for i, line in enumerate(lines):
        m = re.match(r'^(\s*)([A-Za-z_]+)(\s*=\s*)(\[[^\]]*\]|"(?:[^"\\]|\\.)*"|\'[^\']*\'|[^#\s]+)(.*)$', line)
        if m and m.group(2) in values and m.group(2) not in done:
            key = m.group(2)
            lines[i] = f"{m.group(1)}{key}{m.group(3)}{_toml_value(values[key])}{m.group(5)}"
            done.add(key)
    extra = [k for k in values if k not in done]
    if extra:
        lines.append("")
        lines.append("# Set from the Settings window")
        lines += [f"{k} = {_toml_value(values[k])}" for k in extra]
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(newline.join(lines) + newline)
