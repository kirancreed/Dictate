"""The icon near the clock. Left-click starts or stops dictation; right-click opens the menu.

It shows the Dictate logo when ready (blue waves and a cursor), red = recording,
blue = turning speech into text.
Needs the free packages pystray and Pillow. Without them the tool still works, just with no icon.
"""
from __future__ import annotations

from typing import Callable

from dictate.ui import theme
from dictate.ui.glyph import glyph, symbol


def _image(state: str):
    """The logo, simplified for the small tray size (two waves and the cursor bar)."""
    light_bar = theme.taskbar_light()
    grey = (110, 112, 118) if light_bar else (142, 142, 147)
    if state == "recording":
        return glyph(64, (255, 69, 58), simple=True)
    if state == "busy":
        return glyph(64, (37, 99, 235) if light_bar else (96, 165, 250), simple=True)
    if state == "paused":
        return glyph(64, grey, pause_badge=grey, simple=True)
    return symbol(64, bar=(32, 33, 38) if light_bar else (255, 255, 255), simple=True)


class Tray:
    """actions: toggle (start/stop), settings, restart, quit. The hover text is always "Dictate":
    the icon's colour shows what it is doing."""

    def __init__(self, hotkey: str, actions: dict[str, Callable[[], None]],
                 is_paused: Callable[[], bool], is_recording: Callable[[], bool]):
        import pystray

        self.state = "ready"
        item = pystray.MenuItem
        self.icon = pystray.Icon(
            "dictate", _image("ready"), "Dictate",
            menu=pystray.Menu(
                item(lambda _i: "Stop dictating" if is_recording() else "Start dictating",
                     lambda: actions["toggle"](), default=True),
                item("Settings", lambda: actions["settings"]()),
                item("Restart Dictate", lambda: actions["restart"]()),
                pystray.Menu.SEPARATOR,
                item("Quit Dictate", lambda: actions["quit"]()),
            ),
        )
        self._paused = is_paused

    def set_hotkey(self, hotkey: str) -> None:
        """The shortcut isn't shown in the tray; kept so callers don't need to change."""

    def start(self) -> None:
        self.icon.run_detached()

    def set_state(self, state: str) -> None:
        if self._paused() and state == "ready":
            state = "paused"
        if state == self.state:
            return
        self.state = state
        try:
            self.icon.icon = _image(state)
            self.icon.update_menu()
        except Exception:
            pass

    def stop(self) -> None:
        try:
            self.icon.stop()
        except Exception:
            pass
