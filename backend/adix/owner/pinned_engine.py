"""Pinned CPU speaker adapter. Invoke only inside the owned speaker worker."""

import hashlib
from pathlib import Path

import numpy as np

from . import model_assets as assets
from .verifier import AudioQualityGate
from ..speech.audio import decode_pcm


def extract_embedding(data: bytes, path: Path) -> dict:
    if type(data) is not bytes:
        raise ValueError("Speaker input must be bounded PCM WAV bytes.")
    samples = decode_pcm(data)
    valid, reason = AudioQualityGate.validate(samples, assets.SAMPLE_RATE)
    if not valid:
        raise ValueError(reason)
    # Validate before importing/initializing the native runtime. No heuristic or
    # cloud fallback is permitted after any model or runtime error.
    if not assets.validate_model(path):
        raise ValueError("Speaker model is missing or differs from its pinned SHA-256.")
    versions = assets.runtime_versions()
    if set(versions) != {"sherpa-onnx", "sherpa-onnx-core"} or any(version != assets.RUNTIME_VERSION for version in versions.values()):
        raise ValueError("Speaker runtime packages must match the pinned owner lock.")
    import sherpa_onnx

    config = sherpa_onnx.SpeakerEmbeddingExtractorConfig(
        model=str(path), num_threads=2, debug=False, provider="cpu",
    )
    if not config.validate():
        raise ValueError("Pinned speaker runtime configuration is invalid.")
    encoder = sherpa_onnx.SpeakerEmbeddingExtractor(config)
    if encoder.dim != assets.EMBEDDING_DIM:
        raise ValueError("Pinned speaker model output dimension does not match its contract.")
    stream = encoder.create_stream()
    stream.accept_waveform(sample_rate=assets.SAMPLE_RATE, waveform=np.ascontiguousarray(samples, dtype=np.float32))
    stream.input_finished()
    if not encoder.is_ready(stream):
        raise ValueError("Insufficient speech features for the pinned speaker model.")
    vector = np.asarray(encoder.compute(stream), dtype=np.float64)
    if vector.shape != (assets.EMBEDDING_DIM,) or not np.all(np.isfinite(vector)):
        raise ValueError("Speaker embedding has invalid dimensions or nonfinite values.")
    norm = float(np.linalg.norm(vector))
    if not np.isfinite(norm) or norm < 1e-12:
        raise ValueError("Speaker embedding has invalid or zero magnitude.")
    return {
        "embedding": (vector / norm).astype(np.float32).tolist(),
        "audio_sha256": hashlib.sha256(data).hexdigest(), "provenance": assets.provenance(),
    }
