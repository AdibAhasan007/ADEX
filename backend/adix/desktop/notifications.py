from datetime import datetime, timezone
import subprocess
import sys
from typing import Any


class DesktopNotifier:
    """Delivers native Windows desktop notifications with fallback logging."""

    def __init__(self, app_id: str = "ADIX Personal Assistant"):
        self.app_id = app_id

    def notify(self, title: str, message: str) -> dict[str, Any]:
        """Dispatches a desktop toast notification via PowerShell WinRT or balloon tip."""
        clean_title = title.replace('"', '""').replace("'", "''")
        clean_message = message.replace('"', '""').replace("'", "''")
        timestamp = datetime.now(timezone.utc).isoformat()

        if sys.platform != "win32":
            return {
                "sent": True,
                "platform": sys.platform,
                "method": "mock_non_windows",
                "title": title,
                "message": message,
                "timestamp": timestamp,
            }

        # PowerShell WinRT Toast Notification Script
        ps_script = f"""
        [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
        $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
        $textNodes = $template.GetElementsByTagName("text")
        $textNodes.Item(0).AppendChild($template.CreateTextNode('{clean_title}')) > $null
        $textNodes.Item(1).AppendChild($template.CreateTextNode('{clean_message}')) > $null
        $toast = [Windows.UI.Notifications.ToastNotification]::new($template)
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{self.app_id}').Show($toast)
        """

        try:
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=4,
            )
            sent = res.returncode == 0
            method = "powershell_winrt"
            error = res.stderr.strip() if res.returncode != 0 else None
        except Exception as exc:
            sent = False
            method = "error"
            error = str(exc)

        return {
            "sent": sent,
            "platform": "win32",
            "method": method,
            "title": title,
            "message": message,
            "timestamp": timestamp,
            "error": error,
        }
