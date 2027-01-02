"""Main loop: hotkey -> record -> transcribe -> clean up -> type at the cursor or show the popup."""
from __future__ import annotations

import io
import os
import queue
import shutil
import sys
import threading
import time
from pathlib import Path

from dictate.config import load_settings

APP_DIR = Path(__file__).resolve().parent.parent
_has_console = sys.stdout is not None


# --------------------------------------------------------------------------- console output
class _Tee:
    """Writes to the console if there is one. Dictate keeps no log file: run dictate.bat to
    see what it does in a CMD window."""

    def __init__(self, console, logfile):
        self.console, self.logfile = console, logfile

    def write(self, text):
        for out in (self.console, self.logfile):
            if out is not None:
                try:
                    out.write(text)
                    out.flush()
                except Exception:
                    pass
        return len(text)

    def flush(self):
        pass


def _setup_log() -> None:
    sys.stdout = _Tee(sys.__stdout__, None)
    sys.stderr = _Tee(sys.__stderr__, None)
    _no_quick_edit()


def _no_quick_edit() -> None:
    """When Dictate runs in a CMD window (dictate.bat), a click in that window starts selecting
    text, and Windows then pauses every write to it. Any thread that prints would stop, the
    windows would stop responding, until a key is pressed. So turn that selecting off."""
    if sys.platform != "win32" or not _has_console:
        return
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)  # STD_INPUT_HANDLE
        mode = wintypes.DWORD()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            ENABLE_QUICK_EDIT_MODE, ENABLE_EXTENDED_FLAGS = 0x0040, 0x0080
            kernel32.SetConsoleMode(handle, (mode.value & ~ENABLE_QUICK_EDIT_MODE) | ENABLE_EXTENDED_FLAGS)
    except Exception:
        pass


def _message_box(text: str) -> None:
    """With no CMD window, errors would be invisible, so show them in a box."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, "Dictate", 0x10)


SETTINGS_EVENT = "Local\\dictate-open-settings"


def _single_instance(wait: bool) -> bool:
    """Only one copy may listen for the hotkey. Returns False if another copy is running."""
    if sys.platform != "win32":
        return True
    import ctypes

    kernel32 = ctypes.windll.kernel32
    deadline = time.time() + (10 if wait else 0)
    while True:
        handle = kernel32.CreateMutexW(None, False, "Local\\dictate-voice-typing")
        if kernel32.GetLastError() != 183:  # ERROR_ALREADY_EXISTS
            globals()["_mutex"] = handle  # keep it alive until we exit
            return True
        kernel32.CloseHandle(handle)
        if time.time() > deadline:
            return False
        time.sleep(0.5)


def _ask_running_copy_for_settings() -> bool:
    """Starting Dictate while it already runs opens the running copy's Settings window."""
    if sys.platform != "win32":
        return False
    import ctypes

    kernel32 = ctypes.windll.kernel32
    kernel32.OpenEventW.restype = ctypes.c_void_p
    handle = kernel32.OpenEventW(0x0002, False, SETTINGS_EVENT)  # EVENT_MODIFY_STATE
    if not handle:
        return False
    kernel32.SetEvent(ctypes.c_void_p(handle))
    kernel32.CloseHandle(ctypes.c_void_p(handle))
    return True


QUIT_EVENT = "Local\\dictate-quit"


def _quit_running_copy() -> bool:
    """For install.bat and uninstall.bat: ask a running Dictate to quit, and wait (up to 10 s)."""
    if sys.platform != "win32":
        return False
    import ctypes

    kernel32 = ctypes.windll.kernel32
    kernel32.OpenEventW.restype = ctypes.c_void_p
    handle = kernel32.OpenEventW(0x0002, False, QUIT_EVENT)
    if not handle:
        return False
    kernel32.SetEvent(ctypes.c_void_p(handle))
    kernel32.CloseHandle(ctypes.c_void_p(handle))
    deadline = time.time() + 10
    while time.time() < deadline:  # gone once its single-instance mutex is free
        kernel32.OpenMutexW.restype = ctypes.c_void_p
        m = kernel32.OpenMutexW(0x00100000, False, "Local\\dictate-voice-typing")  # SYNCHRONIZE
        if not m:
            break
        kernel32.CloseHandle(ctypes.c_void_p(m))
        time.sleep(0.3)
    time.sleep(0.5)  # let its files close
    return True


def _listen_for_settings_requests(callback, name: str = SETTINGS_EVENT) -> None:
    if sys.platform != "win32":
        return
    import ctypes

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateEventW.restype = ctypes.c_void_p
    handle = kernel32.CreateEventW(None, False, False, name)  # auto-reset
    if not handle:
        return

    def wait():
        while True:
            if kernel32.WaitForSingleObject(ctypes.c_void_p(handle), 0xFFFFFFFF) == 0:
                callback()

    threading.Thread(target=wait, daemon=True).start()


def friendly_error(exc: BaseException) -> str:
    """A plain-English message for errors that stop Dictate from starting."""
    t = f"{type(exc).__name__}: {exc}".lower()
    if ("localentrynotfound" in t or "offline" in t or "connection" in t or "max retries" in t
            or "getaddrinfo" in t or "timed out" in t):
        msg = ("The speech model isn't downloaded yet, and Dictate couldn't reach the internet to get it.\n\n"
               "Connect to the internet once (turn the VPN off if it blocks downloads) and start Dictate again. "
               "After that it works offline.")
    elif "no space" in t or "errno 28" in t:
        msg = "Your disk is full. Free up about 1 GB and start Dictate again."
    elif "out of memory" in t or "memoryerror" in t or "bad_alloc" in t:
        msg = ("There isn't enough memory for this speech model. Open config.toml and set  model = \"base\"  "
               "(smaller and faster), then start Dictate again.")
    elif "cuda" in t or "cublas" in t or "cudnn" in t:
        msg = ("Your graphics card couldn't be used for speech. Open config.toml and set  device = \"cpu\",  "
               "then start Dictate again.")
    elif "no module named" in t or "dll load failed" in t:
        msg = "Part of Dictate is missing or damaged. Double-click install.bat again to repair it."
    elif "unknown key" in t or "hotkey" in t:
        msg = f"The shortcut in config.toml isn't valid ({exc}). Fix it there, or delete the hotkey line."
    else:
        msg = f"Dictate stopped because of an error:\n\n{exc}"
    return f"{msg}\n\nTo see the details, double-click dictate.bat in the Dictate folder."


def short_mic_error(exc: BaseException) -> str:
    """A few words for the pill."""
    t = str(exc).lower()
    if "access" in t or "denied" in t or "unanticipated host error" in t:
        return "Microphone access is turned off"
    if "unavailable" in t or "busy" in t or "-9985" in t:
        return "Microphone is in use by another app"
    return "No microphone detected"


# --------------------------------------------------------------------------- one-shot commands
def _cmd_list_mics(all_apis: bool):
    from dictate.recorder import default_microphone, list_microphones

    default_in = default_microphone()
    for idx, name in list_microphones(all_apis=all_apis):
        mark = "  <- Windows default now" if idx == default_in else ""
        print(f"{idx:3d}  {name}{mark}")
    print('\nWith microphone = "auto" (the default) the tool follows the Windows default.')
    print("To pin one mic instead:  dictate.bat --microphone <number or part of the name>")


def _cmd_list_engines(current: str):
    from dictate.engines import ENGINES, installed

    for name, (_mod, _cls, package, about) in ENGINES.items():
        state = "installed" if installed(name) else f"not installed (pip install {package})"
        mark = "  <- in use" if name == current else ""
        print(f"{name:15s} {state}{mark}\n{'':15s} {about}")


def _cmd_setup_ai(settings: dict):
    """For install.bat: make sure Ollama runs and the AI model is downloaded, retrying on errors.
    Exits with 1 only if it still can't, so install.bat can offer to try again."""
    from dictate import models
    from dictate.smart import AICleanup, find_ollama

    ai = AICleanup(settings)
    ai.quiet = True
    if find_ollama() is None:
        print("      Ollama isn't installed.")
        raise SystemExit(1)
    if not ai.wait_until_running(60):
        print("      Ollama didn't start.")
        raise SystemExit(1)
    if ai.status(fresh=True) == "ready":
        print("      Already downloaded.")
        return
    print("      This can take a while. Keep this window open.")
    for attempt in range(1, 6):
        start = time.time()

        def show():
            p = ai.pull
            if p["total"]:
                frac = min(1.0, p["done"] / p["total"])
                bar = "#" * int(frac * 20) + "-" * (20 - int(frac * 20))
                gb = lambda b: f"{b / 1024 ** 3:.1f}"  # noqa: E731
                line = f"  Downloading [{bar}] {int(frac * 100):3d}%  {gb(p['done'])} of {gb(p['total'])} GB"
                took = time.time() - start
                if took > 3 and p["done"]:
                    line += f"  {p['done'] / 1024 ** 2 / took:.1f} MB/s"
                models._console_line(line)
        ai.download_model(show)
        if ai.status(fresh=True) == "ready":
            models._console_line(f"  Downloading [{'#' * 20}] 100%  done")
            print()
            return
        print()
        if attempt < 5:
            print(f"      The download stopped ({ai.pull['error'] or 'no reason given'}). Trying again in 10 s...")
            time.sleep(10)
            ai.wait_until_running(30)
    print(f"      The download stopped ({ai.pull['error'] or 'no reason given'}).")
    raise SystemExit(1)


def _config_file_for_editing() -> Path:
    path = APP_DIR / "config.toml"
    if not path.exists() and (APP_DIR / "config.example.toml").exists():
        shutil.copy(APP_DIR / "config.example.toml", path)
    return path


SETTINGS_VERSION = 9


def _upgrade_config(settings: dict, cfg_path, args) -> None:
    """One-time changes to an older config.toml.
    Older configs: the language is detected automatically, the speech model and device go back
    to "auto", and AI clean-up uses its standard model."""
    if not cfg_path:
        return
    version = int(settings.get("settings_version") or 0)
    if version >= SETTINGS_VERSION:
        return
    from dictate.config import save_values

    values = {"settings_version": SETTINGS_VERSION}
    if version < 5 and args.language is None and settings["engine"] != "moonshine":
        values["language"] = settings["language"] = "auto"
    if version < 6:
        if args.device is None:
            values["device"] = settings["device"] = "cpu"
        if args.compute_type is None:
            values["compute_type"] = settings["compute_type"] = "auto"
    if version < 8:
        if args.model is None:
            values["model"] = settings["model"] = "auto"
        if args.device is None:
            values["device"] = settings["device"] = "auto"
    if version < 9 and str(settings.get("smart_model", "")).startswith("qwen2.5"):
        values["smart_model"] = settings["smart_model"] = "gemma4:e4b"  # AI clean-up uses one model
    try:
        save_values(Path(cfg_path), values)
    except Exception as exc:
        print(f"Couldn't update config.toml ({exc}).")


def _cmd_scan(settings: dict):
    from dictate import models

    print("Checking this PC...")
    best, pc = models.rescan(settings["model_dir"])
    print(f"  Memory:     {pc.ram_gb:.0f} GB")
    print(f"  Processor:  {pc.cpu or 'unknown'} ({pc.cores} threads)")
    print(f"  Graphics:   {pc.gpu or 'none found'}"
          f"{' (NVIDIA: speech can run on it)' if pc.nvidia else ''}")
    print(f"  Free disk:  {pc.free_disk_gb:.0f} GB")
    m = models.info(models.resolve(settings["model"], settings["model_dir"]))
    print(f"\nSpeech model: {m.title} ({m.key}, {models.size_text(m.size_mb)})")


def _cmd_list_models(settings: dict):
    from dictate import models

    current = models.resolve(settings["model"], settings["model_dir"])
    rec = models.DEFAULT
    for m in models.MODELS:
        on_disk = (f"downloaded, {models.size_text(models.size_on_disk_mb(m.key, settings['model_dir']))}"
                   if models.installed(m.key, settings["model_dir"]) else f"not downloaded ({models.size_text(m.size_mb)})")
        tags = (["in use"] if m.key == current else []) + (["default"] if m.key == rec else [])
        print(f"{m.key:15s} {m.title:14s} {on_disk}{'   <- ' + ', '.join(tags) if tags else ''}")
    print(f"\nFolder: {models.cache_root(settings['model_dir'])}")


def _cmd_delete_model(settings: dict, name: str):
    from dictate import models

    key = models.ALIASES.get(name, name)
    if not models.repo_dir(key, settings["model_dir"]).exists():
        print(f"'{key}' is not downloaded.")
        return
    if key == models.resolve(settings["model"], settings["model_dir"]):
        print(f"'{key}' is the model in use. Pick another one in Settings first.")
        return
    mb = models.size_on_disk_mb(key, settings["model_dir"])
    models.delete(key, settings["model_dir"])
    print(f"Deleted '{key}' ({models.size_text(mb)} freed).")


def _read_audio_file(path: str):
    """16 kHz mono float32 audio from a file. Uses faster-whisper's decoder if present (any format),
    otherwise reads a WAV file with Moonshine's helper."""
    import numpy as np

    try:
        from faster_whisper import decode_audio

        return decode_audio(path, sampling_rate=16000)
    except ImportError:
        pass
    from moonshine_voice import load_wav_file

    data, rate = load_wav_file(path)
    audio = np.asarray(data, dtype=np.float32)
    if rate != 16000:
        from dictate.recorder import resample

        audio = resample(audio, rate)
    return audio


# --------------------------------------------------------------------------- main
def main(argv=None):
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # a harmless warning on Windows
    _setup_log()
    try:
        _main(argv)
    except SystemExit as exc:
        if exc.code not in (None, 0) and not isinstance(exc.code, int) and not _has_console:
            _message_box(str(exc.code))
        raise
    except Exception as exc:
        import traceback

        traceback.print_exc()
        if not _has_console:
            _message_box(friendly_error(exc))
        else:
            print("\n" + friendly_error(exc))
        raise SystemExit(1)


def _main(argv=None):
    settings, args, cfg_path = load_settings(argv)

    if args.show_config:
        print(f"Config file: {cfg_path or 'none (using defaults and flags)'}")
        for k, v in settings.items():
            print(f"  {k} = {v!r}")
        return
    if args.list_mics:
        _cmd_list_mics(args.all)
        return
    if args.scan:
        _cmd_scan(settings)
        return
    if args.list_models:
        _cmd_list_models(settings)
        return
    if args.delete_model:
        _cmd_delete_model(settings, args.delete_model)
        return
    if args.list_engines:
        _cmd_list_engines(settings["engine"])
        return
    if args.quit:
        print("Closed Dictate." if _quit_running_copy() else "Dictate isn't running.")
        return
    if args.uninstall:
        from dictate import startup

        _quit_running_copy()
        startup.uninstall(settings["model_dir"], settings.get("smart_model") or "gemma4:e4b")
        return
    if args.install_shortcuts or args.remove_shortcuts or args.startup:
        from dictate import startup

        if args.install_shortcuts:
            startup.install_shortcuts()
        if args.remove_shortcuts:
            startup.remove_shortcuts()
        if args.startup:
            startup.set_startup(args.startup == "on")
        return
    if args.setup_smart:
        _cmd_setup_ai(settings)
        return

    from dictate.engines import create_engine

    _upgrade_config(settings, cfg_path, args)  # before --download-model, so install.bat gets the new default

    if args.download_model or args.file:
        if args.download_model and settings["engine"] == "faster-whisper":
            from dictate import models

            name = models.resolve(settings["model"], settings["model_dir"])
            if models.info(name):
                if models.installed(name, settings["model_dir"]):
                    print("      Already downloaded.")
                else:
                    print("      This can take a few minutes. Keep this window open.")
                    try:
                        models.download_in_console(name, settings["model_dir"])
                    except Exception as exc:  # install.bat explains what to do next
                        print(f"      The download stopped ({str(exc).splitlines()[0][:160] if str(exc) else type(exc).__name__}).")
                        raise SystemExit(1)
        if args.download_model:  # load it once to check it works, without the engine's own messages
            import contextlib

            with contextlib.redirect_stdout(io.StringIO()):
                transcriber = create_engine(settings)
        else:
            transcriber = create_engine(settings)
        if args.download_model:
            print("      Done. Dictate works offline from now on.")
        else:
            print(transcriber.transcribe(_read_audio_file(args.file)))
        return

    if not _single_instance(args.wait_for_old):
        if _ask_running_copy_for_settings():
            print("Dictate is already running: its Settings window is opening.")
            return
        raise SystemExit("Dictate is already running. Look for its icon near the clock.")

    run(settings, lambda: create_engine(settings), cfg_path, open_settings=args.settings)


def run(settings: dict, make_transcriber, cfg_path, open_settings: bool = False) -> None:
    from dictate.ui import theme

    theme.set_app_id()      # the taskbar shows Dictate's logo, not Python's
    theme.make_dpi_aware()  # before the first window, so text is sharp at 125 % / 150 % scaling
    import tkinter as tk

    from dictate.cleanup import apply_own_words, clean_text, hide_words
    from dictate.numbers import format_numbers
    from dictate.spoken import drop_noise, fit_to_context, format_spoken
    from dictate.gestures import Gestures
    from dictate.hotkey import HotkeyListener, parse_hotkey
    from dictate.output import field_info, paste_text, text_field_focused
    from dictate.recorder import Recorder, resolve_microphone
    from dictate.sounds import Sounds

    root = tk.Tk()
    root.withdraw()
    try:
        from dictate.ui.glyph import ensure_icon_file

        ensure_icon_file()
        theme.set_window_icon(root)
    except Exception as exc:
        print(f"[icon] {exc}")
    ui_jobs: queue.Queue = queue.Queue()      # things to do on the Tk main thread
    control: queue.Queue = queue.Queue()      # start/stop requests, handled off the keyboard thread
    audio_jobs: queue.Queue = queue.Queue()   # recordings waiting to be turned into text

    def ui(fn, *a, **kw):
        ui_jobs.put(lambda: fn(*a, **kw))

    from dictate.media import MediaQuieter

    media = MediaQuieter(settings.get("pause_media", True))
    state = {"paused": False, "started": 0.0, "last_mic": None, "view": "hidden", "busy": 0,
             "sounds": Sounds(settings["sound"], settings["sound_volume"]), "sink": None,
             "transcriber": None, "windows": {}, "watch": None}
    ready = threading.Event()

    # --- on-screen pill, copy popup and tray icon ---
    indicator = None
    recorder_ref: dict = {}
    if settings["indicator"]:
        try:
            from dictate.indicator import Indicator

            indicator = Indicator(root, lambda: recorder_ref["r"].level if "r" in recorder_ref else 0.0,
                                  settings["indicator_position"], settings["theme"], settings["pill_effects"],
                                  on_button=lambda name: control.put({"confirm": "finish", "cancel": "discard"}[name]))
        except Exception as exc:
            print(f"[indicator] not shown ({exc})")
    toast = None
    try:
        from dictate.popup import Toast

        toast = Toast(root, settings["theme"])
    except Exception as exc:
        print(f"[popup] using the plain popup ({exc})")

    def view(kind: str, text: str = "", seconds: float = 0):
        """listening | handsfree | writing | notice | note | error | fade | cancel | hidden"""
        state["view"] = kind if kind in ("listening", "handsfree", "writing") else "hidden"
        if indicator is not None:
            ui(indicator.show, kind, text, seconds)

    def brief_label(text: str):
        """Show text on the pill for a moment while it keeps listening."""
        if indicator is not None:
            ui(indicator.flash, text, 2.2)

    tray = None

    def tray_state(s: str):
        if tray is not None:
            tray.set_state(s)

    def show_text_popup(text: str):
        if toast is not None:
            toast.show(text, settings["popup_seconds"])
        else:
            root.clipboard_clear()
            root.clipboard_append(text)

    # --- recorder ---
    def on_mic_event(kind: str, name: str):
        if kind == "mic":
            if state["last_mic"] not in (None, name):
                brief_label(f"Microphone: {name}")
            state["last_mic"] = name
        elif kind == "dead":
            brief_label("No sound from this microphone. Trying others…")
        elif kind == "switched":
            state["last_mic"] = name
            brief_label(f"Switched to {name}")

    recorder = Recorder(settings["microphone"], settings["mic_fallback"], on_mic_event)
    recorder_ref["r"] = recorder
    mic_text = "follows the Windows default" if recorder.auto else f"fixed: {settings['microphone']}"
    print(f"[mic] {mic_text}")

    # --- what the gestures do ---
    engine_lock = threading.Lock()   # one transcription at a time (live parts and final text)
    session: dict = {"live": None, "id": 0, "gen": 0}  # gen changes when the PC sleeps or locks

    def notify(event: str, *args):
        """Tell the welcome tutorial what is happening (start, lock, writing, nothing, text)."""
        watch = state["watch"]
        if watch is not None:
            ui(watch, event, *args)

    def transcribe(audio, prompt: str = "") -> str:
        try:
            return state["transcriber"].transcribe(audio, prompt=prompt)
        except TypeError:  # an engine without prompt support
            return state["transcriber"].transcribe(audio)

    def do_start():
        if recorder.recording:
            return
        try:
            recorder.start()
        except Exception as exc:
            print(f"[mic] Could not open the microphone: {exc}")
            view("notice", short_mic_error(exc))
            notify("problem", short_mic_error(exc))
            gestures.reset()
            return
        state["started"] = time.time()
        state["target_hwnd"] = theme.foreground_window()  # where the text should go
        try:
            from dictate.appkind import kind_of, window_app

            exe, title = window_app(state["target_hwnd"])
            state["app_exe"], state["app_kind"] = exe, kind_of(exe, title)  # chat, email... for the AI's tone
        except Exception:
            state["app_exe"], state["app_kind"] = "", ""
        session["id"] += 1
        my_id = session["id"]
        state["sounds"].play("start")
        if toast is not None:
            ui(toast.dismiss_if_idle)
        view("listening")
        session["live"] = None
        if settings.get("live_transcribe", True) and ready.is_set():
            from dictate.live import LiveSession

            session["live"] = LiveSession(recorder, transcribe, engine_lock)

        def quiet_if_still_recording():
            # Wait a moment, so a quick accidental tap doesn't pause your music.
            def still():
                return recorder.recording and session["id"] == my_id
            if still():
                media.quiet(still)
        threading.Timer(0.35, quiet_if_still_recording).start()
        tray_state("recording")
        notify("start")
        print("[rec] Listening...")

    def end_recording() -> object:
        audio = recorder.stop()
        media.restore()
        live, session["live"] = session["live"], None
        return audio, live

    def do_stop():
        if not recorder.recording:
            return
        if not recorder.speech_heard:  # nothing was said: fade away, type nothing (no timers)
            state["sounds"].play("stop")
            drop_recording("Nothing was said; nothing typed", "no_speech")
            return
        audio, live = end_recording()
        state["sounds"].play("stop")
        print(f"[rec] Stopped after {time.time() - state['started']:.1f}s, writing...")
        view("writing")
        notify("writing")
        tray_state("busy")
        state["busy"] += 1
        audio_jobs.put((audio, live, session["gen"], state.get("app_kind", ""), state.get("app_exe", "")))

    def drop_recording(why: str, pill: str):
        if not recorder.recording:
            return
        _audio, live = end_recording()
        if live is not None:
            live.abandon()
        gestures.abandon()
        notify("nothing")
        print(f"[rec] {why}")
        if pill == "no_speech":
            if indicator is not None:
                ui(indicator.no_speech)
            state["view"] = "hidden"
        else:
            view(pill)
        tray_state("ready" if state["busy"] <= 0 else "busy")

    def do_cancel():
        if recorder.recording:
            drop_recording("Short tap ignored (hold to talk, or double-tap for hands-free)", "hidden")
        else:
            media.restore()
            view("hidden")

    def do_lock():
        state["sounds"].play("lock")
        view("handsfree")
        notify("lock")
        print("[rec] Hands-free: tap the hotkey or click the tick to finish, click the cross to cancel")

    def do_finish():  # the tick on the hands-free pill
        if recorder.recording:
            gestures.abandon()
            do_stop()

    def do_discard():  # the cross on the hands-free pill
        if recorder.recording:
            state["sounds"].play("stop")
            drop_recording("Cancelled from the pill", "cancel")

    def do_toggle_from_tray():
        if recorder.recording:
            gestures.reset()
            do_stop()
        else:
            do_start()
            if recorder.recording:
                gestures.external_start()
                view("handsfree")

    def do_away():
        """The PC is going to sleep, locking, or its lid closed: throw away what was being said,
        and any text still being written. Nothing is typed and nothing pops up."""
        session["gen"] += 1
        if recorder.recording:
            _audio, live = end_recording()
            if live is not None:
                live.abandon()
            notify("nothing")
        gestures.reset()
        listener.clear_keys()
        media.restore()
        view("hidden")
        tray_state("paused" if state["paused"] else "ready")

    def do_back():
        """Back from sleep or lock: forget held keys, look for the microphone again, start fresh."""
        session["gen"] += 1
        gestures.reset()
        listener.clear_keys()
        recorder._known, recorder._newest = None, None
        try:
            from dictate.recorder import refresh_devices

            refresh_devices()
        except Exception as exc:
            print(f"[mic] {exc}")
        view("hidden")
        tray_state("paused" if state["paused"] else "ready")

    actions = {"start": do_start, "stop": do_stop, "cancel": do_cancel, "lock": do_lock,
               "toggle": do_toggle_from_tray, "finish": do_finish, "discard": do_discard,
               "away": do_away, "back": do_back}

    def control_loop():
        while True:
            name = control.get()
            try:
                actions[name]()
            except Exception as exc:
                print(f"[error] {exc}")

    gestures = Gestures(settings["mode"],
                        start=lambda: control.put("start"), stop=lambda: control.put("stop"),
                        cancel=lambda: control.put("cancel"), on_locked=lambda: control.put("lock"))
    listener = HotkeyListener(parse_hotkey(settings["hotkey"]), gestures.press, gestures.release)

    def handsfree_combo(text: str):
        """The optional hands-free shortcut, or None. In hold/toggle mode a shortcut that
        contains the main keys would fight with them, so it is left off there."""
        if not text:
            return None
        try:
            combo = parse_hotkey(text)
        except ValueError as exc:
            print(f"[hotkey] hands-free shortcut ignored: {exc}")
            return None
        if combo == listener.combo or (settings["mode"] != "smart" and listener.combo <= combo):
            return None
        return combo

    listener.set_extra(handsfree_combo(settings["handsfree_hotkey"]), gestures.handsfree_key)

    def key_seen(name: str, down: bool):
        """The welcome tutorial shows each key of the shortcut going down and up, live."""
        if state["watch"] is not None and name in listener.combo:
            notify("key", name, down)

    listener.on_key = key_seen

    # --- turning audio into text ---
    from dictate.smart import AICleanup

    ai = AICleanup(settings)

    def check_ai():  # starts Ollama if needed and loads the model, so the first dictation is quicker
        status = ai.status(fresh=True)
        if status != "ready":
            print("[ai] AI clean-up is waiting: " + ("Ollama isn't running yet" if status == "no_ollama"
                                                     else "the AI model isn't downloaded (run install.bat again)"))
    threading.Thread(target=check_ai, daemon=True).start()

    def deliver(text: str, replace: bool = False, space: bool = True, secret: bool = False, exe: str = ""):
        """Type the text at the cursor, or show the copy popup. replace: Command Mode's new text
        goes over the selection (it is still selected), with no space after it.
        space: add a space after the text. secret: a password box (never kept on the clipboard)."""
        if state["watch"] is not None:  # the welcome tutorial shows your words in its own card
            notify("text", text)
            view("fade")
            return
        sink = state["sink"]
        ours = theme.window_is_ours_foreground()
        if sink is not None and ours:
            ui(sink, text)  # e.g. the "try it" box in the welcome window
            view("fade")
            return
        if ours and not replace:
            # One of Dictate's own windows is in front (the welcome's last screen, Settings):
            # there's nowhere to type, and Windows' text-box check on our own window could
            # wait on this program's window thread, so show the copy popup instead.
            view("fade")
            ui(show_text_popup, text)
            return
        # Clicking the pill's tick never should take the focus, but if Windows gave it to the
        # pill anyway, hand it back to the app you were dictating into.
        pill_hwnd = getattr(getattr(indicator, "surface", None), "hwnd", None)
        if pill_hwnd and theme.foreground_window() == pill_hwnd and state.get("target_hwnd"):
            theme.activate_window(state["target_hwnd"])
            time.sleep(0.08)
        # Wait (up to 2 s) for the hotkey keys to be let go, so Ctrl/Win don't mix into the paste.
        deadline = time.time() + 2
        while listener.keys_held() and time.time() < deadline:
            time.sleep(0.05)
        target = settings["output"]
        if target == "auto" or replace:
            from dictate.appkind import always_typable

            # Terminals and code editors (CMD, Cursor, VS Code...) often don't tell Windows where the
            # cursor is, but they always take typing.
            target = "type" if replace or always_typable(exe) or text_field_focused() else "popup"
        if target == "type":
            paste_text(text if replace or not space else text + " ", settings["keep_on_clipboard"] and not secret)
            if not recorder.recording:
                view("fade")
        else:
            if not recorder.recording:
                view("fade")
            ui(show_text_popup, text)

    def read_field(app_exe: str = "") -> dict:
        """The text box you are dictating into: a password box? the text around the cursor?"""
        none = {"password": False, "before": None, "after": None}
        from dictate.appkind import is_terminal

        if is_terminal(app_exe):
            return none  # a terminal's screen text isn't a sentence to fit into
        if state["watch"] is not None or state["sink"] is not None or settings["output"] == "popup" \
                or theme.window_is_ours_foreground():
            return none
        target = state.get("target_hwnd")
        if target and theme.foreground_window() not in (target, None):
            return none
        try:
            return field_info()
        except Exception as exc:
            print(f"[focus] {exc}")
            return none

    def find_selection(app_kind: str, app_exe: str) -> str:
        """Command Mode: the text selected in the app you dictated into, or "" (then you're dictating)."""
        if state["watch"] is not None or settings["output"] == "popup" or theme.window_is_ours_foreground():
            return ""
        deadline = time.time() + 2  # Ctrl/Win must be up before anything is copied
        while listener.keys_held() and time.time() < deadline:
            time.sleep(0.05)
        target = state.get("target_hwnd")
        pill_hwnd = getattr(getattr(indicator, "surface", None), "hwnd", None)
        if pill_hwnd and target and theme.foreground_window() == pill_hwnd:
            theme.activate_window(target)  # the pill's tick was clicked: back to your app first
            time.sleep(0.08)
        if target and theme.foreground_window() not in (target, None):
            return ""
        from dictate.appkind import always_typable, is_terminal

        if is_terminal(app_exe):
            return ""  # no Command Mode in a terminal: what you say is typed as a command
        if not always_typable(app_exe) and not text_field_focused():
            return ""
        try:
            from dictate.output import selected_text

            return selected_text(app_kind, app_exe)
        except Exception as exc:
            print(f"[command] couldn't read the selection ({exc})")
            return ""

    def run_command(selection: str, instruction: str, gen: int, t0: float, speech_s: float):
        """Command Mode: change the selected text the way you said ("make this formal")."""
        from dictate.smart import MAX_SELECTION_WORDS

        if len(selection.split()) > MAX_SELECTION_WORDS:
            view("error", "That's a lot of text. Select a shorter part and try again.", 3.5)
            return
        if ai.status() != "ready":
            view("error", "The AI isn't ready yet. Please try again in a moment.", 3.5)
            return
        print(f"[command] \"{instruction}\" on {len(selection.split())} selected words")
        new = ai.command(selection, instruction)
        if gen != session["gen"]:
            print("[command] discarded (the PC slept or locked)")
            return
        if new is None:
            view("error", "Couldn't change the selected text. Please try again.", 3.5)
            return
        new = hide_words(new, settings.get("hidden_words"), settings.get("hide_curse_words", True))
        print(f"[command] speech {speech_s:.1f}s, AI {ai.last_seconds:.1f}s, "
              f"{time.time() - t0:.1f}s in all")
        deliver(new, replace=True)

    def worker():
        ready.wait()
        while True:
            audio, live, gen, app_kind, app_exe = audio_jobs.get()
            try:
                t0 = time.time()
                if live is not None:
                    text = live.finish(audio)
                else:
                    with engine_lock:
                        text = transcribe(audio)
                speech_s = time.time() - t0
                text = raw = drop_noise(text)   # a cough or "mm-hmm" on its own types nothing
                if settings["cleanup"]:
                    text = clean_text(text, code=app_kind == "code")
                selection = find_selection(app_kind, app_exe) if text and gen == session["gen"] else ""
                if selection:
                    run_command(selection, text, gen, t0, speech_s)
                    if not recorder.recording and state["view"] == "writing":
                        view("fade")
                    continue
                field = read_field(app_exe) if text and gen == session["gen"] else {"password": False, "before": None,
                                                                                "after": None}
                secret = field["password"]
                if text and secret:
                    # a password box: what you said, with no capital letter or full stop added
                    text = format_spoken(format_numbers(raw.strip()), "code")
                elif text:
                    text = format_numbers(text)   # spoken numbers -> 25, 5:30 PM, ₹500, 1234567890
                    text = format_spoken(text, app_kind)  # emails, links, "comma", "new line", AI, SAMPLE ...
                ai_s = 0.0
                # (The welcome tutorial only shows your words, so it doesn't wait for the AI.
                # A password box gets exactly what you said: the AI never sees it.)
                if text and gen == session["gen"] and state["watch"] is None and not secret:
                    ai.last_seconds = 0.0
                    text = ai.fix(text, app_kind, settings.get("own_words"))
                    ai_s = ai.last_seconds
                if text and not secret:
                    text = apply_own_words(text, settings.get("own_words"))
                    text = hide_words(text, settings.get("hidden_words"), settings.get("hide_curse_words", True))
                space = True
                if text:
                    from dictate.appkind import is_terminal

                    if is_terminal(app_exe):  # a line break would run the command before you check it
                        text = " ".join(t.strip() for t in text.splitlines() if t.strip())
                    text, space = fit_to_context(text, field["before"], field["after"], app_kind, secret)
                if gen != session["gen"]:  # the PC slept or locked meanwhile: type nothing
                    print("[text] discarded (the PC slept or locked)")
                    continue
                if not text:
                    print("[text] (nothing heard)")
                    notify("nothing")
                    if not recorder.recording:
                        view("fade")
                    continue
                shown = "(password box: not shown)" if secret else text
                print(f"[text] speech {speech_s:.1f}s, AI {ai_s:.1f}s, {time.time() - t0:.1f}s in all: {shown}")
                deliver(text, space=space, secret=secret, exe=app_exe)
            except Exception:
                import traceback

                traceback.print_exc()
                notify("nothing")
                if not recorder.recording:
                    view("error", "Couldn't turn your speech into text. Please try again.", 3.5)
            finally:
                state["busy"] -= 1
                if not recorder.recording:
                    tray_state("ready" if state["busy"] <= 0 else "busy")

    # --- settings, welcome and the tray menu ---
    def quit_app():
        ui(root.quit)

    def open_file(path: Path):
        try:
            os.startfile(str(path))  # type: ignore[attr-defined]
        except Exception as exc:
            print(f"[tray] Could not open {path} ({exc})")

    def restart():
        from dictate import startup

        view("note", "Restarting Dictate…", 3)
        startup.relaunch()
        root.after(400, root.quit)

    def apply_live(changes: dict):
        if "hotkey" in changes:
            listener.set_combo(parse_hotkey(changes["hotkey"]))
            gestures.reset()
            if tray is not None:
                tray.set_hotkey(changes["hotkey"])
            print(f"[settings] shortcut is now {changes['hotkey']}")
        if "hotkey" in changes or "handsfree_hotkey" in changes or "mode" in changes:
            if "mode" in changes:
                settings["mode"] = changes["mode"]
            listener.set_extra(handsfree_combo(settings.get("handsfree_hotkey", "")))
        if "mode" in changes:
            gestures.mode = changes["mode"]
            gestures.reset()
        if "sound" in changes:
            state["sounds"] = Sounds(changes["sound"], settings["sound_volume"])
        if "pause_media" in changes:
            media.enabled = bool(changes["pause_media"]) and sys.platform == "win32"
        if "microphone" in changes:
            try:
                recorder.fixed = resolve_microphone(changes["microphone"])
                recorder.auto = recorder.fixed is None
                recorder._known, recorder._newest = None, None
            except BaseException as exc:
                print(f"[settings] microphone: {exc}")

    def suspend_hotkey(on: bool):
        listener.suspended = on
        if on:
            gestures.reset()

    def set_sink(fn):
        state["sink"] = fn

    def test_transcribe(audio) -> str:
        """For the microphone test in Settings: uses the model that is already loaded."""
        if not ready.is_set() or state.get("transcriber") is None:
            raise RuntimeError("The speech model is still loading.")
        with engine_lock:
            return transcribe(audio)

    from dictate.settings_window import Controller

    ctl = Controller(settings, cfg_path, apply_live, lambda: ui(restart), suspend_hotkey, set_sink,
                     lambda: open_file(ctl.cfg_path or _config_file_for_editing()),
                     lambda: ui(open_welcome), is_recording=lambda: recorder.recording,
                     mic_in_use=lambda: recorder.mic_name if recorder.recording else "",
                     transcribe=test_transcribe)


    def _open_window(kind: str, make):
        wins = state["windows"]
        if kind in wins and getattr(wins[kind], "_closing", False):
            wins.pop(kind, None)  # it is fading out: open a fresh one
        if kind in wins:
            try:
                wins[kind].win.deiconify()
                wins[kind].win.lift()
                wins[kind].win.focus_force()
                return
            except tk.TclError:
                wins.pop(kind, None)
        box: dict = {}

        def done():  # only forget this window, not a newer one of the same kind
            if wins.get(kind) is box.get("w"):
                wins.pop(kind, None)
        try:
            box["w"] = wins[kind] = make(done)
        except Exception:
            import traceback

            traceback.print_exc()
            view("error", "Couldn't open that window. Please try again.", 3)

    def model_state() -> tuple[str, float]:
        """For the welcome screen: is the speech model ready, downloading (how far) or loading?"""
        if ready.is_set():
            return ("ready", 1.0) if state.get("transcriber") is not None else ("error", 0.0)
        try:
            from dictate import models

            name = models.resolve(settings["model"], settings["model_dir"])
            if models.info(name) and not models.installed(name, settings["model_dir"]):
                return "downloading", models.download_progress(name, settings["model_dir"])
        except Exception:
            pass
        return "loading", 0.0

    ctl.model_state = model_state
    ctl.level = lambda: recorder.level
    ctl.set_watch = lambda fn: state.__setitem__("watch", fn)
    ctl.open_settings = lambda: ui(open_settings_window)

    def open_settings_window():
        from dictate.settings_window import SettingsWindow

        _open_window("settings", lambda done: SettingsWindow(root, ctl, on_close=done))

    def open_welcome():
        from dictate.welcome import WelcomeWindow

        _open_window("welcome", lambda done: WelcomeWindow(root, ctl, on_close=done))

    if settings["tray"]:
        try:
            from dictate.tray import Tray

            tray = Tray(settings["hotkey"], {
                "toggle": lambda: control.put("toggle"),
                "settings": lambda: ui(open_settings_window),
                "restart": lambda: ui(restart), "quit": quit_app,
            }, is_paused=lambda: state["paused"], is_recording=lambda: recorder.recording)
            tray.start()
        except ImportError:
            print("[tray] No tray icon: run  pip install pystray pillow  to get one.")
        except Exception as exc:
            print(f"[tray] No tray icon ({exc})")
            tray = None

    _listen_for_settings_requests(lambda: ui(open_settings_window))
    _listen_for_settings_requests(quit_app, QUIT_EVENT)  # install.bat / uninstall.bat close Dictate

    # --- load the speech model without freezing the screen ---
    def watch_download(name: str, done: threading.Event):
        from dictate import models

        m = models.info(name)
        while not done.wait(0.5):
            pct = int(models.download_progress(name, settings["model_dir"]) * 100)
            msg = f"Downloading the speech model ({models.size_text(m.size_mb)})"
            if indicator is not None:
                ui(indicator.show, "note", f"{msg}… {pct}%" if pct >= 1 else f"{msg}…")

    def load_model():
        try:
            done = threading.Event()
            if settings["engine"] == "faster-whisper":
                from dictate import models

                name = models.resolve(settings["model"], settings["model_dir"])
                if models.info(name) and not models.installed(name, settings["model_dir"]):
                    threading.Thread(target=watch_download, args=(name, done), daemon=True).start()
                    if models.downloading() is None:
                        try:
                            models.download(name, settings["model_dir"])  # with progress, then load
                        except Exception as exc:  # loading below tries again and explains the problem
                            print(f"[model] download failed: {exc}")
            try:
                state["transcriber"] = make_transcriber()
            finally:
                done.set()
        except BaseException as exc:
            import traceback

            traceback.print_exc()
            message = friendly_error(exc)

            def fail():
                if _has_console:
                    print("\n" + message)
                else:
                    _message_box(message)
                root.quit()
            ui(fail)
            return
        ready.set()
        how = {"smart": "hold it while you speak, or double-tap for hands-free",
               "toggle": "press it again to stop", "hold": "hold it while you speak"}[settings["mode"]]
        print(f"[ready] Press {settings['hotkey'].upper()}: {how}.")
        print("        Quit from the tray icon" + (", or Ctrl+C here." if _has_console else "."))
        view("note", "Dictate is ready", 2.5)
        if open_settings and not settings.get("welcome"):
            ui(open_settings_window)

    view("note", "Starting Dictate…")
    if settings.get("welcome"):  # first start: the welcome shows the model's progress while it loads
        ui(open_welcome)
    threading.Thread(target=load_model, daemon=True).start()
    threading.Thread(target=control_loop, daemon=True).start()
    threading.Thread(target=worker, daemon=True).start()
    listener.start()
    from dictate.power import PowerWatcher

    PowerWatcher(lambda why: control.put("away"), lambda why: control.put("back")).start()

    import faulthandler

    stall_report = _has_console and sys.__stderr__ is not None

    def poll():
        if stall_report:
            # if the window thread is ever stuck for 8 s, print where each thread is (CMD window only)
            try:
                faulthandler.dump_traceback_later(8, exit=False, file=sys.__stderr__)
            except Exception:
                pass
        try:
            while True:
                ui_jobs.get_nowait()()
        except queue.Empty:
            pass
        except Exception as exc:
            import traceback

            traceback.print_exc()
            print(f"[ui] {exc}")
        root.after(30, poll)

    root.after(30, poll)
    import signal

    signal.signal(signal.SIGINT, lambda *_: root.quit())  # Ctrl+C in the console quits
    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        if stall_report:
            faulthandler.cancel_dump_traceback_later()
        listener.stop()
        media.shutdown()
        if tray is not None:
            tray.stop()
        ai.unload()  # the AI model stays in memory only while Dictate runs
        print("Bye.")
