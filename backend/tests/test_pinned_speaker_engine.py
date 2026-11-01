"""Model-adapter boundary tests use a fixture native encoder, not a speaker trial."""

import hashlib
import io
from types import SimpleNamespace
import sys
import wave

import numpy as np
import pytest


def audio_fixture():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes((np.sin(np.arange(16000) * 0.1) * 5000).astype("<i2").tobytes())
    return buffer.getvalue()


def fake_encoder(monkeypatch, vector=None, dim=256):
    from adix.owner import model_assets as assets
    stream = SimpleNamespace(accept_waveform=lambda **kwargs: None, input_finished=lambda: None)
    encoder = SimpleNamespace(dim=dim, create_stream=lambda: stream, is_ready=lambda value: True, compute=lambda value: np.ones(256) if vector is None else vector)
    calls = []

    def config(**options):
        calls.append(options)
        return SimpleNamespace(validate=lambda: True)

    monkeypatch.setattr(assets, "validate_model", lambda path: True)
    monkeypatch.setattr(assets, "runtime_versions", lambda: {"sherpa-onnx": "2.0.0", "sherpa-onnx-core": "2.0.0"})
    monkeypatch.setitem(sys.modules, "sherpa_onnx", SimpleNamespace(SpeakerEmbeddingExtractorConfig=config, SpeakerEmbeddingExtractor=lambda cfg: encoder))
    return calls, stream


def test_pinned_engine_uses_stream_features_cpu_and_normalizes(tmp_path, monkeypatch):
    from adix.owner.pinned_engine import extract_embedding
    calls, stream = fake_encoder(monkeypatch)
    waveforms = []
    stream.accept_waveform = lambda **kwargs: waveforms.append(kwargs)
    data = audio_fixture()
    result = extract_embedding(data, tmp_path / "model.onnx")
    assert calls == [{"model": str(tmp_path / "model.onnx"), "num_threads": 2, "debug": False, "provider": "cpu"}]
    assert waveforms[0]["sample_rate"] == 16000
    assert waveforms[0]["waveform"].dtype == np.float32
    assert len(result["embedding"]) == 256
    assert np.linalg.norm(result["embedding"]) == pytest.approx(1)
    assert result["audio_sha256"] == hashlib.sha256(data).hexdigest()
    assert result["provenance"]["embedding_dim"] == 256


@pytest.mark.parametrize("vector", [np.zeros(256), np.ones(192), np.full(256, np.nan), np.full(256, np.inf), np.ones((1, 256))])
def test_invalid_native_vector_never_falls_back(tmp_path, monkeypatch, vector):
    from adix.owner.pinned_engine import extract_embedding
    fake_encoder(monkeypatch, vector=vector)
    with pytest.raises(ValueError, match="embedding"):
        extract_embedding(audio_fixture(), tmp_path / "model.onnx")


def test_unpinned_asset_rejects_before_native_import(tmp_path, monkeypatch):
    from adix.owner.pinned_engine import extract_embedding
    from adix.owner import model_assets as assets
    monkeypatch.setattr(assets, "validate_model", lambda path: False)
    monkeypatch.setitem(sys.modules, "sherpa_onnx", None)
    with pytest.raises(ValueError, match="pinned"):
        extract_embedding(audio_fixture(), tmp_path / "model.onnx")


def test_wrong_runtime_version_is_rejected(tmp_path, monkeypatch):
    from adix.owner.pinned_engine import extract_embedding
    from adix.owner import model_assets as assets
    fake_encoder(monkeypatch)
    monkeypatch.setattr(assets, "runtime_versions", lambda: {"sherpa-onnx": "unapproved"})
    with pytest.raises(ValueError, match="runtime"):
        extract_embedding(audio_fixture(), tmp_path / "model.onnx")


def test_wrong_native_dimension_is_rejected(tmp_path, monkeypatch):
    from adix.owner.pinned_engine import extract_embedding
    fake_encoder(monkeypatch, dim=192)
    with pytest.raises(ValueError, match="dimension"):
        extract_embedding(audio_fixture(), tmp_path / "model.onnx")
