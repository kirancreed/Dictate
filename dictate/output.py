"""Put text at the cursor, and guess whether a text field has focus."""
from __future__ import annotations

import sys
import time

# UI Automation control types that accept typed text. Excel cells show up as DataItem.
TEXT_CONTROL_TYPES = {"EditControl", "DocumentControl", "ComboBoxControl", "DataItemControl"}


def _caret_present_win32() -> bool:
    """Classic Win32 check: does the foreground window's thread show a text caret?"""
    import ctypes
    from ctypes import wintypes

    class GUITHREADINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                    ("hwndActive", wintypes.HWND), ("hwndFocus", wintypes.HWND),
                    ("hwndCapture", wintypes.HWND), ("hwndMenuOwner", wintypes.HWND),
                    ("hwndMoveSize", wintypes.HWND), ("hwndCaret", wintypes.HWND),
                    ("rcCaret", wintypes.RECT)]

    info = GUITHREADINFO(cbSize=ctypes.sizeof(GUITHREADINFO))
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    tid = user32.GetWindowThreadProcessId(hwnd, None)
    if not user32.GetGUIThreadInfo(tid, ctypes.byref(info)):
        return False
    return bool(info.hwndCaret)


def text_field_focused() -> bool:
    """Best guess. Returns True when unsure on non-Windows systems."""
    if sys.platform != "win32":
        return True
    try:
        import uiautomation as auto

        with auto.UIAutomationInitializerInThread():
            ctrl = auto.GetFocusedControl()
            if ctrl is not None:
                ctype = ctrl.ControlTypeName
                if ctype in TEXT_CONTROL_TYPES:
                    try:
                        pattern = ctrl.GetValuePattern()
                        if pattern is not None and pattern.IsReadOnly:
                            return False
                    except Exception:
                        pass
                    return True
    except Exception as exc:  # UIA missing or failed: fall back to the caret check
        print(f"[focus] UI Automation check failed ({exc}); using caret check")
    try:
        return _caret_present_win32()
    except Exception:
        return False


def paste_text(text: str, keep_on_clipboard: bool = False) -> None:
    """Type the text by pasting it. Pasting is fast and handles any language or symbol."""
    import pyperclip
    from pynput.keyboard import Controller, Key

    try:
        previous = pyperclip.paste()
    except Exception:
        previous = None
    pyperclip.copy(text)
    time.sleep(0.05)
    kb = Controller()
    with kb.pressed(Key.cmd if sys.platform == "darwin" else Key.ctrl):
        kb.press("v")
        kb.release("v")
    time.sleep(0.3)  # let the target app read the clipboard before we restore it
    if not keep_on_clipboard and previous is not None:
        try:
            pyperclip.copy(previous)
        except Exception:
            pass


# Command Mode: where it's safe to copy the selection with Ctrl+C when Windows can't tell us
# what is selected. Not in terminals (Ctrl+C stops programs), code editors (copies the whole
# line when nothing is selected), Excel (copies the cell) or unknown apps.
COPY_FALLBACK_KINDS = {"chat", "email", "document"}
NO_COPY_FALLBACK = {"excel", "explorer"}
BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "browser"}


def _clipboard_sequence() -> int:
    import ctypes

    return int(ctypes.windll.user32.GetClipboardSequenceNumber())


def selected_text(kind: str = "", exe: str = "") -> str:
    """The text selected in the app you are typing in, or "" when nothing is selected.
    Asks Windows (UI Automation) first; in apps that don't answer, copies the selection."""
    if sys.platform != "win32":
        return ""
    answered = False
    try:
        import uiautomation as auto

        with auto.UIAutomationInitializerInThread():
            ctrl = auto.GetFocusedControl()
            pattern = ctrl.GetPattern(auto.PatternId.TextPattern) if ctrl is not None else None
            if pattern is not None:
                answered = True
                ranges = pattern.GetSelection() or []
                text = "".join(r.GetText(-1) or "" for r in ranges)
                return text if text.strip() else ""
    except Exception as exc:
        if not answered:
            print(f"[command] UI Automation selection check failed ({exc})")
    name = (exe or "").lower().rsplit("\\", 1)[-1].removesuffix(".exe")
    if (kind not in COPY_FALLBACK_KINDS and name not in BROWSERS) or name in NO_COPY_FALLBACK:
        return ""
    return _copy_selection()


def _copy_selection() -> str:
    """Press Ctrl+C and see whether something new arrives on the clipboard. The clipboard is put
    back as it was."""
    import pyperclip
    from pynput.keyboard import Controller, Key

    try:
        previous = pyperclip.paste()
    except Exception:
        previous = None
    before = _clipboard_sequence()
    kb = Controller()
    with kb.pressed(Key.ctrl):
        kb.press("c")
        kb.release("c")
    text = ""
    end = time.time() + 0.35
    while time.time() < end:
        if _clipboard_sequence() != before:
            time.sleep(0.03)
            try:
                text = pyperclip.paste() or ""
            except Exception:
                text = ""
            break
        time.sleep(0.02)
    if _clipboard_sequence() != before and previous is not None:
        try:
            pyperclip.copy(previous)
        except Exception:
            pass
    return text if text.strip() else ""
