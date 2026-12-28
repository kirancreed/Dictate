"""Windows shortcuts: Start menu, desktop, and "start with Windows". No CMD window is shown,
because the shortcuts run pythonw.exe (Python without a console)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
NAME = "Dictate"


def _pythonw() -> Path:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return w if w.exists() else exe


def _folders() -> dict[str, Path]:
    appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    programs = appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    return {
        "startup": programs / "Startup",
        "startmenu": programs,
        "desktop": Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop",
    }


def _icon_location() -> str:
    try:
        from dictate.ui.glyph import ensure_icon_file

        ico = ensure_icon_file()
        if ico:
            return f"{ico},0"
    except Exception as exc:
        print(f"[shortcut] icon: {exc}")
    return "shell32.dll,168"


def _make_shortcut(path: Path, args: str = "-m dictate") -> None:
    def q(s) -> str:
        return "'" + str(s).replace("'", "''") + "'"

    ps = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut(" + q(path) + ");"
        f"$s.TargetPath = {q(_pythonw())};"
        f"$s.Arguments = {q(args)};"
        f"$s.WorkingDirectory = {q(APP_DIR)};"
        "$s.Description = 'Voice dictation: hold or double-tap your hotkey and speak';"
        f"$s.IconLocation = {q(_icon_location())};"
        "$s.Save()"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                   check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def shortcut_path(where: str) -> Path:
    return _folders()[where] / f"{NAME}.lnk"


def startup_enabled() -> bool:
    return sys.platform == "win32" and shortcut_path("startup").exists()


def set_startup(on: bool) -> None:
    if sys.platform != "win32":
        print("Start-with-Windows only works on Windows.")
        return
    path = shortcut_path("startup")
    if on:
        _make_shortcut(path)
        print("      Dictate will start by itself when you sign in to Windows.")
    else:
        path.unlink(missing_ok=True)
        print("      Dictate won't start by itself with Windows.")


def install_shortcuts() -> None:
    if sys.platform != "win32":
        print("Shortcuts are only made on Windows.")
        return
    names = {"startmenu": "Start menu", "desktop": "desktop"}
    made = []
    for where in ("startmenu", "desktop"):
        try:
            _make_shortcut(shortcut_path(where))
            made.append(names[where])
        except Exception as exc:
            print(f"      Couldn't add the {names[where]} shortcut ({exc}).")
    if register_app():
        made.append("Installed apps")
    if made:
        print("      Added to the " + (", ".join(made[:-1]) + " and " + made[-1] if len(made) > 1 else made[0]) + ".")


def remove_shortcuts() -> None:
    names_of = {"startmenu": "Start menu", "desktop": "desktop"}
    for where in ("startmenu", "desktop", "startup"):
        p = shortcut_path(where)
        if p.exists():
            p.unlink()
            print(f"      Removed {p.name} ({'start with Windows' if where == 'startup' else names_of[where]}).")
    unregister_app()


# --------------------------------------------------------------------------- Installed apps
# Windows lists an app in Settings > Apps > Installed apps (and Control Panel > Programs) when it
# has a key here. HKEY_CURRENT_USER: no administrator rights needed, and it is only for this user.
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Dictate"


def _folder_kb(folder: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total // 1024


def register_app(model_kb: int | None = None) -> bool:
    """Show Dictate in Installed apps, with its icon, version, size and a working Uninstall."""
    if sys.platform != "win32":
        return False
    try:
        import time
        import winreg

        from dictate import __version__

        if model_kb is None:
            model_kb = _models_kb()
        uninstall = APP_DIR / "uninstall.bat"
        icon = _icon_location().rsplit(",", 1)[0]
        values = {
            "DisplayName": (winreg.REG_SZ, NAME),
            "DisplayVersion": (winreg.REG_SZ, __version__),
            "Publisher": (winreg.REG_SZ, NAME),
            "DisplayIcon": (winreg.REG_SZ, icon),
            "InstallLocation": (winreg.REG_SZ, str(APP_DIR)),
            "InstallDate": (winreg.REG_SZ, time.strftime("%Y%m%d")),
            "UninstallString": (winreg.REG_SZ, f'cmd.exe /c ""{uninstall}" /fromwindows"'),
            "EstimatedSize": (winreg.REG_DWORD, int(_folder_kb(APP_DIR) + model_kb)),
            "NoModify": (winreg.REG_DWORD, 1),
            "NoRepair": (winreg.REG_DWORD, 1),
        }
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            for name, (kind, value) in values.items():
                winreg.SetValueEx(key, name, 0, kind, value)
        return True
    except Exception as exc:
        print(f"      Couldn't add Dictate to Installed apps ({exc}).")
        return False


def unregister_app() -> None:
    if sys.platform != "win32":
        return
    try:
        import winreg

        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY)
        print("      Removed Dictate from Installed apps.")
    except FileNotFoundError:
        pass
    except Exception as exc:
        print(f"      Couldn't remove the Installed apps entry ({exc}).")


def _models_kb(model_dir: str = "") -> int:
    try:
        from dictate import models

        return int(sum(models.size_on_disk_mb(m.key, model_dir) for m in models.MODELS
                       if models.installed(m.key, model_dir)) * 1024)
    except Exception:
        return 0


def _remove_ai(ai_model: str, state_dir: Path) -> None:
    """The AI clean-up model, and Ollama itself if install.bat installed it for Dictate."""
    from dictate.smart import find_ollama

    exe = find_ollama()
    if exe is None:
        return
    no_window = 0x08000000 if sys.platform == "win32" else 0
    try:
        r = subprocess.run([exe, "rm", ai_model], capture_output=True, text=True, timeout=60,
                           creationflags=no_window)
        if r.returncode == 0:
            print("      Removed the AI model.")
    except Exception as exc:
        print(f"      Couldn't remove the AI model ({exc}).")
    if not (state_dir / "ollama-installed-by-dictate").exists():
        return  # Ollama was there before Dictate: leave it
    for name in ("ollama app.exe", "ollama.exe"):  # Ollama must be closed before it can be removed
        try:
            subprocess.run(["taskkill", "/f", "/im", name], capture_output=True, creationflags=no_window)
        except OSError:
            pass
    uninstaller = Path(exe).parent / "unins000.exe"
    try:
        if uninstaller.exists():
            subprocess.run([str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], timeout=300)
        else:
            subprocess.run(["winget", "uninstall", "-e", "--id", "Ollama.Ollama", "--silent"],
                           capture_output=True, timeout=300, creationflags=no_window)
        print("      Removed Ollama.")
    except Exception as exc:
        print(f"      Couldn't remove Ollama ({exc}).")


def uninstall(model_dir: str = "", ai_model: str = "gemma4:e4b") -> None:
    """Everything except the Dictate folder itself (uninstall.bat deletes that afterwards):
    shortcuts, start with Windows, the Installed apps entry, the downloaded speech models,
    the AI model (and Ollama, if Dictate installed it), and Dictate's small state folder."""
    import shutil

    remove_shortcuts()
    try:
        _remove_ai(ai_model, Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache")) / "dictate")
    except Exception as exc:
        print(f"      Couldn't remove the AI model ({exc}).")
    try:
        from dictate import models

        for m in models.MODELS:
            if models.installed(m.key, model_dir) or models.repo_dir(m.key, model_dir).exists():
                try:
                    models.delete(m.key, model_dir)
                    print("      Removed the speech model.")
                except Exception as exc:
                    print(f"      Couldn't remove the speech model ({exc}).")
    except Exception as exc:
        print(f"      Couldn't remove the speech model ({exc}).")
    state_dir = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".cache")) / "dictate"
    if state_dir.exists():
        shutil.rmtree(state_dir, ignore_errors=True)
        print("      Removed Dictate's settings.")


def relaunch() -> None:
    """Start a fresh copy (used by Restart in the tray menu)."""
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen([str(_pythonw()), "-m", "dictate", "--wait-for-old"] + _passthrough_args(),
                     cwd=str(APP_DIR), creationflags=flags, close_fds=True)


def _passthrough_args() -> list[str]:
    args = sys.argv[1:]
    return [a for a in args if a != "--wait-for-old"]
