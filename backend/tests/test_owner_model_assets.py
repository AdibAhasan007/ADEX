"""Pinned model integrity/setup contracts; no model downloads or native inference."""

import hashlib
import io
from pathlib import Path
import runpy
import sys
from unittest.mock import Mock

import pytest


def test_model_contract_is_distinct_from_diagnostic_features():
    from adix.owner import model_assets as assets

    contract = assets.provenance()
    assert assets.EMBEDDING_DIM == contract["embedding_dim"] == 256
    assert contract["sample_rate"] == 16000
    assert contract["model_sha256"] == "5ef208a9da1453335308a6b6f4e6dfbd7e183a38b604de0a57664f45d257fe94"
    contract["embedding_dim"] = 192
    assert assets.provenance()["embedding_dim"] == 256


def test_same_size_and_timestamp_tampering_is_rejected(tmp_path, monkeypatch):
    from adix.owner import model_assets as assets
    import os

    model = tmp_path / "model.onnx"
    model.write_bytes(b"PIN")
    monkeypatch.setattr(assets, "MODEL_BYTES", 3)
    monkeypatch.setattr(assets, "MODEL_SHA256", hashlib.sha256(b"PIN").hexdigest())
    assert assets.validate_model(model)
    stamp = model.stat()
    model.write_bytes(b"BAD")
    os.utime(model, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert not assets.validate_model(model)


def test_model_status_never_grants_owner_authority(tmp_path, monkeypatch):
    from adix.owner import model_assets as assets

    monkeypatch.setattr(assets, "model_path", lambda: tmp_path / "missing.onnx")
    state = assets.inspect_model()
    assert state["authorization_ready"] is False
    assert state["model_valid"] is False


def load_setup(monkeypatch):
    scripts = Path(__file__).resolve().parents[2] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    return runpy.run_path(str(scripts / "setup-owner-model.py"), run_name="adix_owner_setup_fixture")


class Response(io.BytesIO):
    def geturl(self):
        return "https://huggingface.co/fixture"


@pytest.mark.parametrize("content", [b"BAD", b"PINextra", b"PI"])
def test_failed_download_preserves_existing_file(tmp_path, monkeypatch, content):
    module = load_setup(monkeypatch)
    assets = module["assets"]
    monkeypatch.setattr(assets, "MODEL_BYTES", 3)
    monkeypatch.setattr(assets, "MODEL_SHA256", hashlib.sha256(b"PIN").hexdigest())
    monkeypatch.setattr(module["urllib"].request, "urlopen", lambda *args, **kwargs: Response(content))
    target = tmp_path / "model.onnx"
    target.write_bytes(b"existing data")
    with pytest.raises(ValueError):
        module["download_model"](target)
    assert target.read_bytes() == b"existing data"
    assert not list(tmp_path.glob("*.part"))


def test_explicit_download_publishes_only_verified_bytes(tmp_path, monkeypatch):
    module = load_setup(monkeypatch)
    assets = module["assets"]
    monkeypatch.setattr(assets, "MODEL_BYTES", 3)
    monkeypatch.setattr(assets, "MODEL_SHA256", hashlib.sha256(b"PIN").hexdigest())
    connection = Mock(side_effect=lambda *args, **kwargs: Response(b"PIN"))
    monkeypatch.setattr(module["urllib"].request, "urlopen", connection)
    target = tmp_path / "model.onnx"
    module["download_model"](target)
    assert target.read_bytes() == b"PIN"
    module["download_model"](target)
    assert connection.call_count == 1


def test_default_setup_is_read_only(monkeypatch, capsys):
    module = load_setup(monkeypatch)
    monkeypatch.setattr(sys, "argv", ["setup-owner-model.py"])
    monkeypatch.setattr(module["urllib"].request, "urlopen", Mock(side_effect=AssertionError("Implicit model download")))
    monkeypatch.setattr(module["subprocess"], "run", Mock(side_effect=AssertionError("Implicit package install")))
    module["main"]()
    assert '"authorization_ready": false' in capsys.readouterr().out
