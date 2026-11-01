"""Launch configuration must not activate the isolated service-test bypass."""

import importlib.util
import os
from pathlib import Path
import sys
from unittest.mock import Mock

import pytest
import uvicorn


@pytest.mark.parametrize("inherited", [None, "1"])
def test_source_launcher_does_not_pass_a_test_bypass_to_the_server(tmp_path, monkeypatch, inherited):
    path = Path(__file__).resolve().parents[2] / "scripts" / "run.py"
    spec = importlib.util.spec_from_file_location("source_launcher_fixture", path)
    launcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(launcher)
    ui = tmp_path / "frontend" / "dist"
    ui.mkdir(parents=True)
    (ui / "index.html").write_text("fixture", encoding="utf-8")
    monkeypatch.setattr(launcher, "root", tmp_path)
    monkeypatch.setattr(sys, "argv", ["run.py", "--no-browser"])
    if inherited is None:
        monkeypatch.delenv("ADIX_ALLOW_TEST_BYPASS", raising=False)
    else:
        monkeypatch.setenv("ADIX_ALLOW_TEST_BYPASS", inherited)
    listener = Mock()
    monkeypatch.setattr(launcher.socket, "socket", Mock(return_value=listener))
    observed = []
    server = Mock()
    server.run.side_effect = lambda **_kwargs: observed.append(os.environ.get("ADIX_ALLOW_TEST_BYPASS"))
    monkeypatch.setattr(uvicorn, "Server", Mock(return_value=server))
    assert launcher.main() == 0
    assert observed == [None]
    config = uvicorn.Server.call_args.args[0]
    assert config.workers == 1
    assert config.reload is False
    listener.close.assert_called_once()
