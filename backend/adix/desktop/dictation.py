"""Windows native application dictation engine for ADIX.

Directly injects owner-verified dictated text (both Bengali and English Unicode)
into the currently active, focused Windows application using user32.SendInput,
with active window tracking and focus-change pause protection.
"""

from __future__ import annotations

import ctypes
import math
import os
import sys
import threading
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
        self._delivery_lock = threading.Lock()
        self._stop_delivery = threading.Event()

    def stop(self) -> bool:
        self._stop_delivery.set()
        return self._delivery_lock.locked()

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
            user32.GetForegroundWindow.restype = wintypes.HWND
            user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
            user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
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
        if (
            not isinstance(text, str) or len(text) > 4000
            or type(delay_between_chars_s) not in (int, float)
            or not math.isfinite(delay_between_chars_s)
            or not 0 <= delay_between_chars_s <= 0.1
        ):
            return {"success": False, "chars_typed": 0, "reason": "Use bounded text and a finite input delay between 0 and 0.1 seconds."}
        if not self._delivery_lock.acquire(blocking=False):
            return {"success": False, "chars_typed": 0, "reason": "Native dictation is already running."}
        try:
            self._stop_delivery.clear()
            return self._type_unicode_text(text, target_hwnd, delay_between_chars_s)
        finally:
            self._delivery_lock.release()

    def _type_unicode_text(self, text, target_hwnd, delay_between_chars_s):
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

        # Check for sensitive / password windows
        active_title_lower = (active.get("title") or "").lower()
        blocked_keywords = ["password", "credential", "keepass", "1password", "bitwarden", "lastpass", "pin", "windows security"]
        if any(kw in active_title_lower for kw in blocked_keywords):
            return {
                "success": False,
                "paused_on_focus_change": False,
                "reason": f"Target window '{active.get('title')}' is identified as a sensitive credential dialog. Dictation blocked for security.",
                "chars_typed": 0,
                "target_window": active.get("title"),
            }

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
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
        user32.SendInput.restype = wintypes.UINT
        target_hwnd = target_hwnd or current_hwnd
        if not target_hwnd:
            return {"success": False, "chars_typed": 0, "reason": "No focused target window is available."}
        chars_typed = 0

        for char in text:
            if self._stop_delivery.is_set():
                return {"success": False, "chars_typed": chars_typed, "reason": "Native dictation stopped."}
            # Bind even an implicit target and check before every character.
            if target_hwnd:
                cur = user32.GetForegroundWindow()
                if cur != target_hwnd:
                    return {
                        "success": False,
                        "paused_on_focus_change": True,
                        "reason": "Foreground focus changed during dictation. Paused.",
                        "chars_typed": chars_typed,
                    }

            # Handle Enter/Newline
            if char == "\n":
                if not self._send_virtual_key(0x0D):
                    return {"success": False, "chars_typed": chars_typed, "reason": "Windows rejected native text input."}
                chars_typed += 1
                continue

            # SendInput accepts UTF-16 code units, not Unicode code points.
            try:
                encoded = char.encode("utf-16-le")
            except UnicodeEncodeError:
                return {"success": False, "chars_typed": chars_typed, "reason": "Text contains invalid Unicode."}
            inputs = []
            for offset in range(0, len(encoded), 2):
                unit = int.from_bytes(encoded[offset:offset + 2], "little")
                for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
                    event = INPUT()
                    event.type = INPUT_KEYBOARD
                    event.union.ki.wScan = unit
                    event.union.ki.dwFlags = flags
                    inputs.append(event)
            events = (INPUT * len(inputs))(*inputs)
            if user32.SendInput(len(inputs), events, ctypes.sizeof(INPUT)) != len(inputs):
                return {"success": False, "chars_typed": chars_typed, "reason": "Windows rejected or only partially delivered native text input."}
            chars_typed += 1

            if delay_between_chars_s > 0:
                self._stop_delivery.wait(delay_between_chars_s)

        return {
            "success": True,
            "chars_typed": chars_typed,
            "target_window": active.get("title"),
            "hwnd": current_hwnd,
        }

    def _send_virtual_key(self, vk_code: int) -> bool:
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
        return user32.SendInput(2, events, ctypes.sizeof(INPUT)) == 2
