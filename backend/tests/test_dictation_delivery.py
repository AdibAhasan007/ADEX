import ctypes
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from adix.desktop.dictation import DictationManager


@pytest.fixture
def native(monkeypatch):
    user32 = SimpleNamespace(SendInput=Mock(return_value=2), GetForegroundWindow=Mock(return_value=123))
    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(user32=user32), raising=False)
    manager = DictationManager()
    manager.is_windows = True
    monkeypatch.setattr(manager, "get_active_window", lambda: {"hwnd": 123, "title": "Editor"})
    return manager, user32


@pytest.mark.parametrize("text", ["a", "\n"])
def test_native_input_failure_is_reported(native, text):
    manager, user32 = native
    user32.SendInput.return_value = 0
    result = manager.type_unicode_text(text, delay_between_chars_s=0)
    assert result["success"] is False
    assert result["chars_typed"] == 0


def test_non_bmp_character_uses_utf16_surrogate_pairs(native):
    manager, user32 = native
    events = []

    def capture(count, inputs, _size):
        events.extend(inputs[i].union.ki.wScan for i in range(count))
        return count

    user32.SendInput.side_effect = capture
    assert manager.type_unicode_text("😀", delay_between_chars_s=0)["success"] is True
    assert events == [0xD83D, 0xD83D, 0xDE00, 0xDE00]


def test_unspecified_target_still_aborts_on_focus_change(native):
    manager, user32 = native
    user32.GetForegroundWindow.return_value = 999
    result = manager.type_unicode_text("abc", delay_between_chars_s=0)
    assert result["success"] is False
    assert result["chars_typed"] == 0
    user32.SendInput.assert_not_called()


def test_stop_interrupts_native_delivery_before_next_character(native):
    manager, user32 = native

    def send(count, inputs, size):
        manager.stop()
        return count

    user32.SendInput.side_effect = send
    result = manager.type_unicode_text("abc", delay_between_chars_s=0)
    assert result["success"] is False
    assert result["chars_typed"] == 1
    assert "stop" in result["reason"].lower()
    assert user32.SendInput.call_count == 1


def test_simultaneous_native_delivery_cannot_interleave(native):
    manager, user32 = native
    overlap = []

    def send(count, inputs, size):
        overlap.append(manager.type_unicode_text("other", delay_between_chars_s=0))
        return count

    user32.SendInput.side_effect = send
    assert manager.type_unicode_text("a", delay_between_chars_s=0)["success"]
    assert len(overlap) == 1
    assert not overlap[0]["success"]
    assert overlap[0]["chars_typed"] == 0


@pytest.mark.parametrize("delay", [float("nan"), float("inf"), -1, 1, "slow", True])
def test_invalid_native_delay_is_rejected_before_input(native, delay):
    manager, user32 = native
    result = manager.type_unicode_text("abc", delay_between_chars_s=delay)
    assert not result["success"]
    user32.SendInput.assert_not_called()
