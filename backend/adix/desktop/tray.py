from typing import Any
import webbrowser

from .notifications import DesktopNotifier
from .startup import StartupManager


class TraySupervisor:
    """Oversees background desktop lifecycle, system tray integration, and quick actions."""

    def __init__(
        self,
        dashboard_url: str = "http://127.0.0.1:8765",
        startup_manager: StartupManager | None = None,
        notifier: DesktopNotifier | None = None,
    ):
        self.dashboard_url = dashboard_url
        self.startup_manager = startup_manager or StartupManager()
        self.notifier = notifier or DesktopNotifier()
        self._running = True

    def is_tray_supported(self) -> bool:
        """Checks if pystray or desktop GUI backend is available."""
        try:
            import pystray  # noqa: F401
            return True
        except ImportError:
            return False

    def get_status(self) -> dict[str, Any]:
        """Returns the full desktop integration status."""
        autostart_status = self.startup_manager.get_status()
        return {
            "service_running": self._running,
            "dashboard_url": self.dashboard_url,
            "tray_supported": self.is_tray_supported(),
            "autostart": autostart_status,
            "actions": [
                {"id": "open_dashboard", "label": "Open Dashboard", "enabled": True},
                {"id": "toggle_arm", "label": "Toggle Voice Arming", "enabled": True},
                {"id": "emergency_stop", "label": "Emergency Physical Stop", "enabled": True},
                {"id": "toggle_autostart", "label": "Toggle Start with Windows", "enabled": autostart_status.get("available", False)},
            ],
        }

    def execute_action(self, action_id: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Executes a desktop tray action."""
        context = context or {}

        if action_id == "open_dashboard":
            webbrowser.open(self.dashboard_url)
            return {"action": action_id, "success": True, "message": f"Opened {self.dashboard_url}"}

        if action_id == "toggle_autostart":
            current = self.startup_manager.get_status().get("enabled", False)
            res = self.startup_manager.set_autostart(not current)
            return {
                "action": action_id,
                "success": res.get("success", False),
                "enabled": not current,
                "status": res.get("status"),
            }

        if action_id == "emergency_stop":
            # Return action intent so app.state.capture / runner can handle
            return {"action": action_id, "success": True, "message": "Emergency physical stop triggered."}

        if action_id == "toggle_arm":
            return {"action": action_id, "success": True, "message": "Voice arming toggled."}

        return {"action": action_id, "success": False, "error": f"Unknown tray action: {action_id}"}
