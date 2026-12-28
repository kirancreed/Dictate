"""Notices when Windows goes to sleep, locks, or the lid is closed, and when it comes back.

Dictate uses this to throw away a dictation that was going on (nothing is typed) and to start
fresh afterwards. Two ways, so nothing is missed:
  - a hidden window that gets Windows' own messages (sleep, wake, lock, unlock, lid), and
  - a clock check: if a one-second wait took much longer, the PC was asleep.
"""
from __future__ import annotations

import sys
import threading
import time
from typing import Callable

WM_POWERBROADCAST = 0x0218
PBT_APMSUSPEND = 0x0004
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012
PBT_POWERSETTINGCHANGE = 0x8013
WM_WTSSESSION_CHANGE = 0x02B1
WTS_CONSOLE_DISCONNECT = 0x2
WTS_SESSION_LOCK = 0x7
WTS_SESSION_UNLOCK = 0x8
WTS_CONSOLE_CONNECT = 0x1
NOTIFY_FOR_THIS_SESSION = 0
# GUID_LIDSWITCH_STATE_CHANGE {BA3E0F4D-B817-4094-A2D1-D56379E6A0F3}
LID_GUID = (0xBA3E0F4D, 0xB817, 0x4094, (0xA2, 0xD1, 0xD5, 0x63, 0x79, 0xE6, 0xA0, 0xF3))

GAP_SECONDS = 15.0  # a one-second tick that took this long means the PC was asleep


class PowerWatcher:
    """on_away(why) when the PC sleeps, locks or the lid closes; on_back(why) when it returns.
    Both are called from a background thread."""

    def __init__(self, on_away: Callable[[str], None], on_back: Callable[[str], None]):
        self.on_away = on_away
        self.on_back = on_back
        self.away = False
        self._lock = threading.Lock()

    def start(self) -> None:
        threading.Thread(target=self._clock, daemon=True, name="power-clock").start()
        if sys.platform == "win32":
            threading.Thread(target=self._windows, daemon=True, name="power-events").start()

    # -- what happened ------------------------------------------------------------------------
    def went_away(self, why: str) -> None:
        with self._lock:
            first = not self.away
            self.away = True
        if first:
            print(f"[power] {why}: the dictation in progress is discarded")
        self._call(self.on_away, why)

    def came_back(self, why: str) -> None:
        with self._lock:
            self.away = False
        print(f"[power] {why}: ready for a fresh start")
        self._call(self.on_back, why)

    @staticmethod
    def _call(fn, why):
        try:
            fn(why)
        except Exception as exc:
            print(f"[power] {exc}")

    # -- the clock check (any system) -------------------------------------------------------
    def _clock(self) -> None:
        last = time.time()
        while True:
            time.sleep(1.0)
            now = time.time()
            if now - last > GAP_SECONDS:  # we were frozen: the PC slept (or hibernated)
                self.went_away("Sleep")
                self.came_back("Wake")
            last = now

    # -- Windows' own messages ----------------------------------------------------------------
    def _windows(self) -> None:
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            kernel32 = ctypes.WinDLL("kernel32")
            LRESULT = ctypes.c_ssize_t
            WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

            class WNDCLASS(ctypes.Structure):
                _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                            ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
                            ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE),
                            ("hbrBackground", wintypes.HBRUSH), ("lpszMenuName", wintypes.LPCWSTR),
                            ("lpszClassName", wintypes.LPCWSTR)]

            class GUID(ctypes.Structure):
                _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                            ("Data4", ctypes.c_ubyte * 8)]

            class POWERBROADCAST_SETTING(ctypes.Structure):
                _fields_ = [("PowerSetting", GUID), ("DataLength", wintypes.DWORD), ("Data", ctypes.c_ubyte * 4)]

            lid_guid = GUID(LID_GUID[0], LID_GUID[1], LID_GUID[2], (ctypes.c_ubyte * 8)(*LID_GUID[3]))
            user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user32.DefWindowProcW.restype = LRESULT
            state = {"lid_seen": False}

            def proc(hwnd, msg, wparam, lparam):
                if msg == WM_POWERBROADCAST:
                    if wparam == PBT_APMSUSPEND:
                        self.went_away("Sleep")
                    elif wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
                        if self.away:
                            self.came_back("Wake")
                    elif wparam == PBT_POWERSETTINGCHANGE and lparam:
                        setting = ctypes.cast(lparam, ctypes.POINTER(POWERBROADCAST_SETTING)).contents
                        if (setting.PowerSetting.Data1 == LID_GUID[0]
                                and bytes(setting.PowerSetting.Data4) == bytes(LID_GUID[3])):
                            lid_open = bool(setting.Data[0])
                            if not state["lid_seen"]:  # Windows sends the current state once at start
                                state["lid_seen"] = True
                            elif not lid_open:
                                self.went_away("Lid closed")
                            elif self.away:
                                self.came_back("Lid opened")
                    return 1
                if msg == WM_WTSSESSION_CHANGE:
                    if wparam in (WTS_SESSION_LOCK, WTS_CONSOLE_DISCONNECT):
                        self.went_away("Locked")
                    elif wparam in (WTS_SESSION_UNLOCK, WTS_CONSOLE_CONNECT):
                        if self.away:
                            self.came_back("Unlocked")
                    return 0
                return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

            self._proc = WNDPROC(proc)  # keep a reference, or Python frees it
            hinst = kernel32.GetModuleHandleW(None)
            wc = WNDCLASS()
            wc.lpfnWndProc = self._proc
            wc.hInstance = hinst
            wc.lpszClassName = "DictatePowerWatcher"
            user32.RegisterClassW(ctypes.byref(wc))
            user32.CreateWindowExW.restype = wintypes.HWND
            user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                               ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                               wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
            # A normal hidden top-level window: message-only windows don't get the broadcasts.
            hwnd = user32.CreateWindowExW(0, wc.lpszClassName, "Dictate power", 0, 0, 0, 0, 0,
                                          None, None, hinst, None)
            if not hwnd:
                raise OSError(ctypes.get_last_error(), "CreateWindowEx failed")
            try:
                wtsapi = ctypes.WinDLL("wtsapi32")
                wtsapi.WTSRegisterSessionNotification(hwnd, NOTIFY_FOR_THIS_SESSION)
            except Exception as exc:
                print(f"[power] lock notices not available ({exc})")
            try:
                user32.RegisterPowerSettingNotification.restype = ctypes.c_void_p
                user32.RegisterPowerSettingNotification.argtypes = [wintypes.HANDLE, ctypes.POINTER(GUID),
                                                                    wintypes.DWORD]
                user32.RegisterPowerSettingNotification(hwnd, ctypes.byref(lid_guid), 0)
            except Exception as exc:
                print(f"[power] lid notices not available ({exc})")
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:  # the clock check still catches sleep
            print(f"[power] Windows notices not available ({exc})")
