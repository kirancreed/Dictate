"""The Settings window (tray menu > Settings) and the shared microphone tester.

One page: Shortcuts, Microphone, Words, System. Every switch and list
takes effect the moment you change it and is written into config.toml (comments kept): there is
no Save button. Bigger changes open a dialog in the middle of the window.
"""
from __future__ import annotations

import math
import threading
import time
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable

from dictate.ui import kit, theme
from dictate.ui.kit import C, f
from dictate.ui.widgets import HotkeyCapture, ScrollArea, apply_ttk_style, hotkey_warning, kbd_text

MODE_HELP = {
    "smart": "Hold the keys to dictate, or double-tap them for hands-free mode.",
    "toggle": "Press the keys once to start and again to stop.",
    "hold": "Hold the keys while you speak and release them to finish.",
}
AUTO_MIC = "Automatic (recommended)"
DEFAULT_HOTKEY = "ctrl+win"
LIVE_KEYS = ("hotkey", "handsfree_hotkey", "mode", "sound", "microphone", "hide_curse_words", "hidden_words",
             "pause_media", "live_transcribe")
RESTART_KEYS = ("smart", "model")


class Controller:
    """What the windows need from the running app."""

    def __init__(self, settings: dict, cfg_path, apply_live: Callable[[dict], None],
                 restart: Callable[[], None], suspend_hotkey: Callable[[bool], None],
                 set_text_sink: Callable[[object], None], open_config: Callable[[], None],
                 show_welcome: Callable[[], None], is_recording: Callable[[], bool] = lambda: False,
                 mic_in_use: Callable[[], str] = lambda: "", transcribe=None):
        self.settings = settings
        self.cfg_path = cfg_path
        self.apply_live = apply_live
        self.restart = restart
        self.suspend_hotkey = suspend_hotkey
        self.set_text_sink = set_text_sink
        self.open_config = open_config
        self.show_welcome = show_welcome
        self.is_recording = is_recording
        self.mic_in_use = mic_in_use
        self.transcribe = transcribe  # audio -> text with the loaded model (microphone test), or None
        self.model_state: Callable[[], tuple[str, float]] | None = None  # (ready|downloading|loading|error, 0-1)
        self.open_settings: Callable[[], None] | None = None
        self.level: Callable[[], float] = lambda: 0.0  # microphone loudness (RMS) while recording
        self.set_watch: Callable[[object], None] = lambda fn: None  # welcome tutorial: (event, *args)

    def needs_restart(self, values: dict) -> bool:
        return any(k in RESTART_KEYS and v != self.settings.get(k) for k, v in values.items())

    def save(self, values: dict) -> bool:
        """Write changed values, apply what can be applied now. Returns True if a restart is needed."""
        from pathlib import Path

        from dictate.config import save_values

        changed = {k: v for k, v in values.items() if v != self.settings.get(k)}
        if not changed:
            return False
        path = Path(self.cfg_path) if self.cfg_path else Path(__file__).resolve().parent.parent / "config.toml"
        save_values(path, changed)
        self.cfg_path = path
        live = {k: v for k, v in changed.items() if k in LIVE_KEYS}
        self.settings.update(changed)
        if live:
            self.apply_live(live)
        return any(k in RESTART_KEYS for k in changed)


# --------------------------------------------------------------------------- microphone test
class MicTester:
    """Opens a microphone just to show how loud it is. Polled from the Tk thread."""

    def __init__(self):
        self.inp = None
        self.error = ""

    def start(self, choice: str) -> str:
        from dictate import recorder

        self.stop()
        try:
            recorder.refresh_devices()
            idx = recorder.resolve_microphone(None if choice in ("", "auto", AUTO_MIC) else choice)
            if idx is None:
                idx = recorder.default_microphone()
            self.inp = recorder._Input(idx)
            self.error = ""
            return recorder.device_name(idx)
        except BaseException as exc:  # resolve_microphone raises SystemExit for unknown names
            self.inp = None
            self.error = friendly_mic_error(exc)
            return ""

    def level(self) -> float:
        return self.inp.level if self.inp is not None else 0.0

    def stop(self):
        if self.inp is not None:
            try:
                self.inp.close()
            except Exception:
                pass
            self.inp = None


def friendly_mic_error(exc: BaseException) -> str:
    text = str(exc).lower()
    if "unanticipated host error" in text or "access" in text or "denied" in text:
        return ("Windows is blocking the microphone. Go to Settings > Privacy & security > Microphone "
                "and turn on access for desktop apps.")
    if "unavailable" in text or "busy" in text or "-9985" in text:
        return "Another app is using the microphone. Close it and try again."
    if "no microphone matches" in text or "invalid device" in text or "-1" in text or "querying device" in text:
        return "This microphone isn't connected. Connect it or choose another one."
    return "The microphone couldn't be opened. Check that it's connected and not muted."


def mic_choices(refresh: bool = False) -> list[str]:
    """Every microphone on the computer, newest list. refresh re-reads the devices, so a
    headset plugged in a moment ago shows up (never do that while recording)."""
    try:
        from dictate.recorder import list_microphones, refresh_devices

        if refresh:
            refresh_devices()
        names = [name for _i, name in list_microphones()]
    except Exception:
        names = []
    return [AUTO_MIC] + names


def current_mic_name() -> str:
    """The mic "Automatic" would use right now (the Windows default)."""
    try:
        from dictate.recorder import default_microphone, device_name

        return device_name(default_microphone())
    except Exception:
        return ""


def mic_value(display: str) -> str:
    return "auto" if display in ("", AUTO_MIC) else display


def mic_display(value) -> str:
    return AUTO_MIC if str(value).lower() in ("", "auto", "default") else str(value)


# --------------------------------------------------------------------------- the window
class SettingsWindow:
    """One page: Shortcuts, Microphone, Words and System, each with
    Learn more. Every change applies at once."""

    def __init__(self, root: tk.Tk, ctl: Controller, on_close: Callable[[], None] | None = None):
        self.root, self.ctl, self.on_close = root, ctl, on_close
        st = ctl.settings
        kit.pick_fonts(root)
        self.s = s = theme.ui_scale(root)
        self.pal = theme.palette("dark")
        win = self.win = tk.Toplevel(root)
        win.withdraw()
        win.title("Dictate Settings")
        win.configure(bg=C["window"])
        win.resizable(True, True)
        theme.set_window_icon(win)
        apply_ttk_style(win, self.pal)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.bind("<Escape>", lambda e: self.close() if self.modal is None else None)

        self.modal: kit.Dialog | None = None
        self.capture: HotkeyCapture | None = None

        self.scroll = ScrollArea(win, self.pal, bg=C["window"])
        self.scroll.pack(fill="both", expand=True)
        page = self.scroll.inner
        page.configure(pady=int(20 * s))
        # the content is at most 680 px wide, centred (from the design)
        self.page = tk.Frame(page, bg=C["window"])
        self.page.pack(fill="x", padx=int(32 * s))
        self.scroll.canvas.bind("<Configure>", self._centre, add="+")

        from dictate import __version__

        head = tk.Frame(self.page, bg=C["window"])
        head.pack(fill="x")
        self._logo = kit.brand_logo(s, C["window"])
        tk.Label(head, image=self._logo, bg=C["window"]).pack(side="left", padx=(0, int(12 * s)))
        tk.Label(head, text="Settings", font=f(18, semi=True), bg=C["window"], fg=C["text"]).pack(side="left")
        tk.Label(head, text=f"Version {__version__}", font=f(9), bg=C["window"], fg=C["hint"]).pack(side="right")

        # --- Shortcuts
        card = self._group("Shortcuts", self._learn_shortcuts)
        row, text = self._row(card, "Push to talk and hands-free")
        self.shortcut_line = tk.Frame(text, bg=C["card"])
        self.shortcut_line.pack(fill="x", pady=(int(3 * s), 0))
        kit.Button(row, s, "Change", command=self._open_shortcuts).pack(side="right")
        self._show_shortcuts()

        # --- Microphone
        card = self._group("Microphone", self._learn_mic)
        row, text = self._row(card, "Input device")
        self.in_use = self._sub(text)
        kit.Button(row, s, "Test", command=self._open_mic_test).pack(side="right")
        self.mic = kit.Dropdown(row, s, lambda: mic_choices(refresh=not self.ctl.is_recording()),
                                mic_display(st["microphone"]), command=lambda v: self._mic_chosen())
        self.mic.pack(side="right", padx=(0, int(8 * s)))
        self._show_in_use()

        # --- Words
        card = self._group("Words", self._learn_words)
        row, _ = self._row(card, "Mask profanity")
        self.curse = kit.Toggle(row, s, bool(st.get("hide_curse_words", True)),
                                command=lambda v: self._apply({"hide_curse_words": bool(v)}))
        self.curse.pack(side="right")
        self._divider(card)
        row, text = self._row(card, "Hidden words")
        self.words_count = self._sub(text)
        kit.Button(row, s, "Edit", command=self._open_hidden_words).pack(side="right")
        self._show_words_count()

        # --- System
        card = self._group("System", self._learn_system)
        row, _ = self._row(card, "Launch at startup")
        from dictate import startup

        self.startup = kit.Toggle(row, s, startup.startup_enabled(), command=self._set_startup)
        self.startup.pack(side="right")

        # only if a change couldn't be saved
        self.status = tk.Label(self.page, text="", font=f(9), bg=C["window"], fg=C["red"], anchor="w",
                               justify="left")
        self.status.pack(fill="x", pady=(int(10 * s), 0))

        # Pack each row's text last, so in a narrow window the text is cut, never the buttons.
        for text in self._texts:
            text.pack_forget()
            text.pack(side="left", fill="x", expand=True)

        # Size: fits the whole page (never larger than the screen); remembered for next time.
        win.update_idletasks()
        left, top, right_, bottom = theme.work_area(root)
        width = min(int(800 * s), int((right_ - left) * 0.92))
        height = min(page.winfo_reqheight() + int(8 * s), int(640 * s), int((bottom - top) * 0.92))
        win.minsize(int(560 * s), int(360 * s))
        x, y, width, height = self._start_geometry(width, height)
        win.geometry(f"{width}x{height}+{x}+{y}")
        try:
            win.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        win.deiconify()
        theme.style_window(win, self.pal, rounded=True)
        if self._was_maximised:
            try:
                win.state("zoomed")
            except tk.TclError:
                pass
        win.lift()
        win.focus_force()
        kit.fade_window(win, 0.0, 1.0, 220)  # the window fades in

    def _centre(self, e):
        pad = max(int(32 * self.s), (e.width - int(680 * self.s)) // 2)
        self.page.pack_configure(padx=pad)

    def _start_geometry(self, w: int, h: int) -> tuple[int, int, int, int]:
        """Where and how big the window was last time, if that still fits a screen; else centred."""
        from dictate import state

        geo = state.get("settings1_geom") or []
        self._was_maximised = bool(state.get("settings_max"))
        if len(geo) == 4 and theme.point_on_screen(geo[0] + 40, geo[1] + 15):
            return int(geo[0]), int(geo[1]), max(int(geo[2]), w // 2), max(int(geo[3]), h // 2)
        left, top, right, bottom = theme.work_area(self.root)
        return left + (right - left - w) // 2, top + max(0, (bottom - top - h) // 2), w, h

    # -- saving: every change applies at once ------------------------------------------
    def _apply(self, values: dict) -> bool:
        try:
            self.ctl.save(values)
        except Exception as exc:
            self.status.configure(text="Couldn't save your last change. Please try again.")
            print(f"[settings] save failed: {exc}")
            return False
        self.status.configure(text="")
        return True

    def _set_startup(self, on: bool):
        try:
            from dictate import startup

            startup.set_startup(on)
            self.status.configure(text="")
        except Exception as exc:
            self.startup.set(not on, animate_it=True)
            self.status.configure(text="Couldn't save your last change. Please try again.")
            print(f"[settings] startup: {exc}")

    def _mic_chosen(self):
        self._apply({"microphone": mic_value(self.mic.value)})
        self._show_in_use()

    # -- layout helpers ---------------------------------------------------------------
    def _group(self, title: str, learn: Callable[[], None]) -> tk.Frame:
        """A group: its name and Learn more above a rounded card. Returns the card's inside."""
        s = self.s
        head = tk.Frame(self.page, bg=C["window"])
        head.pack(fill="x", pady=(int(20 * s), int(8 * s)), padx=int(2 * s))
        tk.Label(head, text=title, font=f(11, semi=True), bg=C["window"], fg=C["text"]).pack(side="left")
        kit.Button(head, s, "Learn more →", kind="link", behind=C["window"], command=learn, size=9.5).pack(side="right")
        box = kit.Box(self.page, s, C["card"], C["window"], C["line"], radius=10)
        box.pack(fill="x")
        return box.inner

    def _row(self, card, title: str) -> tuple[tk.Frame, tk.Frame]:
        """A row (min 56 px): title on the left (with room for a line under it), controls on the right."""
        s = self.s
        row = tk.Frame(card, bg=C["card"], padx=int(14 * s), pady=int(8 * s))
        row.pack(fill="x")
        tk.Frame(row, bg=C["card"], height=int(40 * s), width=1).pack(side="left")  # minimum height
        text = tk.Frame(row, bg=C["card"])
        text.pack(side="left", fill="x", expand=True)
        self.__dict__.setdefault("_texts", []).append(text)
        tk.Label(text, text=title, font=f(10), bg=C["card"], fg=C["text"], anchor="w").pack(fill="x")
        return row, text

    def _sub(self, text: tk.Frame) -> tk.Label:
        lab = tk.Label(text, text="", font=f(9.25), bg=C["card"], fg=C["text2"], anchor="w")
        lab.pack(fill="x", pady=(int(3 * self.s), 0))
        return lab

    def _divider(self, card):
        tk.Frame(card, bg=C["line"], height=1).pack(fill="x")

    def _open_modal(self, title: str, width: int = 460, subtitle: str = "") -> kit.Dialog:
        if self.modal is not None:
            self.modal.close()

        def gone():
            if self.modal is m:
                self.modal = None

        m = kit.Dialog(self.win, self.s, title, width=width, subtitle=subtitle, on_close=gone)
        self.modal = m
        return m

    # -- Learn more ---------------------------------------------------------------------
    def _learn(self, title: str, lines: list[tuple[str, str]]):
        """lines: (lead shown in white, rest in grey). The lead may be empty."""
        m = self._open_modal(title, width=460)
        font = tkfont.Font(font=f(10))
        for lead, rest in lines:
            t = tk.Text(m.body, bg=C["card"], fg=C["text2"], font=f(10), relief="flat", bd=0, highlightthickness=0,
                        wrap="word", width=1, cursor="arrow", padx=0, pady=0)
            t.tag_configure("b", foreground=C["text"])
            if lead:
                t.insert("end", lead + " ", ("b",))
            t.insert("end", rest)
            t.configure(state="disabled", height=wrapped_lines((lead + " " + rest).strip(), font, m.content_w))
            t.pack(fill="x", pady=(0, int(10 * self.s)))
        kit.Button(m.foot_right, self.s, "Done", kind="primary", command=m.close).pack(side="right")
        m.refit()

    def _learn_shortcuts(self):
        st = self.ctl.settings
        hk = kbd_text(st["hotkey"])
        lines = [("Push to talk:", f"hold {hk} while you speak. Let go, and your words are typed where your "
                                   "cursor is."),
                 ("Hands-free:", f"double-tap {hk} and speak without holding anything. Tap once, or select the "
                                 "tick, to finish. Select the cross to cancel.")]
        if st.get("handsfree_hotkey"):
            lines.append(("", f"{kbd_text(st['handsfree_hotkey'])} also starts and stops hands-free mode."))
        lines.append(("", "If you don't say anything, nothing is typed. Music and videos pause while you dictate."))
        self._learn("Shortcuts", lines)

    def _learn_mic(self):
        self._learn("Microphone", [
            ("Automatic", "uses your Windows default microphone and switches to a headset as soon as you connect one."),
            ("", "Choose a microphone from the list to always use that one."),
            ("Test", "shows how loud your microphone is and writes what it hears."),
        ])

    def _learn_words(self):
        self._learn("Words", [
            ("Mask profanity:", "common swear words are typed as ****."),
            ("Hidden words:", "your own words or names that are always typed as ****."),
        ])

    def _learn_system(self):
        self._learn("System", [
            ("Launch at startup:", "Dictate starts by itself when you sign in to Windows and waits near the clock."),
        ])

    # -- shortcuts ----------------------------------------------------------------------
    def _show_shortcuts(self):
        """'Hold [Ctrl] [Win] and speak. Double-tap for hands-free, or press [Ctrl] [Win] [Space].'"""
        line, s = self.shortcut_line, self.s
        for w in line.winfo_children():
            w.destroy()
        st = self.ctl.settings
        self._caps = []

        def words(text):
            tk.Label(line, text=text, font=f(9.25), bg=C["card"], fg=C["text2"]).pack(side="left")

        def caps(hotkey):
            for name in kit.key_names(hotkey):
                img = kit.keycap(name, s, C["card"], big=False)
                self._caps.append(img)
                tk.Label(line, image=img, bg=C["card"]).pack(side="left", padx=1)

        words("Hold ")
        caps(st["hotkey"])
        extra = st.get("handsfree_hotkey") or ""
        if extra:
            words(" and speak. Double-tap for hands-free, or press ")
            caps(extra)
            words(".")
        else:
            words(" and speak. Double-tap for hands-free.")

    def _open_shortcuts(self):
        ShortcutsDialog(self)

    # -- hidden words -------------------------------------------------------------------
    def _show_words_count(self):
        n = len(self.ctl.settings.get("hidden_words") or [])
        self.words_count.configure(text="None yet" if n == 0 else f"{n} word" + ("s" if n != 1 else ""))

    def _open_hidden_words(self):
        HiddenWordsDialog(self)

    # -- microphone ---------------------------------------------------------------------
    def _show_in_use(self):
        if mic_value(self.mic.value) == "auto":
            name = self.ctl.mic_in_use() or current_mic_name()
            self.in_use.configure(text=f"Currently using {name}" if name else "Follows your Windows default")
        else:
            self.in_use.configure(text="Always uses this microphone")

    def _open_mic_test(self):
        MicTestDialog(self)

    def close(self):
        """Close (the X button too): the window goes away and Dictate keeps running in the tray.
        Its position is remembered for next time."""
        if self.modal is not None:
            self.modal.close()
        self.mic.close()
        try:
            from dictate import state

            st = self.win.state()
            state.set("settings_max", st == "zoomed")
            if st == "normal":
                state.set("settings1_geom", [self.win.winfo_x(), self.win.winfo_y(),
                                             self.win.winfo_width(), self.win.winfo_height()])
        except Exception:
            pass
        if self.capture is not None:
            self.capture.cancel()
            self.capture = None
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        if self.on_close:
            self.on_close()


# --------------------------------------------------------------------------- dialogs
def wrapped_lines(text: str, font, width: int) -> int:
    """How many lines `text` takes when word-wrapped to `width` pixels."""
    lines, cur = 1, ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and font.measure(trial) > width:
            lines, cur = lines + 1, word
        else:
            cur = trial
    return lines


class ShortcutsDialog:
    """Push to talk and hands-free shortcuts: key boxes with a pencil to record new keys, an
    optional extra hands-free shortcut, clash warnings, Reset to default and Done. Saved at once."""

    def __init__(self, sw: SettingsWindow):
        self.sw, s = sw, sw.s
        self.s = s
        self.dlg = sw._open_modal("Shortcuts", width=560, subtitle="Choose your shortcuts for Dictate.")
        inner = self.dlg.on_close

        def closed():
            if self.capture is not None:
                self.capture.cancel()
                self.capture = None
            sw._show_shortcuts()
            if inner:
                inner()

        self.dlg.on_close = closed
        self.capture: HotkeyCapture | None = None
        self.recording: str | None = None   # "main" | "hf" while keys are being recorded
        self.saved: str | None = None       # which box shows the green check
        self._imgs: list = []
        body = self.dlg.body
        self.blocks = tk.Frame(body, bg=C["card"])
        self.blocks.pack(fill="x")
        kit.Button(self.dlg.foot_left, s, "Reset to default", command=self._reset).pack(side="left")
        kit.Button(self.dlg.foot_right, s, "Done", kind="primary", command=self.dlg.close).pack(side="right")
        self._build()

    # -- building the two blocks
    def _build(self):
        s, st = self.s, self.sw.ctl.settings
        for w in self.blocks.winfo_children():
            w.destroy()
        self._imgs = []
        self._pulse_boxes = []
        main_warn, hf_warn = self._warnings()

        b = self._block("Push to talk", "Hold to say something short")
        self._key_box(b, st["hotkey"], "main", edit=self._edit_main)
        if main_warn:
            self._clash(self.blocks, main_warn)
        tk.Frame(self.blocks, bg=C["line"], height=1).pack(fill="x", pady=(int(14 * s), int(14 * s)))
        b = self._block("Hands-free mode", "Press to start and stop")
        self._key_box(b, st["hotkey"], "double", prefix="Double tap", muted=True)
        extra = st.get("handsfree_hotkey") or ""
        if extra or self.recording == "hf":
            self._key_box(b, extra, "hf", edit=self._edit_hf, remove=self._remove_hf)
        else:
            add = tk.Frame(b, bg=C["card"])
            add.pack(anchor="e", pady=(int(8 * s), 0))
            kit.Button(add, s, "+  Add shortcut", kind="ghost", command=self._edit_hf).pack()
        if hf_warn:
            self._clash(self.blocks, hf_warn)
        self.dlg.refit()
        if self._pulse_boxes:
            self._pulse()

    def _block(self, name: str, desc: str) -> tk.Frame:
        s = self.s
        row = tk.Frame(self.blocks, bg=C["card"])
        row.pack(fill="x")
        lab = tk.Frame(row, bg=C["card"])
        lab.pack(side="left", anchor="n", pady=(int(4 * s), 0))
        tk.Label(lab, text=name, font=f(10), bg=C["card"], fg=C["text"], anchor="w").pack(fill="x")
        tk.Label(lab, text=desc, font=f(9.25), bg=C["card"], fg=C["text2"], anchor="w").pack(fill="x",
                                                                                         pady=(int(2 * s), 0))
        boxes = tk.Frame(row, bg=C["card"])
        boxes.pack(side="right", anchor="n")
        return boxes

    def _key_box(self, parent, hotkey: str, which: str, prefix: str = "", muted: bool = False,
                 edit=None, remove=None):
        s = self.s
        fill = kit.mix(C["window"], C["card"], 0.45) if muted else C["window"]
        recording = self.recording == which
        holder = tk.Frame(parent, bg=C["card"])
        holder.pack(anchor="e", pady=(0 if which != "hf" else int(8 * s), 0))
        box = kit.Box(holder, s, fill, C["card"], C["blue"] if recording else C["line"], radius=8, inset=4)
        box.pack(side="right")
        box.configure(width=10)
        inner = box.inner
        inner.configure(padx=int(4 * s), pady=int(2 * s))
        if prefix:
            tk.Label(inner, text=prefix, font=f(9), bg=fill, fg=C["text2"]).pack(side="left", padx=(int(2 * s), int(6 * s)))
        if recording:
            tk.Label(inner, text="Press your new keys…", font=f(9.5, italic=True), bg=fill, fg=C["blue"]).pack(
                side="left", padx=int(6 * s), pady=int(5 * s))
            self._pulse_boxes.append(box)
        else:
            for name in kit.key_names(hotkey):
                img = kit.keycap(name, s, fill, big=True, muted=muted)
                self._imgs.append(img)
                lab = tk.Label(inner, image=img, bg=fill)
                lab.pack(side="left", padx=int(2 * s), pady=int(3 * s))
        if self.saved == which:
            kit.Icon(inner, s, "check", behind=fill, size=24).pack(side="left")
        if edit is not None:
            kit.Icon(inner, s, "pencil", command=edit, behind=fill).pack(side="left", padx=(int(6 * s), 0))
        if remove is not None:
            kit.Icon(inner, s, "bin", command=remove, behind=fill, danger=True).pack(side="left")
        box.inner.update_idletasks()
        box.configure(width=box.inner.winfo_reqwidth() + 2 * box.inset)

    def _clash(self, parent, text: str):
        s = self.s
        fill = kit.mix(C["card"], C["amber"], 0.08)
        box = kit.Box(parent, s, fill, C["card"], kit.mix(C["card"], C["amber"], 0.22), radius=7, inset=3)
        box.pack(fill="x", pady=(int(10 * s), 0))
        kit.Icon(box.inner, s, "warn", behind=fill, size=22).pack(side="left", padx=(int(4 * s), int(2 * s)))
        lab = tk.Label(box.inner, text=text, font=f(9.25), bg=fill, fg=C["amber"], anchor="w", justify="left",
                       wraplength=self.dlg.content_w - int(50 * s))
        lab.pack(side="left", fill="x", pady=int(3 * s))
        # slides down and fades in: the text starts in the box colour and brightens
        kit.animate(lab, 180, lambda t: lab.configure(fg=kit.mix(fill, C["amber"], t)))

    def _pulse(self):
        start = time.perf_counter()

        def tick():
            if self.recording is None or not self._pulse_boxes:
                return
            t = (time.perf_counter() - start) % 1.3 / 1.3
            k = 0.5 - 0.5 * math.cos(t * 2 * math.pi)
            for b in self._pulse_boxes:
                try:
                    b.set_outline(kit.mix(C["blue"], "#93C5FD", k * 0.6))
                except tk.TclError:
                    return
            self.dlg.win.after(40, tick)

        tick()

    def _warnings(self) -> tuple[str, str]:
        from dictate.hotkey import parse_hotkey

        st = self.sw.ctl.settings
        try:
            main = parse_hotkey(st["hotkey"])
            w1 = hotkey_warning(main)
        except ValueError as exc:
            main, w1 = None, str(exc)
        w2 = ""
        extra = st.get("handsfree_hotkey") or ""
        if extra:
            try:
                keys = parse_hotkey(extra)
                w2 = hotkey_warning(keys)
                if main is not None and keys == main:
                    w2 = "This is the same as your push-to-talk shortcut. Choose different keys."
            except ValueError as exc:
                w2 = str(exc)
        if getattr(self, "_extra_warn", ""):
            w2, self._extra_warn = self._extra_warn, ""
        return w1, w2

    # -- recording keys
    def _record(self, which: str, on_keys: Callable[[str], None]):
        if self.capture is not None:
            return
        sw = self.sw
        self.recording, self.saved = which, None
        self._build()

        def done(text: str):
            self.capture = None
            sw.capture = None
            self.recording = None
            if self.dlg.closed:
                return
            if text:
                on_keys(text)
            self.sw._show_shortcuts()
            self._build()
            if self.saved:
                self.dlg.win.after(1400, self._clear_check)

        self.capture = HotkeyCapture(self.dlg.win, done, before=lambda: sw.ctl.suspend_hotkey(True),
                                     after=lambda: sw.ctl.suspend_hotkey(False))
        sw.capture = self.capture
        self.capture.start()

    def _clear_check(self):
        if not self.dlg.closed and self.saved:
            self.saved = None
            self._build()

    def _edit_main(self):
        def got(text: str):
            st = self.sw.ctl.settings
            if text == st.get("handsfree_hotkey"):
                self.sw._apply({"handsfree_hotkey": ""})
            if self.sw._apply({"hotkey": text}):
                self.saved = "main"

        self._record("main", got)

    def _edit_hf(self):
        def got(text: str):
            from dictate.hotkey import parse_hotkey

            try:
                if parse_hotkey(text) == parse_hotkey(self.sw.ctl.settings["hotkey"]):
                    self._extra_warn = "This is the same as your push-to-talk shortcut. Choose different keys."
                    return
            except ValueError:
                return
            if self.sw._apply({"handsfree_hotkey": text}):
                self.saved = "hf"

        self._record("hf", got)

    def _remove_hf(self):
        self.sw._apply({"handsfree_hotkey": ""})
        self.sw._show_shortcuts()
        self._build()

    def _reset(self):
        if self.capture is not None:
            self.capture.cancel()
            self.capture = None
            self.recording = None
        self.sw._apply({"hotkey": DEFAULT_HOTKEY, "handsfree_hotkey": ""})
        self.saved = None
        self.sw._show_shortcuts()
        self._build()


class HiddenWordsDialog:
    """Your own words that are always typed as ****: add with Enter or Add, remove with the x."""

    def __init__(self, sw: SettingsWindow):
        self.sw, s = sw, sw.s
        self.s = s
        self.dlg = sw._open_modal("Hidden words", width=480, subtitle="These words are always replaced with ****.")
        inner = self.dlg.on_close

        def closed():
            sw._show_words_count()
            if inner:
                inner()

        self.dlg.on_close = closed
        row = tk.Frame(self.dlg.body, bg=C["card"])
        row.pack(fill="x")
        kit.Button(row, s, "Add", command=self._add).pack(side="right", padx=(int(8 * s), 0))
        self.field = kit.Box(row, s, C["window"], C["card"], C["line"], radius=7, inset=3)
        self.field.pack(side="left", fill="x", expand=True)
        self.entry = tk.Entry(self.field.inner, font=f(9.75), bg=C["window"], fg=C["text"], insertbackground=C["text"],
                              relief="flat", bd=0, highlightthickness=0)
        self.entry.pack(fill="x", padx=int(9 * s), pady=int(5 * s))
        self.placeholder = True
        self._show_placeholder()
        self.entry.bind("<FocusIn>", lambda e: (self._hide_placeholder(), self.field.set_outline(C["blue"])))
        self.entry.bind("<FocusOut>", lambda e: (self.field.set_outline(C["line"]), self._show_placeholder()))
        self.entry.bind("<Return>", lambda e: self._add())
        self.area = kit.Box(self.dlg.body, s, C["window"], C["card"], C["line"], radius=9, inset=4)
        self.area.pack(fill="x", pady=(int(12 * s), 0))
        self.flow = tk.Frame(self.area.inner, bg=C["window"])
        self.flow.pack(fill="x", padx=int(4 * s), pady=int(4 * s))
        self.empty = tk.Label(self.area.inner, text="No hidden words yet", font=f(9.75), bg=C["window"], fg=C["hint"],
                              height=3)
        kit.Button(self.dlg.foot_right, s, "Done", kind="primary", command=self.dlg.close).pack(side="right")
        self._draw()
        self.dlg.win.after(250, self.entry.focus_set)

    def _show_placeholder(self):
        if not self.entry.get():
            self.placeholder = True
            self.entry.insert(0, "Add a word or name")
            self.entry.configure(fg=C["hint"])

    def _hide_placeholder(self):
        if self.placeholder:
            self.placeholder = False
            self.entry.delete(0, "end")
            self.entry.configure(fg=C["text"])

    def _words(self) -> list[str]:
        return list(self.sw.ctl.settings.get("hidden_words") or [])

    def _add(self):
        if self.placeholder:
            return
        new = [w.strip().replace("]", "").replace('"', "") for w in self.entry.get().split(",")]
        words = self._words()
        lower = {w.lower() for w in words}
        added = []
        for w in new:
            if w and w.lower() not in lower:
                words.append(w)
                lower.add(w.lower())
                added.append(w)
        self.entry.delete(0, "end")
        if added:
            self.sw._apply({"hidden_words": words})
            self._draw(fresh=added)

    def _remove(self, word: str):
        self.sw._apply({"hidden_words": [w for w in self._words() if w != word]})
        self._draw()

    def _draw(self, fresh: list[str] | None = None):
        """Chips in rows, wrapping to the width of the box."""
        s = self.s
        for w in self.flow.winfo_children():
            w.destroy()
        words = self._words()
        avail = self.dlg.content_w - int(24 * s)
        gap = int(8 * s)
        font = tkfont.Font(font=f(9.5))
        row, used = None, avail + 1
        for w in words:
            cw = font.measure(w) + int(41 * s)  # the chip's width (text + padding + x)
            if used + cw > avail:
                row = tk.Frame(self.flow, bg=C["window"])
                row.pack(fill="x", pady=(0, int(6 * s)))
                used = 0
            chip = kit.Chip(row, s, w, on_remove=lambda x=w: self._remove(x), behind=C["window"])
            chip.pack(side="left", padx=(0, gap))
            used += cw + gap
            if fresh and w in fresh:
                chip.pop_in()
        if words:
            self.empty.pack_forget()
            self.flow.pack(fill="x", padx=int(4 * s), pady=int(4 * s))
        else:
            self.flow.pack_forget()
            self.empty.pack(fill="x")
        self.dlg.refit()


class MicTestDialog:
    """Test the microphone: a live level bar, and the words it hears written out as you speak
    (with the speech model Dictate already has loaded)."""

    MAX_SECONDS = 20

    def __init__(self, sw: SettingsWindow):
        self.sw, s = sw, sw.s
        self.s = s
        self.dlg = sw._open_modal("Test your microphone", width=520,
                                  subtitle="Say a few words. They appear below as you speak.")
        inner = self.dlg.on_close

        def closed():
            self.done = True
            self.tester.stop()
            if inner:
                inner()

        self.dlg.on_close = closed
        self.tester = MicTester()
        self.done = False
        self.busy = False
        self.heard = 0
        body = self.dlg.body
        self.name = tk.Label(body, text="", font=f(9.25), bg=C["card"], fg=C["text2"], anchor="w")
        self.name.pack(fill="x")
        self.meter = kit.LevelBar(body, s)
        self.meter.pack(fill="x", pady=(int(10 * s), 0))
        box = kit.Box(body, s, C["window"], C["card"], C["line"], radius=9, inset=4)
        box.pack(fill="x", pady=(int(14 * s), 0))
        self.words = tk.Label(box.inner, text="Listening…", font=f(10), bg=C["window"], fg=C["hint"], anchor="nw",
                              justify="left", wraplength=self.dlg.content_w - int(40 * s))
        self.words.pack(fill="x", padx=int(10 * s), pady=int(8 * s))
        tk.Frame(box.inner, bg=C["window"], height=int(60 * s)).pack(fill="x")  # about 4 lines tall
        self.result = tk.Label(body, text="", font=f(9.25), bg=C["card"], fg=C["text2"], anchor="w", justify="left",
                               wraplength=self.dlg.content_w)
        self.result.pack(fill="x", pady=(int(12 * s), 0))
        kit.Button(self.dlg.foot_right, s, "Done", kind="primary", command=self.dlg.close).pack(side="right")
        kit.Button(self.dlg.foot_right, s, "Try again", command=self._start).pack(side="right", padx=(0, int(8 * s)))
        self._start()

    def _say(self, text: str, colour: str):
        self.result.configure(text=text, fg=colour)

    def _start(self):
        if self.sw.ctl.is_recording():
            self._say("Finish your dictation first, then test again.", C["amber"])
            self.dlg.refit()
            return
        self.tester.stop()
        name = self.tester.start(self.sw.mic.value)
        self.heard = 0
        self.words.configure(text="Listening…", fg=C["hint"])
        if not name:
            self.name.configure(text="")
            self._say(self.tester.error, C["red"])
            self.dlg.refit()
            return
        self.name.configure(text=f"Using {name}")
        self._say("", C["text2"])
        self.started = time.time()
        self.last_write = 0.0
        self._poll()
        self.dlg.refit()

    def _poll(self):
        if self.done or self.tester.inp is None:
            return
        from dictate.indicator import level_to_height

        v = level_to_height(self.tester.level())
        if v > 0.35:
            self.heard += 1
        good = self.heard > 4
        self.meter.set(v, good=good)
        if good and not self.result.cget("text"):
            self._say("Your microphone is working.", C["green"])
        now = time.time()
        if now - self.started >= self.MAX_SECONDS:
            self._write(final=True)
            return
        if good and not self.busy and now - self.last_write >= 1.2:
            self._write()
        self.dlg.win.after(50, self._poll)

    def _show_words(self, text: str):
        """New words fade in: the text brightens from the box colour."""
        if text == self.words.cget("text"):
            return
        self.words.configure(text=text)
        kit.animate(self.words, 180, lambda t: self.words.configure(fg=kit.mix(C["hint"], C["text"], t)))

    def _write(self, final: bool = False):
        inp = self.tester.inp
        if inp is None:
            return
        if final:
            self.tester.inp = None
            audio = inp.close()
            self.meter.set(0)
        else:
            audio = inp.since(0)
        self.last_write = time.time()
        if self.sw.ctl.transcribe is None:
            self.words.configure(text="Words appear here once the speech model has loaded.", fg=C["hint"])
            if final:
                self._say("Test finished. Select Try again to test once more.", C["text2"])
            return
        self.busy = True
        out: dict = {}

        def work():
            try:
                out["text"] = self.sw.ctl.transcribe(audio)
            except Exception as exc:
                out["error"] = str(exc)

        th = threading.Thread(target=work, daemon=True)
        th.start()

        def wait():
            if self.done:
                return
            if th.is_alive():
                self.dlg.win.after(100, wait)
                return
            self.busy = False
            text = (out.get("text") or "").strip()
            if text:  # the same words Dictate would type: swear words and your hidden words masked
                from dictate.cleanup import hide_words

                st = self.sw.ctl.settings
                text = hide_words(text, st.get("hidden_words"), st.get("hide_curse_words", True))
            if out.get("error"):
                self.words.configure(text="Words appear here once the speech model has loaded.", fg=C["hint"])
            elif text:
                self._show_words(text)
            elif final:
                self.words.configure(text="No words were heard.", fg=C["hint"])
            if final:
                self._say("Test finished. Select Try again to test once more.", C["text2"])
            self.dlg.refit()

        wait()
