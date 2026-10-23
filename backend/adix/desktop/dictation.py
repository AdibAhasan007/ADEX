"""Windows native application dictation engine for ADIX.

Directly injects owner-verified dictated text (both Bengali and English Unicode)
into the currently active, focused Windows application using user32.SendInput,
with active window tracking and focus-change pause protection.
"""

from __future__ import annotations

import ctypes
import os
import sys
import time
from ctypes import wintypes
from typing import Any, Dict, Optional

# Windows SendInput definitions
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_ulonglong if sys.maxsize > 2**32 else ctypes.c_ulong),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_ulonglong if sys.maxsize > 2**32 else ctypes.c_ulong),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("ki", KEYBDINPUT),
        ("mi", MOUSEINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("union", _INPUT_UNION),
    ]


class DictationManager:
    """Manages active Windows foreground application tracking and text injection."""

    def __init__(self) -> None:
        self.is_windows = os.name == "nt"
        self._last_hwnd: Optional[int] = None
        self._last_title: str = ""

    def get_active_window(self) -> Dict[str, Any]:
        """Returns details about the currently focused foreground window."""
        if not self.is_windows:
            return {
                "supported": False,
                "hwnd": 0,
                "title": "Non-Windows OS",
                "process_id": 0,
            }

        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return {
                    "supported": True,
                    "hwnd": 0,
                    "title": "None",
                    "process_id": 0,
                }

            length = user32.GetWindowTextLengthW(hwnd)
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            title = buffer.value.strip() or "Untitled Window"

            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))

            return {
                "supported": True,
                "hwnd": int(hwnd),
                "title": title,
                "process_id": int(pid.value),
            }
        except Exception as exc:
            return {
                "supported": True,
                "hwnd": 0,
                "title": f"Error: {exc}",
                "process_id": 0,
            }

    def type_unicode_text(
        self,
        text: str,
        target_hwnd: Optional[int] = None,
        delay_between_chars_s: float = 0.005,
    ) -> Dict[str, Any]:
        """Types Unicode text (Bengali/English) into the active window.

        Pauses and aborts if the foreground window changes away from target_hwnd.
        """
        if not self.is_windows:
            return {
                "success": False,
                "reason": "Dictation injection is only supported on Windows.",
                "chars_typed": 0,
            }

        if not text:
            return {
                "success": True,
                "reason": "Empty text provided.",
                "chars_typed": 0,
            }

        active = self.get_active_window()
        current_hwnd = active.get("hwnd", 0)

        # If a specific target window was expected, ensure focus didn't switch
        if target_hwnd and current_hwnd != target_hwnd:
            return {
                "success": False,
                "paused_on_focus_change": True,
                "reason": f"Active window changed from {target_hwnd} to {current_hwnd} ({active.get('title')}). Dictation paused for safety.",
                "chars_typed": 0,
                "target_window": active.get("title"),
            }

        user32 = ctypes.windll.user32
        chars_typed = 0

        for char in text:
            # Re-check focus periodically for longer text (every 10 characters)
            if chars_typed > 0 and chars_typed % 10 == 0 and target_hwnd:
                cur = user32.GetForegroundWindow()
                if cur != target_hwnd:
                    return {
                        "success": False,
                        "paused_on_focus_change": True,
                        "reason": "Foreground focus changed during dictation. Paused.",
                        "chars_typed": chars_typed,
                    }

            code_point = ord(char)

            # Handle Enter/Newline
            if char == "\n":
                self._send_virtual_key(0x0D)  # VK_RETURN
                chars_typed += 1
                continue

            # Key down
            inp_down = INPUT()
            inp_down.type = INPUT_KEYBOARD
            inp_down.union.ki.wVk = 0
            inp_down.union.ki.wScan = code_point
            inp_down.union.ki.dwFlags = KEYEVENTF_UNICODE
            inp_down.union.ki.time = 0
            inp_down.union.ki.dwExtraInfo = 0

            # Key up
            inp_up = INPUT()
            inp_up.type = INPUT_KEYBOARD
            inp_up.union.ki.wVk = 0
            inp_up.union.ki.wScan = code_point
            inp_up.union.ki.dwFlags = KEYEVENTF_UNICODE | KEYEVENTF_KEYUP
            inp_up.union.ki.time = 0
            inp_up.union.ki.dwExtraInfo = 0

            events = (INPUT * 2)(inp_down, inp_up)
            user32.SendInput(2, events, ctypes.sizeof(INPUT))
            chars_typed += 1

            if delay_between_chars_s > 0:
                time.sleep(delay_between_chars_s)

        return {
            "success": True,
            "chars_typed": chars_typed,
            "target_window": active.get("title"),
            "hwnd": current_hwnd,
        }

    def _send_virtual_key(self, vk_code: int) -> None:
        """Sends a single virtual key press and release."""
        user32 = ctypes.windll.user32

        inp_down = INPUT()
        inp_down.type = INPUT_KEYBOARD
        inp_down.union.ki.wVk = vk_code
        inp_down.union.ki.wScan = 0
        inp_down.union.ki.dwFlags = 0
        inp_down.union.ki.time = 0
        inp_down.union.ki.dwExtraInfo = 0

        inp_up = INPUT()
        inp_up.type = INPUT_KEYBOARD
        inp_up.union.ki.wVk = vk_code
        inp_up.union.ki.wScan = 0
        inp_up.union.ki.dwFlags = KEYEVENTF_KEYUP
        inp_up.union.ki.time = 0
        inp_up.union.ki.dwExtraInfo = 0

        events = (INPUT * 2)(inp_down, inp_up)
        user32.SendInput(2, events, ctypes.sizeof(INPUT))
