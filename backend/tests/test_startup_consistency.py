from unittest.mock import MagicMock
import importlib.util
import sys

import pytest

from adix.services import startup


def test_startup_preference_uses_supported_launcher_flags_and_single_key(monkeypatch):
    registry = MagicMock()
    monkeypatch.setitem(sys.modules, "winreg", registry)
    monkeypatch.setattr(sys, "platform", "win32")
    # Load just this implementation under a test module name; the suite's normal
    # registry sink stays installed for every application/service fixture.
    spec = importlib.util.spec_from_file_location("adix.services._startup_fixture", startup.__file__)
    implementation = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(implementation)
    assert implementation.set_windows_run_registry(True, minimized=True)
    args = registry.SetValueEx.call_args.args
    assert args[1] == "ADIX"
    assert "--minimized" not in args[-1]
    assert "-NoBrowser" in args[-1]


def test_failed_registry_write_is_not_saved_as_enabled(tmp_path, monkeypatch):
    path = tmp_path / "startup.json"
    monkeypatch.setattr(startup, "get_preferences_path", lambda: path)
    monkeypatch.setattr(startup, "check_windows_run_registry", lambda: False)
    monkeypatch.setattr(startup, "set_windows_run_registry", lambda **_kwargs: False)
    with pytest.raises(RuntimeError):
        startup.save_startup_preferences({"start_on_boot": True})
    assert not path.exists()
