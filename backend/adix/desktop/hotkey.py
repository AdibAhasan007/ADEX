import ctypes
from ctypes import wintypes
import logging
import sys
import threading
import time
from typing import Any, Callable

logger = logging.getLogger("adix.desktop.hotkey")

# Windows Modifiers for RegisterHotKey
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

# Virtual Key Codes
VK_MAP = {
    "SPACE": 0x20,
    "RETURN": 0x0D,
    "ESCAPE": 0x1B,
    "F1": 0x70,
    "F2": 0x71,
    "F3": 0x72,
    "F4": 0x73,
    "F5": 0x74,
    "F6": 0x75,
    "F7": 0x76,
    "F8": 0x77,
    "F9": 0x78,
    "F10": 0x79,
    "F11": 0x7A,
    "F12": 0x7B,
}


class GlobalHotkeyManager:
    """Manages system-wide Windows global hotkeys for ADIX (e.g. summoning overlay, PTT, stop)."""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self._is_windows = sys.platform == "win32"
        self._hotkeys: dict[int, dict[str, Any]] = {}
        self._id_counter = 100
        self._running = False
        self._thread: threading.Thread | None = None
        self._last_triggered: dict[str, Any] | None = None
        self._callbacks: dict[str, list[Callable[[], None]]] = {}

        # Default system shortcuts
        self._default_configs = [
            {
                "id": "toggle_overlay",
                "label": "Toggle Floating Assistant Overlay",
                "modifiers": ["WIN", "ALT"],
                "key": "A",
                "action": "overlay_toggle",
            },
            {
                "id": "push_to_talk",
                "label": "Instant Push-to-Talk Voice Command",
                "modifiers": ["CTRL", "ALT"],
                "key": "SPACE",
                "action": "voice_ptt",
            },
            {
                "id": "toggle_dictation",
                "label": "Toggle Dictation Mode",
                "modifiers": ["CTRL", "ALT"],
                "key": "D",
                "action": "dictate_toggle",
            },
            {
                "id": "emergency_stop",
                "label": "Emergency Physical Stop",
                "modifiers": ["CTRL", "ALT"],
                "key": "S",
                "action": "physical_stop",
            },
        ]

        self._initialize_defaults()

    def _parse_vk(self, key_str: str) -> int:
        upper = key_str.upper()
        if upper in VK_MAP:
            return VK_MAP[upper]
        if len(upper) == 1:
            return ord(upper)
        return 0

    def _parse_modifiers(self, mods: list[str]) -> int:
        flag = MOD_NOREPEAT
        for m in mods:
            m_up = m.upper()
            if m_up in ("WIN", "WINDOWS", "SUPER"):
                flag |= MOD_WIN
            elif m_up in ("CTRL", "CONTROL"):
                flag |= MOD_CONTROL
            elif m_up in ("ALT", "MENU"):
                flag |= MOD_ALT
            elif m_up in ("SHIFT",):
                flag |= MOD_SHIFT
        return flag

    def _initialize_defaults(self) -> None:
        for conf in self._default_configs:
            self.register_hotkey(
                shortcut_id=conf["id"],
                label=conf["label"],
                modifiers=conf["modifiers"],
                key=conf["key"],
                action=conf["action"],
            )

    def register_hotkey(
        self,
        shortcut_id: str,
        label: str,
        modifiers: list[str],
        key: str,
        action: str,
        callback: Callable[[], None] | None = None,
    ) -> int:
        """Registers a hotkey definition."""
        # Check if already registered
        for num_id, data in list(self._hotkeys.items()):
            if data["shortcut_id"] == shortcut_id:
                data["label"] = label
                data["modifiers"] = modifiers
                data["key"] = key
                data["action"] = action
                if callback:
                    self.subscribe(shortcut_id, callback)
                return num_id

        self._id_counter += 1
        num_id = self._id_counter
        vk = self._parse_vk(key)
        mod_flags = self._parse_modifiers(modifiers)

        self._hotkeys[num_id] = {
            "num_id": num_id,
            "shortcut_id": shortcut_id,
            "label": label,
            "modifiers": modifiers,
            "key": key.upper(),
            "vk": vk,
            "mod_flags": mod_flags,
            "action": action,
            "active": False,
        }

        if callback:
            self.subscribe(shortcut_id, callback)

        return num_id

    def subscribe(self, shortcut_id: str, callback: Callable[[], None]) -> None:
        """Subscribes a callback to a specific shortcut action."""
        if shortcut_id not in self._callbacks:
            self._callbacks[shortcut_id] = []
        if callback not in self._callbacks[shortcut_id]:
            self._callbacks[shortcut_id].append(callback)

    def trigger(self, shortcut_id: str) -> dict[str, Any]:
        """Manually triggers a hotkey action (used by API, tests, or desktop listener)."""
        target = None
        for data in self._hotkeys.values():
            if data["shortcut_id"] == shortcut_id:
                target = data
                break

        if not target:
            return {"success": False, "error": f"Shortcut '{shortcut_id}' not found"}

        now = time.time()
        self._last_triggered = {
            "shortcut_id": shortcut_id,
            "action": target["action"],
            "timestamp": now,
        }

        # Invoke callbacks
        callbacks = self._callbacks.get(shortcut_id, [])
        for cb in callbacks:
            try:
                cb()
            except Exception as e:
                logger.error(f"Error executing callback for hotkey '{shortcut_id}': {e}")

        return {
            "success": True,
            "shortcut_id": shortcut_id,
            "action": target["action"],
            "label": target["label"],
            "timestamp": now,
        }

    def start_listener(self) -> bool:
        """Starts the background Windows message loop listener if on Windows."""
        if not self._is_windows or not self.enabled:
            return False

        if self._running:
            return True

        self._running = True
        self._thread = threading.Thread(target=self._listener_worker, daemon=True, name="ADIX-GlobalHotkeyListener")
        self._thread.start()
        return True

    def stop_listener(self) -> None:
        """Stops the global hotkey listener and unregisters shortcuts."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.5)
        self._thread = None

    def _listener_worker(self) -> None:
        """Windows thread message loop for RegisterHotKey."""
        user32 = ctypes.windll.user32

        # Register hotkeys on this thread
        for num_id, data in self._hotkeys.items():
            try:
                res = user32.RegisterHotKey(None, num_id, data["mod_flags"], data["vk"])
                data["active"] = bool(res)
            except Exception as e:
                logger.debug(f"Could not register hotkey {data['shortcut_id']}: {e}")
                data["active"] = False

        msg = wintypes.MSG()
        while self._running:
            try:
                # PM_REMOVE = 0x0001
                if user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0x0001):
                    # WM_HOTKEY = 0x0312
                    if msg.message == 0x0312:
                        hotkey_id = msg.wParam
                        if hotkey_id in self._hotkeys:
                            sc_id = self._hotkeys[hotkey_id]["shortcut_id"]
                            self.trigger(sc_id)
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
                time.sleep(0.02)
            except Exception as err:
                logger.debug(f"Error in hotkey loop: {err}")
                time.sleep(0.1)

        # Unregister all hotkeys on exit
        for num_id, data in self._hotkeys.items():
            try:
                user32.UnregisterHotKey(None, num_id)
                data["active"] = False
            except Exception:
                pass

    def get_status(self) -> dict[str, Any]:
        """Returns the full status and configuration of global hotkeys."""
        shortcuts_list = []
        for data in self._hotkeys.values():
            combo = "+".join(data["modifiers"] + [data["key"]])
            shortcuts_list.append({
                "id": data["shortcut_id"],
                "label": data["label"],
                "combination": combo,
                "action": data["action"],
                "active": data["active"],
            })

        return {
            "supported": self._is_windows,
            "enabled": self.enabled,
            "listening": self._running,
            "shortcuts": shortcuts_list,
            "last_triggered": self._last_triggered,
        }
