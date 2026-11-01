import json
import sys
from pathlib import Path
from typing import Any, Dict

from ..ai.persistence import atomic_write
from ..desktop.startup import RUN_VALUE_NAME, StartupManager

STARTUP_KEY_NAME = RUN_VALUE_NAME
REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


def get_runtime_dir() -> Path:
    from ..ai.config import data_root
    base = data_root()
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_preferences_path() -> Path:
    return get_runtime_dir() / "startup_preferences.json"


def load_startup_preferences() -> Dict[str, Any]:
    pref_file = get_preferences_path()
    defaults = {
        "start_on_boot": False,
        "start_minimized": True,
        "start_listening": False,
        "show_notification": True,
        "is_registered_in_windows": False,
    }
    if pref_file.is_file():
        try:
            with open(pref_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                defaults.update(data)
        except Exception:
            pass

    # Verify actual Windows registry status if on Windows
    defaults["is_registered_in_windows"] = check_windows_run_registry()
    # Synchronize preference with registry
    if defaults["is_registered_in_windows"]:
        defaults["start_on_boot"] = True
    return defaults


def save_startup_preferences(prefs: Dict[str, Any]) -> Dict[str, Any]:
    if prefs.get("start_listening"):
        raise ValueError("Automatic listening is unavailable until trusted per-utterance authorization is implemented.")
    current = load_startup_preferences()
    current.update(prefs)

    # Apply to Windows registry
    start_on_boot = current.get("start_on_boot", False)
    minimized = current.get("start_minimized", True)
    if "start_on_boot" in prefs or ("start_minimized" in prefs and start_on_boot):
        if not set_windows_run_registry(enable=start_on_boot, minimized=minimized):
            raise RuntimeError("Windows startup registration failed. Preferences were not saved.")

    current["is_registered_in_windows"] = check_windows_run_registry()

    pref_file = get_preferences_path()
    atomic_write(pref_file, json.dumps(current, indent=2).encode("utf-8"))

    return current


def get_launcher_path() -> str:
    return StartupManager().get_target_command()


def check_windows_run_registry() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_READ) as key:
            try:
                _val, _type = winreg.QueryValueEx(key, STARTUP_KEY_NAME)
                return True
            except FileNotFoundError:
                return False
    except Exception:
        return False


def set_windows_run_registry(enable: bool, minimized: bool = True) -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enable:
                cmd = get_launcher_path()
                if not minimized:
                    cmd = cmd.replace(" -NoBrowser", "").replace(" --no-browser", "")
                winreg.SetValueEx(key, STARTUP_KEY_NAME, 0, winreg.REG_SZ, cmd)
                try:
                    winreg.DeleteValue(key, "ADIX_Assistant")
                except FileNotFoundError:
                    pass
                return True
            else:
                try:
                    winreg.DeleteValue(key, STARTUP_KEY_NAME)
                except FileNotFoundError:
                    pass
                try:
                    winreg.DeleteValue(key, "ADIX_Assistant")
                except FileNotFoundError:
                    pass
                return True
    except Exception:
        return False
