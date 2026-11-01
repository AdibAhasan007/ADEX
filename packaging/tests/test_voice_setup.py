"""Voice dependency restore command contracts; never install or load a real model."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def source_fixtures(root):
    root.mkdir(parents=True, exist_ok=True)
    (root / "requirements-lock.txt").write_text("fixture", encoding="utf-8")
    for name in ("descriptinc-audiotools-348ebf2", "huggingface-parler-tts-d108732"):
        source = root / "vendor" / name / "setup.py"
        source.parent.mkdir(parents=True)
        source.write_text("fixture", encoding="utf-8")


@pytest.fixture
def voice_setup(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("adix_voice_setup", ROOT / "scripts/setup-selected-voices.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_restore_uses_voice_lock_and_disables_unpinned_vendor_dependencies(voice_setup, tmp_path, monkeypatch):
    root = tmp_path / "new location" / "Voice"
    python = root / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    python.parent.mkdir(parents=True)
    python.touch()
    source_fixtures(root)
    calls = []
    monkeypatch.setattr(voice_setup.subprocess, "run", lambda command, **kwargs: calls.append((command, kwargs)))

    assert voice_setup.restore_runtime(root) == python
    assert len(calls) == 3
    assert all(command[0] == str(python) for command, _ in calls)
    assert "setuptools==78.1.0" in calls[0][0]
    assert "--no-deps" in calls[1][0]
    assert "--no-build-isolation" in calls[1][0]
    assert calls[1][0][-2:] == ["-r", str(root / "requirements-lock.txt")]
    assert all(options["cwd"] == root.parent and options["check"] for _, options in calls)
    assert calls[2][0][-2:] == ["pip", "check"]


def test_restore_stops_on_dependency_failure(voice_setup, tmp_path, monkeypatch):
    root = tmp_path / "Voice"
    source_fixtures(root)
    monkeypatch.setattr(voice_setup.venv, "EnvBuilder", lambda **kwargs: type("Builder", (), {"create": lambda self, path: None})())

    def failed(command, **kwargs):
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(voice_setup.subprocess, "run", failed)
    with pytest.raises(subprocess.CalledProcessError):
        voice_setup.restore_runtime(root)


def test_restore_rejects_missing_source_lock_before_creating_environment(voice_setup, tmp_path, monkeypatch):
    monkeypatch.setattr(voice_setup.venv, "EnvBuilder", lambda **kwargs: pytest.fail("Unexpected environment write"))
    with pytest.raises(FileNotFoundError, match="requirements-lock"):
        voice_setup.restore_runtime(tmp_path / "Voice")
