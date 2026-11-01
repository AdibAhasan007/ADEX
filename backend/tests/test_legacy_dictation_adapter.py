"""The legacy facade must share native delivery checks, never simulate success."""

from unittest.mock import Mock

from adix.services.dictation import DictationManager


def test_unsupported_platform_does_not_count_or_claim_delivery(monkeypatch):
    monkeypatch.setattr("sys.platform", "linux")
    manager = DictationManager()
    result = manager.inject_text("বাংলা fixture")
    assert result["success"] is False
    assert result["chars"] == 0
    assert manager.total_chars_injected == 0
    assert manager.last_text == ""


def test_legacy_facade_uses_shared_native_delivery_and_counts_only_delivered_text():
    native = Mock()
    native.get_active_window.return_value = {"supported": True, "hwnd": 123, "title": "Fixture editor"}
    native.type_unicode_text.return_value = {"success": False, "chars_typed": 2, "reason": "Focus changed"}
    manager = DictationManager(native=native)
    assert manager.start_dictation()["status"] == "active"
    result = manager.inject_text("ABCD")
    assert result["success"] is False
    assert result["chars"] == 2
    assert manager.total_chars_injected == 2
    assert manager.last_text == "AB"
    native.type_unicode_text.assert_called_once_with("ABCD", target_hwnd=123)


def test_paused_or_stopped_legacy_dictation_never_injects():
    native = Mock()
    native.get_active_window.return_value = {"supported": True, "hwnd": 123, "title": "Fixture editor"}
    manager = DictationManager(native=native)
    manager.start_dictation()
    manager.pause_dictation()
    assert not manager.inject_text("fixture")["success"]
    manager.stop_dictation()
    assert not manager.inject_text("fixture")["success"]
    native.type_unicode_text.assert_not_called()


def test_facade_cannot_resume_without_a_started_session():
    manager = DictationManager()
    assert manager.resume_dictation()["status"] == "inactive"
    assert manager.is_active is False
