"""Per-user Windows startup registration for the visible A.R.G.U.S. app."""
import os
import subprocess
import sys
from pathlib import Path

APP_NAME = "ARGUS"


def _command():
    executable = Path(sys.executable)
    if executable.name.lower() == "python.exe":
        candidate = executable.with_name("pythonw.exe")
        if candidate.exists():
            executable = candidate
    if getattr(sys, "frozen", False):
        return subprocess.list2cmdline([str(executable)])
    entry = Path(__file__).resolve().with_name("main.py")
    return subprocess.list2cmdline([str(executable), str(entry)])


def set_startup_enabled(enabled=True):
    if os.name != "nt":
        return False
    import winreg
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
    return True
