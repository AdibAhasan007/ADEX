"""Owned acoustic keyword spotter using pinned Sherpa-ONNX streaming transducers.

Follows Apple's personalized Siri architecture: Stage 1 acoustic trigger only.
Acoustic detection flags candidate wake events; it NEVER authorizes commands or grants identity.
Stage 2 (pinned speaker verification) and Stage 3 (offline ASR) remain independent gates.
"""

from __future__ import annotations

from pathlib import Path
import threading
from typing import Any

import numpy as np

from ..ai.config import data_root
from .audio import decode_pcm


MAX_AUDIO_SAMPLES = 16000 * 10  # Max 10 seconds of streaming audio
MIN_AUDIO_SAMPLES = 1600        # Minimum 100ms for meaningful acoustic analysis


class AcousticSpotterError(RuntimeError):
    """Raised when the acoustic keyword spotter encounters an invalid configuration or state."""


class SherpaAcousticWakeSpotter:
    """Acoustic keyword spotter powered by Sherpa-ONNX streaming Zipformer/transducer models."""

    def __init__(
        self,
        assets_dir: Path | None = None,
        num_threads: int = 2,
        keywords_threshold: float = 0.25,
        keywords_score: float = 1.0,
    ):
        self.assets_dir = Path(assets_dir) if assets_dir else (data_root() / "wakeword-model")
        self.num_threads = num_threads
        self.keywords_threshold = keywords_threshold
        self.keywords_score = keywords_score
        self._spotter = None
        self._lock = threading.RLock()

    def model_files(self) -> dict[str, Path]:
        return {
            "tokens": self.assets_dir / "tokens.txt",
            "encoder": self.assets_dir / "encoder.onnx",
            "decoder": self.assets_dir / "decoder.onnx",
            "joiner": self.assets_dir / "joiner.onnx",
            "keywords": self.assets_dir / "keywords.txt",
        }

    def is_available(self) -> bool:
        """Verify that all required keyword spotter model files are present."""
        files = self.model_files()
        return all(path.is_file() and path.stat().st_size > 0 for path in files.values())

    def _ensure_loaded(self):
        with self._lock:
            if self._spotter is not None:
                return self._spotter
            if not self.is_available():
                raise AcousticSpotterError(
                    f"Acoustic wake model files are missing in {self.assets_dir}. Run wakeword setup."
                )
            import sherpa_onnx

            files = self.model_files()
            try:
                self._spotter = sherpa_onnx.KeywordSpotter(
                    tokens=str(files["tokens"]),
                    encoder=str(files["encoder"]),
                    decoder=str(files["decoder"]),
                    joiner=str(files["joiner"]),
                    keywords_file=str(files["keywords"]),
                    num_threads=self.num_threads,
                    keywords_threshold=self.keywords_threshold,
                    keywords_score=self.keywords_score,
                    provider="cpu",
                )
                return self._spotter
            except Exception as exc:
                raise AcousticSpotterError(f"Failed to initialize Sherpa-ONNX KeywordSpotter: {exc}") from exc

    def detect(self, pcm_bytes_or_samples: bytes | np.ndarray, sample_rate: int = 16000) -> dict[str, Any]:
        """Process bounded PCM audio and return whether an authorized wake phrase was spotted.

        Strict contract:
        - Never enables capture or changes authorization.
        - Fails closed on malformed audio, NaN/inf, or missing models.
        """
        if sample_rate != 16000:
            return {
                "detected": False,
                "matched_phrase": None,
                "confidence": 0.0,
                "language": None,
                "reason": f"Unsupported sample rate {sample_rate} Hz. Keyword spotter requires 16000 Hz.",
                "state": "unsupported_sample_rate",
                "evidence": "acoustic_spotter",
                "authorization_ready": False,
            }

        # Decode PCM if bytes provided
        if isinstance(pcm_bytes_or_samples, bytes):
            if len(pcm_bytes_or_samples) < 44:
                return {
                    "detected": False,
                    "matched_phrase": None,
                    "confidence": 0.0,
                    "language": None,
                    "reason": "Audio buffer too small for keyword analysis.",
                    "state": "audio_too_short",
                    "evidence": "acoustic_spotter",
                    "authorization_ready": False,
                }
            try:
                samples = decode_pcm(pcm_bytes_or_samples)
            except Exception as exc:
                return {
                    "detected": False,
                    "matched_phrase": None,
                    "confidence": 0.0,
                    "language": None,
                    "reason": f"Audio decoding failed: {exc}",
                    "state": "decode_error",
                    "evidence": "acoustic_spotter",
                    "authorization_ready": False,
                }
        elif isinstance(pcm_bytes_or_samples, np.ndarray):
            samples = pcm_bytes_or_samples
        else:
            return {
                "detected": False,
                "matched_phrase": None,
                "confidence": 0.0,
                "language": None,
                "reason": "Input audio must be PCM bytes or a NumPy float array.",
                "state": "invalid_input_type",
                "evidence": "acoustic_spotter",
                "authorization_ready": False,
            }

        # Check bounded sample count and finiteness
        if len(samples) < MIN_AUDIO_SAMPLES:
            return {
                "detected": False,
                "matched_phrase": None,
                "confidence": 0.0,
                "language": None,
                "reason": "Audio duration is below the minimum threshold (100ms) for wake spotting.",
                "state": "audio_too_short",
                "evidence": "acoustic_spotter",
                "authorization_ready": False,
            }
        if len(samples) > MAX_AUDIO_SAMPLES:
            return {
                "detected": False,
                "matched_phrase": None,
                "confidence": 0.0,
                "language": None,
                "reason": f"Audio duration exceeds maximum buffer size ({MAX_AUDIO_SAMPLES} samples).",
                "state": "audio_too_long",
                "evidence": "acoustic_spotter",
                "authorization_ready": False,
            }
        if not np.all(np.isfinite(samples)):
            return {
                "detected": False,
                "matched_phrase": None,
                "confidence": 0.0,
                "language": None,
                "reason": "Audio samples contain non-finite numbers (NaN or inf).",
                "state": "invalid_samples",
                "evidence": "acoustic_spotter",
                "authorization_ready": False,
            }

        # Ensure float32 representation in [-1.0, 1.0]
        samples_f32 = np.ascontiguousarray(samples, dtype=np.float32)
        if np.max(np.abs(samples_f32)) > 1.0:
            samples_f32 = np.clip(samples_f32, -1.0, 1.0)

        # Check model availability
        if not self.is_available():
            return {
                "detected": False,
                "matched_phrase": None,
                "confidence": 0.0,
                "language": None,
                "reason": "Acoustic wake detection is unavailable: no owned, validated ADIX wake model is integrated.",
                "state": "unavailable",
                "evidence": "acoustic_spotter",
                "authorization_ready": False,
            }

        with self._lock:
            try:
                spotter = self._ensure_loaded()
                tail_paddings = np.zeros(int(0.3 * sample_rate), dtype=np.float32)
                stream = spotter.create_stream()
                stream.accept_waveform(sample_rate, samples_f32)
                stream.accept_waveform(sample_rate, tail_paddings)
                stream.input_finished()

                detected_keyword = ""
                while spotter.is_ready(stream):
                    spotter.decode_stream(stream)
                    res = spotter.get_result(stream)
                    if res:
                        detected_keyword = res.strip()
                        spotter.reset_stream(stream)
                        break

                if detected_keyword:
                    # Clean matched phrase and language tag if format is phrase@label or raw
                    phrase = detected_keyword.split("@")[-1] if "@" in detected_keyword else detected_keyword
                    return {
                        "detected": True,
                        "matched_phrase": phrase,
                        "confidence": 1.0,
                        "language": "bn" if any("\u0980" <= c <= "\u09ff" for c in phrase) else "en",
                        "reason": "Acoustic wake phrase spotted. Stage 2 speaker verification required.",
                        "state": "acoustic_detected",
                        "evidence": "acoustic_spotter",
                        "authorization_ready": False,
                    }

                return {
                    "detected": False,
                    "matched_phrase": None,
                    "confidence": 0.0,
                    "language": None,
                    "reason": "No acoustic wake phrase detected in this audio segment.",
                    "state": "not_matched",
                    "evidence": "acoustic_spotter",
                    "authorization_ready": False,
                }
            except Exception as exc:
                return {
                    "detected": False,
                    "matched_phrase": None,
                    "confidence": 0.0,
                    "language": None,
                    "reason": f"Acoustic decoding error: {exc}",
                    "state": "processing_error",
                    "evidence": "acoustic_spotter",
                    "authorization_ready": False,
                }
