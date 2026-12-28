"""Global hotkey made of any keys pressed together (modifier-only combos allowed)."""
from __future__ import annotations

import threading
from typing import Callable

ALIASES = {
    "control": "ctrl", "ctl": "ctrl",
    "option": "alt", "altgr": "alt",
    "windows": "win", "super": "win", "cmd": "win", "meta": "win",
    "escape": "esc", "return": "enter", "spacebar": "space",
}
MODIFIERS = {"ctrl", "alt", "shift", "win"}
NAMED = MODIFIERS | {"space", "enter", "tab", "esc", "backspace", "caps_lock", "insert", "delete",
                     "home", "end", "page_up", "page_down", "up", "down", "left", "right",
                     "pause", "scroll_lock", "menu"} | {f"f{i}" for i in range(1, 25)}


def parse_hotkey(text: str) -> frozenset[str]:
    keys = []
    for part in text.lower().replace(" ", "").split("+"):
        if not part:
            continue
        part = ALIASES.get(part, part)
        if part not in NAMED and not (len(part) == 1 and part.isalnum()):
            raise ValueError(f"Unknown key {part!r} in hotkey {text!r}")
        keys.append(part)
    if not keys:
        raise ValueError("The hotkey is empty")
    return frozenset(keys)


def key_name(key) -> str | None:
    """Turn a pynput key into the names used by parse_hotkey."""
    from pynput.keyboard import Key, KeyCode

    if isinstance(key, Key):
        name = key.name
        for prefix in ("ctrl", "alt", "shift"):
            if name.startswith(prefix):
                return prefix
        if name.startswith("cmd"):
            return "win"
        if name == "alt_gr":
            return "alt"
        return name
    if isinstance(key, KeyCode):
        vk = getattr(key, "vk", None)
        # With Ctrl held, .char is a control character, so prefer the virtual key code.
        if vk is not None and (0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39):
            return chr(vk).lower()
        if key.char:
            return key.char.lower()
    return None


class HotkeyListener:
    """Calls on_press when the whole combo goes down and on_release when it breaks."""

    def __init__(self, combo: frozenset[str], on_press: Callable[[], None], on_release: Callable[[], None]):
        self.combo = combo
        self.on_press = on_press
        self.on_release = on_release
        self._down: set[str] = set()
        self._active = False
        self._lock = threading.Lock()
        self._listener = None
        self.suspended = False  # True while the Settings window records a new shortcut
        self.extra: frozenset[str] | None = None   # the hands-free shortcut (optional)
        self.on_extra: Callable[[], None] = lambda: None
        self._extra_active = False
        self.on_key: Callable[[str, bool], None] | None = None  # every key down/up (the welcome tutorial)

    def set_combo(self, combo: frozenset[str]) -> None:
        with self._lock:
            self.combo = combo
            self._active = False

    def set_extra(self, combo: frozenset[str] | None, on_press: Callable[[], None] | None = None) -> None:
        """A second shortcut that only reacts to being pressed (checked after the main one)."""
        with self._lock:
            self.extra = combo or None
            if on_press is not None:
                self.on_extra = on_press
            self._extra_active = False

    def _press(self, key):
        name = key_name(key)
        if name is None:
            return
        fire = extra = False
        if self.on_key is not None:
            self.on_key(name, True)
        if self.suspended:
            with self._lock:
                self._down.add(name)
            return
        with self._lock:
            self._down.add(name)
            if not self._active and self.combo <= self._down:
                self._active = True
                fire = True
            if self.extra and not self._extra_active and self.extra <= self._down:
                self._extra_active = True
                extra = True
        if fire:
            self.on_press()
        if extra:
            self.on_extra()

    def _release(self, key):
        name = key_name(key)
        if name is None:
            return
        fire = False
        if self.on_key is not None:
            self.on_key(name, False)
        with self._lock:
            self._down.discard(name)
            if self.extra and not self.extra <= self._down:
                self._extra_active = False
            if self.suspended:
                return
            if self._active and not self.combo <= self._down:
                self._active = False
                fire = True
        if fire:
            self.on_release()

    def start(self):
        from pynput import keyboard

        self._listener = keyboard.Listener(on_press=self._press, on_release=self._release)
        self._listener.daemon = True
        self._listener.start()

    def stop(self):
        if self._listener:
            self._listener.stop()

    def clear_keys(self) -> None:
        """Forget which keys are down. After sleep or lock, Windows never sends their key-up."""
        with self._lock:
            self._down.clear()
            self._active = False
            self._extra_active = False

    def keys_held(self) -> bool:
        with self._lock:
            return bool(self._down)
