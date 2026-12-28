"""Colours, fonts and small Windows helpers shared by the pill, the popup and the windows.

Dark is the main look. A light variant is used when Windows apps are set to light mode
(theme = "auto", the default), or when theme = "light" in config.toml.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

IS_WIN = sys.platform == "win32"


@dataclass(frozen=True)
class Palette:
    name: str
    surface: tuple          # pill and popup background (RGBA, a little see-through)
    window: str             # settings / welcome window background
    card: str               # boxes inside those windows
    card_hover: str
    border: tuple           # 1 px edge of the pill and popup (RGBA)
    line: str               # dividers and box edges inside windows
    text: str               # main text
    text2: str              # secondary text (about 60 % strength)
    text3: str              # hints, disabled
    accent: str
    accent_text: str        # text on an accent button
    red: str
    green: str
    amber: str
    shadow: int             # shadow strength 0-255


DARK = Palette(
    name="dark",
    surface=(24, 26, 32, 238), window="#16181d", card="#1f2128", card_hover="#272a32",
    border=(255, 255, 255, 26), line="#2c2f37",
    text="#f5f5f7", text2="#a3a5ab", text3="#6e7179",
    accent="#3b82f6", accent_text="#ffffff",
    red="#ff453a", green="#32d74b", amber="#ffb340", shadow=150,
)
LIGHT = Palette(
    name="light",
    surface=(250, 250, 252, 244), window="#f3f4f6", card="#ffffff", card_hover="#eceef2",
    border=(0, 0, 0, 22), line="#dcdfe4",
    text="#16181d", text2="#5d6068", text3="#9a9da5",
    accent="#2563eb", accent_text="#ffffff",
    red="#e5372c", green="#1f9d3a", amber="#c77700", shadow=70,
)


def _reg_dword(name: str) -> int | None:
    if not IS_WIN:
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return int(winreg.QueryValueEx(key, name)[0])
    except Exception:
        return None


def windows_apps_light() -> bool:
    return _reg_dword("AppsUseLightTheme") == 1


def taskbar_light() -> bool:
    """True when the taskbar is light, so the tray icon must be dark to be seen."""
    return _reg_dword("SystemUsesLightTheme") == 1


def palette(theme: str = "dark") -> Palette:
    """Dictate uses the dark look only (the light palette is kept for a possible later option)."""
    return DARK


def rgb(colour: str) -> tuple[int, int, int]:
    colour = colour.lstrip("#")
    return tuple(int(colour[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


# --------------------------------------------------------------------------- fonts
FONT = "Segoe UI"
FONT_SEMI = "Segoe UI Semibold"
_FONT_FILES = {
    "regular": ["segoeui.ttf", "DejaVuSans.ttf"],
    "semibold": ["seguisb.ttf", "segoeuisb.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans.ttf"],
}
_font_cache: dict = {}


def _font_dirs() -> list[Path]:
    dirs = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    dirs += [Path("/usr/share/fonts/truetype/dejavu"), Path("/usr/share/fonts/TTF")]
    return dirs


def pil_font(size: float, weight: str = "regular"):
    """A Pillow font (Segoe UI on Windows) at a pixel size."""
    from PIL import ImageFont

    key = (round(size, 1), weight)
    if key in _font_cache:
        return _font_cache[key]
    font = None
    for name in _FONT_FILES[weight]:
        for d in _font_dirs():
            if (d / name).exists():
                try:
                    font = ImageFont.truetype(str(d / name), int(round(size)))
                    break
                except Exception:
                    pass
        if font:
            break
    if font is None:
        try:
            font = ImageFont.load_default(size=int(round(size)))
        except TypeError:
            font = ImageFont.load_default()
    _font_cache[key] = font
    return font


# --------------------------------------------------------------------------- Windows helpers
APP_ID = "Dictate.VoiceTyping"


def set_app_id() -> None:
    """Tell Windows these windows belong to Dictate, not to Python, so the taskbar shows
    Dictate's own logo (from the window icon) instead of the Python icon. Before the first window."""
    if not IS_WIN:
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(APP_ID))
    except Exception as exc:
        print(f"[ui] app id: {exc}")


def make_dpi_aware() -> None:
    """Sharp text on high-resolution screens. Must run before the first Tk window."""
    if not IS_WIN:
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # system DPI aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


_scale: list[float] = []


def ui_scale(root=None) -> float:
    """1.0 at 100 % Windows scaling, 1.5 at 150 %, and so on (worked out once)."""
    if _scale:
        return _scale[0]
    value = None
    if IS_WIN:
        try:
            import ctypes

            user32, gdi32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")  # private copies: no clashes
            user32.GetDC.restype = ctypes.c_void_p
            user32.GetDC.argtypes = [ctypes.c_void_p]
            user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            gdi32.GetDeviceCaps.argtypes = [ctypes.c_void_p, ctypes.c_int]
            hdc = user32.GetDC(None)
            dpi = gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
            user32.ReleaseDC(None, hdc)
            value = max(1.0, dpi / 96.0)
        except Exception:
            value = None
    if value is None and root is not None:
        try:
            value = max(1.0, root.winfo_fpixels("1i") / 96.0)
        except Exception:
            value = None
    if value is None:
        return 1.0
    _scale.append(value)
    return value


def work_area(root=None) -> tuple[int, int, int, int]:
    """(left, top, right, bottom) of the usable part (taskbar excluded) of the screen the mouse
    is on, so the pill and popup appear on the monitor you are working on."""
    if IS_WIN:
        try:
            import ctypes
            from ctypes import wintypes

            class MONITORINFO(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                            ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

            user32 = ctypes.windll.user32
            user32.MonitorFromPoint.restype = ctypes.c_void_p
            user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
            user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            mon = user32.MonitorFromPoint(pt, 2)  # MONITOR_DEFAULTTONEAREST
            info = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
            if mon and user32.GetMonitorInfoW(mon, ctypes.byref(info)):
                r = info.rcWork
                return r.left, r.top, r.right, r.bottom
        except Exception as exc:
            print(f"[ui] work area: {exc}")
    if root is not None:
        return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 48
    return 0, 0, 1920, 1032


def hwnd_of(win) -> int | None:
    """The real Windows handle of a Tk toplevel (the frame around Tk's inner window)."""
    if not IS_WIN:
        return None
    import ctypes

    win.update_idletasks()
    inner = win.winfo_id()
    return ctypes.windll.user32.GetParent(inner) or inner


def style_window(win, pal: Palette, rounded: bool = True) -> None:
    """Windows 11: dark or light title bar and rounded corners. Harmless elsewhere."""
    if not IS_WIN:
        return
    try:
        import ctypes

        hwnd = hwnd_of(win)
        dwm = ctypes.windll.dwmapi
        val = ctypes.c_int(1 if pal.name == "dark" else 0)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new id, then the old one)
            if dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), 4) == 0:
                break
        if rounded:
            corner = ctypes.c_int(2)  # DWMWCP_ROUND
            dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), 4)
    except Exception:
        pass


def frameless(win, border: str = "#2A2F3A") -> None:
    """Windows 11, for a window without a title bar (overrideredirect): rounded corners, a thin
    border, the system shadow, and a taskbar button. Harmless elsewhere."""
    if not IS_WIN:
        return
    try:
        import ctypes

        hwnd = hwnd_of(win)
        dwm = ctypes.windll.dwmapi
        corner = ctypes.c_int(2)  # DWMWCP_ROUND
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), 4)
        r, g, b = rgb(border)
        colour = ctypes.c_uint(r | (g << 8) | (b << 16))
        dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(colour), 4)  # DWMWA_BORDER_COLOR
        policy = ctypes.c_int(2)  # DWMNCRP_ENABLED: lets DWM draw the shadow
        dwm.DwmSetWindowAttribute(hwnd, 2, ctypes.byref(policy), 4)

        class MARGINS(ctypes.Structure):
            _fields_ = [("l", ctypes.c_int), ("r", ctypes.c_int), ("t", ctypes.c_int), ("b", ctypes.c_int)]

        m = MARGINS(1, 1, 1, 1)
        dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(m))
        u = ctypes.windll.user32
        ex = u.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
        u.SetWindowLongW(hwnd, -20, (ex & ~0x80) | 0x40000)  # not a tool window; an app window (taskbar)
    except Exception:
        pass


def place_window(win, hwnd, x: int, y: int, w: int, h: int, show: bool = False) -> None:
    """Move and size a window exactly. On Windows this goes straight to the window, because
    Tk does not always apply a new position to a window it believes is already on screen
    (that is what sent the copy popup to the top-left corner)."""
    win.geometry(f"{w}x{h}+{x}+{y}")
    if IS_WIN and hwnd:
        import ctypes

        u = ctypes.WinDLL("user32")
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        flags = 0x0010  # SWP_NOACTIVATE
        if show:
            flags |= 0x0040  # SWP_SHOWWINDOW
        u.SetWindowPos(hwnd, ctypes.c_void_p(-1), x, y, w, h, flags)  # -1 = always on top


def move_window(win, x: int, y: int, w: int, h: int) -> None:
    """Move and size a window exactly, without changing which window is on top. On Windows
    this goes straight to the window: Tk can leave a borderless window at the top-left corner."""
    win.geometry(f"{w}x{h}+{x}+{y}")
    if IS_WIN:
        try:
            import ctypes

            hwnd = hwnd_of(win)
            u = ctypes.WinDLL("user32")
            u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            u.SetWindowPos(hwnd, None, x, y, w, h, 0x0004 | 0x0010)  # SWP_NOZORDER | SWP_NOACTIVATE
        except Exception:
            pass


def show_no_activate(hwnd: int, topmost: bool = True) -> None:
    """Show a window without taking the keyboard away from the app you are typing in."""
    import ctypes

    user32 = ctypes.windll.user32
    user32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
    if topmost:
        user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)


def foreground_window() -> int | None:
    """The window that has the keyboard right now (Windows only)."""
    if not IS_WIN:
        return None
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32")
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        return user32.GetForegroundWindow() or None
    except Exception:
        return None


def activate_window(hwnd: int) -> None:
    if not IS_WIN or not hwnd:
        return
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32")
        user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass


def window_is_ours_foreground() -> bool:
    """True when the window in front belongs to this program (e.g. the welcome or settings box)."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value == os.getpid()
    except Exception:
        return False


ICON_FILE = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache")) / "dictate" / "dictate-logo-v2.ico"  # renamed when the logo changed, so Windows shows the new one


def set_window_icon(win) -> None:
    try:
        from dictate.ui.glyph import ensure_icon_file

        path = ensure_icon_file()
        if IS_WIN and path:
            win.iconbitmap(default=str(path))
    except Exception:
        pass


def fixed_size_window(win) -> None:
    """A normal window with only minimize and close: no maximize, no resizing, and its own
    taskbar button so it can be minimized and brought back."""
    win.resizable(False, False)
    if not IS_WIN:
        return
    try:
        import ctypes

        u = ctypes.WinDLL("user32")
        u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        hwnd = hwnd_of(win)
        style = u.GetWindowLongW(hwnd, -16)                     # GWL_STYLE
        style = (style | 0x00020000) & ~0x00010000 & ~0x00040000  # +MINIMIZEBOX -MAXIMIZEBOX -THICKFRAME
        u.SetWindowLongW(hwnd, -16, style)
        ex = u.GetWindowLongW(hwnd, -20)                        # GWL_EXSTYLE
        u.SetWindowLongW(hwnd, -20, (ex | 0x00040000) & ~0x00000080)  # +APPWINDOW -TOOLWINDOW
        u.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020)  # FRAMECHANGED
        win.withdraw()      # a new taskbar button only appears after the window is shown again
        win.deiconify()
    except Exception as exc:
        print(f"[ui] window style: {exc}")


def point_on_screen(x: int, y: int) -> bool:
    """Is this point on any monitor? (So a remembered window position isn't off-screen.)"""
    if not IS_WIN:
        return x >= 0 and y >= 0
    try:
        import ctypes
        from ctypes import wintypes

        u = ctypes.WinDLL("user32")
        u.MonitorFromPoint.restype = ctypes.c_void_p
        u.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        return bool(u.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 0))  # MONITOR_DEFAULTTONULL
    except Exception:
        return False
