"""Compatibility state facade over the shared, checked native dictation engine.

This module does not establish owner identity. Production callers must enforce
the backend utterance gate before passing any text to native delivery.
"""

import sys
from typing import Any

from ..desktop.dictation import DictationManager as NativeDictationManager

BLOCKED_WINDOW_SUBSTRINGS = [
    "password", "credential", "keepass", "1password", "bitwarden",
    "lastpass", "pin", "windows security",
]


class DictationManager:
    def __init__(self, native=None):
        self.native = native if native is not None else NativeDictationManager()
        self.is_active = False
        self.is_paused = False
        self.total_chars_injected = 0
        self.last_target_app = "None"
        self.last_text = ""
        self._target_hwnd = None

    def get_active_window_info(self) -> dict[str, Any]:
        info = self.native.get_active_window()
        title = info.get("title") or "No foreground window"
        return {
            **info, "title": title,
            "is_sensitive": any(word in title.lower() for word in BLOCKED_WINDOW_SUBSTRINGS),
        }

    def start_dictation(self) -> dict[str, Any]:
        self.is_active = False
        self.is_paused = False
        self._target_hwnd = None
        info = self.get_active_window_info()
        self.last_target_app = info["title"]
        if sys.platform != "win32" or not info.get("supported") or not info.get("hwnd") or info.get("is_sensitive"):
            return {"status": "unavailable", "target_app": self.last_target_app, "paused": False}
        self._target_hwnd = info["hwnd"]
        self.is_active = True
        return {"status": "active", "target_app": self.last_target_app, "paused": False}

    def stop_dictation(self) -> dict[str, Any]:
        self.native.stop()
        self.is_active = False
        self.is_paused = False
        self._target_hwnd = None
        return {"status": "stopped", "total_chars_injected": self.total_chars_injected}

    def pause_dictation(self) -> dict[str, Any]:
        self.is_paused = self.is_active
        return {"status": "paused" if self.is_active else "inactive", "is_active": self.is_active}

    def resume_dictation(self) -> dict[str, Any]:
        self.is_paused = False
        return {"status": "active" if self.is_active else "inactive", "is_active": self.is_active}

    def inject_text(self, text: str) -> dict[str, Any]:
        if not isinstance(text, str) or not text:
            return {"success": False, "reason": "empty_text", "chars": 0}
        info = self.get_active_window_info()
        self.last_target_app = info["title"]
        if info.get("is_sensitive"):
            return {"success": False, "reason": "blocked_sensitive_window", "target_app": self.last_target_app, "chars": 0}
        if sys.platform != "win32":
            return {"success": False, "reason": "unsupported_platform", "chars": 0}
        if not self.is_active or self.is_paused:
            return {"success": False, "reason": "paused" if self.is_paused else "inactive", "chars": 0}
        result = self.native.type_unicode_text(text, target_hwnd=self._target_hwnd)
        count = max(0, min(len(text), int(result.get("chars_typed", 0))))
        self.total_chars_injected += count
        self.last_text = text[:count]
        if result.get("paused_on_focus_change"):
            self.is_paused = True
        return {
            "success": bool(result.get("success")), "reason": result.get("reason", ""),
            "method": "windows_sendinput_unicode", "target_app": self.last_target_app,
            "chars": count, "injected_text": self.last_text,
        }


dictation_manager = DictationManager()
