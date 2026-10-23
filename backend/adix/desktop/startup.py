from pathlib import Path
import sys
from typing import Any

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE_NAME = "ADIX"


class StartupManager:
    """Manages Windows login autostart via HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run."""

    def __init__(self, workspace_root: Path | None = None):
        if workspace_root is None:
            # Default to workspace root (2 levels up from backend/adix/desktop)
            self.workspace_root = Path(__file__).resolve().parent.parent.parent.parent
        else:
            self.workspace_root = Path(workspace_root).resolve()

    def is_supported(self) -> bool:
        return sys.platform == "win32"

    def get_target_command(self) -> str:
        """Generates the background launch command string for Windows login startup."""
        start_script = self.workspace_root / "scripts" / "start.ps1"
        if start_script.is_file():
            # Use PowerShell hidden window background launch
            return (
                f'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden '
                f'-File "{start_script}" -NoBrowser'
            )
        start_cmd = self.workspace_root / "Start-ADIX.cmd"
        if start_cmd.is_file():
            return f'"{start_cmd}"'

        venv_python = self.workspace_root / ".venv" / "Scripts" / "python.exe"
        run_script = self.workspace_root / "scripts" / "run.py"
        if venv_python.is_file() and run_script.is_file():
            return f'"{venv_python}" "{run_script}" --no-browser'

        return f'python "{self.workspace_root / "scripts" / "run.py"}" --no-browser'

    def get_status(self) -> dict[str, Any]:
        """Reads the current autostart status from the Windows registry."""
        target_command = self.get_target_command()
        if not self.is_supported():
            return {
                "available": False,
                "enabled": False,
                "command": None,
                "target_command": target_command,
                "registry_key": f"HKCU\\{RUN_KEY_PATH}",
                "reason": "Windows-only registry autostart",
            }

        import winreg

        enabled = False
        current_command = None

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
                try:
                    val, _ = winreg.QueryValueEx(key, RUN_VALUE_NAME)
                    current_command = val
                    enabled = True
                except FileNotFoundError:
                    enabled = False
        except Exception as exc:
            return {
                "available": False,
                "enabled": False,
                "command": None,
                "target_command": target_command,
                "registry_key": f"HKCU\\{RUN_KEY_PATH}",
                "reason": f"Registry read error: {exc}",
            }

        return {
            "available": True,
            "enabled": enabled,
            "command": current_command,
            "target_command": target_command,
            "registry_key": f"HKCU\\{RUN_KEY_PATH}",
            "matches_target": bool(current_command and current_command.strip() == target_command.strip()),
        }

    def set_autostart(self, enabled: bool) -> dict[str, Any]:
        """Enables or disables autostart in the Windows registry."""
        if not self.is_supported():
            return {
                "success": False,
                "error": "Windows platform required for registry autostart.",
                "status": self.get_status(),
            }

        import winreg

        target_command = self.get_target_command()

        try:
            if enabled:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
                    winreg.SetValueEx(key, RUN_VALUE_NAME, 0, winreg.REG_SZ, target_command)
            else:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
                    try:
                        winreg.DeleteValue(key, RUN_VALUE_NAME)
                    except FileNotFoundError:
                        pass
            return {
                "success": True,
                "status": self.get_status(),
            }
        except Exception as exc:
            return {
                "success": False,
                "error": str(exc),
                "status": self.get_status(),
            }
