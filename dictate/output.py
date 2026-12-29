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


def field_info(chars: int = 40) -> dict:
    """What Windows says about the text box that has the focus:
    password (a password box), before / after (up to `chars` characters on each side of the cursor,
    or None when the app doesn't say)."""
    info = {"password": False, "before": None, "after": None}
    if sys.platform != "win32":
        return info
    try:
        import uiautomation as auto

        with auto.UIAutomationInitializerInThread():
            ctrl = auto.GetFocusedControl()
            if ctrl is None:
                return info
            try:
                info["password"] = bool(ctrl.IsPassword)
            except Exception:
                pass
            if info["password"]:
                return info
            pattern = ctrl.GetPattern(auto.PatternId.TextPattern)
            if pattern is None:
                return info
            sel = pattern.GetSelection() or []
            if len(sel) != 1:
                return info
            caret = sel[0]
            if caret.GetText(1):  # text is selected (that's Command Mode), not a cursor
                return info
            start, end = auto.TextPatternRangeEndpoint.Start, auto.TextPatternRangeEndpoint.End
            ch = auto.TextUnit.Character
            b = caret.Clone()
            b.MoveEndpointByUnit(start, ch, -chars, waitTime=0)
            a = caret.Clone()
            a.MoveEndpointByUnit(end, ch, chars, waitTime=0)
            before, after = b.GetText(chars + 2), a.GetText(chars + 2)
            info["before"] = before if isinstance(before, str) else None
            info["after"] = after if isinstance(after, str) else None
    except Exception as exc:
        print(f"[focus] couldn't read the text around the cursor ({exc})")
        info["before"] = info["after"] = None
    return info


def _set_clipboard_private(text: str) -> bool:
    """Put text on the clipboard without it going into Windows' clipboard history (Win+V) or
    the cloud clipboard. False if that didn't work (then the normal way is used)."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    user32.OpenClipboard.argtypes = [wintypes.HWND]
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    user32.RegisterClipboardFormatW.restype = wintypes.UINT
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]

    def put(fmt: int, data: bytes) -> bool:
        h = kernel32.GlobalAlloc(0x0002, max(len(data), 1))  # GMEM_MOVEABLE
        if not h:
            return False
        ptr = kernel32.GlobalLock(h)
        ctypes.memmove(ptr, data, len(data))
        kernel32.GlobalUnlock(h)
        if not user32.SetClipboardData(fmt, h):
            kernel32.GlobalFree(h)
            return False
        return True

    for _ in range(20):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return False
    try:
        user32.EmptyClipboard()
        if not put(13, (text + "\0").encode("utf-16-le")):  # CF_UNICODETEXT
            return False
        zero = (0).to_bytes(4, "little")
        for name in ("ExcludeClipboardContentFromMonitorProcessing", "CanIncludeInClipboardHistory",
                     "CanUploadToCloudClipboard"):
            fmt = user32.RegisterClipboardFormatW(name)
            if fmt:
                put(fmt, zero)
        return True
    finally:
        user32.CloseClipboard()


def paste_text(text: str, keep_on_clipboard: bool = False) -> None:
    """Type the text by pasting it. Pasting is fast and handles any language or symbol.
    Unless you keep it on the clipboard, the text never shows up in Windows' clipboard history."""
    import pyperclip
    from pynput.keyboard import Controller, Key

    try:
        previous = pyperclip.paste()
    except Exception:
        previous = None
    private = False
    if not keep_on_clipboard:
        try:
            private = _set_clipboard_private(text)
        except Exception as exc:
            print(f"[paste] clipboard: {exc}")
    if not private:
        pyperclip.copy(text)
    time.sleep(0.05)
    kb = Controller()
    with kb.pressed(Key.cmd if sys.platform == "darwin" else Key.ctrl):
        kb.press("v")
        kb.release("v")
    time.sleep(0.3)  # let the target app read the clipboard before we restore it
    if not keep_on_clipboard and previous is not None:
        try:
            if not _set_clipboard_private(previous):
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
