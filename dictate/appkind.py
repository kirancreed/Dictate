"""Which kind of app you are dictating into, so AI clean-up can match its tone:
chat (casual), email, document (proper sentences), code (change as little as possible)."""
from __future__ import annotations

import sys

CHAT = {"whatsapp", "telegram", "discord", "slack", "signal", "ms-teams", "teams", "msteams",
        "messenger", "skype", "zoom", "element", "viber", "line", "wechat", "instagram"}
EMAIL = {"outlook", "olk", "thunderbird", "hxoutlook", "mailspring", "em client", "mailbird"}
DOCUMENT = {"winword", "wordpad", "soffice", "swriter", "onenote", "notion", "obsidian", "evernote",
            "powerpnt", "notepad", "excel", "acrobat", "googledocs"}
CODE = {"code", "cursor", "windsurf", "devenv", "pycharm64", "idea64", "webstorm64", "sublime_text",
        "notepad++", "windowsterminal", "cmd", "powershell", "pwsh", "conhost", "wt", "mintty", "zed"}
BROWSERS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "browser"}

# Websites in a browser, recognised by the tab title.
WEB = [("chat", ("whatsapp", "telegram", "discord", "slack", "messenger", "microsoft teams", "instagram")),
       ("email", ("gmail", "outlook", "yahoo mail", "proton mail", "inbox")),
       ("document", ("google docs", "word online", "microsoft word", "notion", "confluence")),
       ("code", ("github", "codepen", "replit", "colab"))]


def kind_of(exe: str, title: str = "") -> str:
    """"chat", "email", "document", "code" or "" (anything else)."""
    exe = (exe or "").lower().rsplit("\\", 1)[-1].removesuffix(".exe")
    title = (title or "").lower()
    if exe in BROWSERS:
        for kind, names in WEB:
            if any(n in title for n in names):
                return kind
        return ""
    for kind, names in (("chat", CHAT), ("email", EMAIL), ("document", DOCUMENT), ("code", CODE)):
        if exe in names:
            return kind
    if "whatsapp" in exe or "telegram" in exe:
        return "chat"
    return ""


def window_app(hwnd) -> tuple[str, str]:
    """(program file name, window title) of a window. Windows only; ("", "") elsewhere."""
    if sys.platform != "win32" or not hwnd:
        return "", ""
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32")
        kernel32 = ctypes.WinDLL("kernel32")
        user32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
        user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
        user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)]
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        kernel32.OpenProcess.restype = ctypes.c_void_p
        handle = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        exe = ""
        if handle:
            try:
                size = wintypes.DWORD(1024)
                path = ctypes.create_unicode_buffer(1024)
                kernel32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_wchar_p,
                                                                ctypes.POINTER(wintypes.DWORD)]
                if kernel32.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
                    exe = path.value
            finally:
                kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
                kernel32.CloseHandle(handle)
        if exe.lower().endswith("applicationframehost.exe"):  # Store apps: the title says what it is
            exe = ""
            for name in ("whatsapp", "telegram", "outlook", "mail", "onenote", "teams"):
                if name in title.lower():
                    exe = "outlook" if name == "mail" else name
                    break
        return exe, title
    except Exception:
        return "", ""


def kind_of_window(hwnd) -> str:
    return kind_of(*window_app(hwnd))
