"""Turns an installer step's error output into one plain sentence. Used by install.bat:

    python setup\\explain.py <step> <log file>

Standard library only, so it works even when Dictate's own folder is broken.
"""
from __future__ import annotations

import re
import sys


def plain_error(step: str, output: str) -> str:
    t = output.lower()
    if step == "model" and not t.strip():
        return ("The speech model couldn't be downloaded. Check your internet connection, turn off any VPN "
                "that blocks downloads, make sure at least 2 GB of disk space is free, then run install.bat again.")
    if step == "ai" and not t.strip():
        return ("The AI model couldn't be downloaded. Check your internet connection, turn off any VPN that "
                "blocks downloads, make sure at least 15 GB of disk space is free, then run install.bat again.")
    if step == "ai":
        return ("Ollama couldn't be installed. Check your internet connection, or install it yourself from "
                "ollama.com/download, then run install.bat again.")
    if re.search(r"no space left|errno 28|not enough space", t):
        return "Your disk is full. Free up at least 2 GB, then run install.bat again."
    if re.search(r"connectionerror|max retries|getaddrinfo|proxyerror|sslerror|temporary failure|timed out|"
                 r"newconnectionerror|name resolution|connection (was )?(reset|refused|aborted)|"
                 r"localentrynotfound|cannot find the requested files", t):
        return ("The download failed. Check your internet connection. If you're on a VPN or a work network, "
                "try without it, then run install.bat again.")
    if re.search(r"permissionerror|access is denied|winerror 5|winerror 32|being used by another process", t):
        return ("A file is in use. Quit Dictate from its icon near the clock, close any window showing this "
                "folder, then run install.bat again.")
    if re.search(r"resolutionimpossible|no matching distribution|requires-python|could not find a version", t):
        if sys.version_info[:2] >= (3, 14):
            return (f"Some parts aren't available for Python {sys.version_info[0]}.{sys.version_info[1]} yet. "
                    "Install Python 3.13 from python.org (select \"Add python.exe to PATH\") and run install.bat again.")
        return ("Some components couldn't be downloaded, usually because a network blocked them. Turn off "
                "any VPN or try another network, then run install.bat again.")
    if "microsoft visual c++" in t or "vcruntime" in t:
        return ("Windows is missing the free Microsoft Visual C++ Redistributable. Install it from "
                "aka.ms/vs/17/release/vc_redist.x64.exe, then run install.bat again.")
    if step == "venv":
        return "Dictate's Python environment couldn't be created. Run install.bat again. If it fails again, share the lines above."
    return "This step didn't finish. Run install.bat again. If it fails again, share the lines above."


def main() -> None:
    step = sys.argv[1] if len(sys.argv) > 1 else ""
    text = ""
    if len(sys.argv) > 2:
        try:
            with open(sys.argv[2], encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            pass
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if lines:
        print("  Last lines of the error:")
        for ln in lines[-8:]:
            print("    " + ln[:150])
        print()
    print("  What to do: " + plain_error(step, text))


if __name__ == "__main__":
    main()
