from typing import Any
import time


class OverlayManager:
    """Manages the state and appearance of the ADIX desktop floating assistant overlay."""

    def __init__(self, visible: bool = False, mode: str = "compact_orb"):
        self.visible = visible
        self.mode = mode  # "compact_orb" | "voice_hud" | "dock"
        self.pin_to_top = True
        self.position = {"x": 40, "y": 40}
        self.last_interaction_time = time.time()
        self._listeners: list[Any] = []

    def toggle(self) -> bool:
        """Toggles overlay visibility."""
        self.visible = not self.visible
        self.last_interaction_time = time.time()
        return self.visible

    def set_visibility(self, visible: bool) -> None:
        """Sets overlay visibility."""
        self.visible = visible
        self.last_interaction_time = time.time()

    def set_mode(self, mode: str) -> str:
        """Sets the overlay presentation mode."""
        if mode in ("compact_orb", "voice_hud", "dock"):
            self.mode = mode
        return self.mode

    def set_position(self, x: int, y: int) -> dict[str, int]:
        """Sets the screen coordinates of the floating overlay."""
        self.position = {"x": max(0, x), "y": max(0, y)}
        return self.position

    def set_pin_to_top(self, pin: bool) -> bool:
        """Toggles pin-to-top (always-on-top) behavior."""
        self.pin_to_top = pin
        return self.pin_to_top

    def get_state(self) -> dict[str, Any]:
        """Returns the full state of the floating overlay."""
        return {
            "visible": self.visible,
            "mode": self.mode,
            "pin_to_top": self.pin_to_top,
            "position": self.position,
            "last_interaction": self.last_interaction_time,
        }
