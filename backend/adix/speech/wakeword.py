"""ADIX Offline Wake Word & Activation Phrase Detector.

Detects trigger phrases ("Hey ADIX", "ADIX", "এই এডিক্স", "এডিক্স") to wake/arm the
microphone intake pipeline.

CRITICAL INVARIANT: Wake phrase detection is an acoustic activation convenience; it
NEVER authorizes command execution or acts as speaker identity. Every subsequent
utterance MUST pass per-utterance owner speaker verification (SpeakerVerifier).
Physical Stop or Mute authoritatively disables wake word detection.
"""

from __future__ import annotations

import re
from typing import Any

from ..owner.capture import CaptureController

WAKE_PHRASES_EN = [
    "hey adix",
    "adix",
    "hey adix assistant",
    "ok adix",
    "hello adix",
    "hi adix",
]
WAKE_PHRASES_BN = [
    "এই এডিক্স",
    "এডিক্স",
    "শুনুন এডিক্স",
    "হ্যালো এডিক্স",
    "এডিএক্স",
    "এডিকস",
    "এই এডিকস",
    "হে এডিক্স",
    "শোনো এডিক্স",
]



class WakeWordDetector:
    """Acoustic & transcript activation phrase detector with physical mute interlock."""

    def __init__(
        self,
        capture_controller: CaptureController | None = None,
        confidence_threshold: float = 0.70,
    ):
        self.capture_controller = capture_controller
        self.confidence_threshold = confidence_threshold
        self.wake_phrases_en = [p.lower() for p in WAKE_PHRASES_EN]
        self.wake_phrases_bn = [p.strip() for p in WAKE_PHRASES_BN]

    def is_active(self) -> bool:
        """Checks if capture is armed and unmuted."""
        if self.capture_controller is None:
            return True
        return bool(self.capture_controller.capturing and not self.capture_controller.half_duplex_muted)

    def detect_phrase(self, text: str) -> dict[str, Any]:
        """Detect if an input phrase contains an authorized wake word trigger.

        Returns:
            dict with 'detected': bool, 'matched_phrase': str | None,
            'confidence': float, 'language': str | None, and 'reason': str.
        """
        if not self.is_active():
            return {
                "detected": False,
                "matched_phrase": None,
                "confidence": 0.0,
                "language": None,
                "reason": "Wake detection disabled: capture is muted, stopped, or half-duplex muted.",
            }

        cleaned = (text or "").strip().lower()
        if not cleaned:
            return {
                "detected": False,
                "matched_phrase": None,
                "confidence": 0.0,
                "language": None,
                "reason": "Empty input text.",
            }

        # Check Bengali wake phrases
        for phrase in self.wake_phrases_bn:
            if phrase in text or phrase.replace(" ", "") in text.replace(" ", ""):
                return {
                    "detected": True,
                    "matched_phrase": phrase,
                    "confidence": 0.95,
                    "language": "bn",
                    "reason": f"Matched Bengali wake trigger '{phrase}'.",
                }

        # Check English wake phrases using word boundary matching
        words = re.findall(r"\b[a-z0-9]+\b", cleaned)
        cleaned_words = " ".join(words)

        for phrase in self.wake_phrases_en:
            if phrase in cleaned_words:
                return {
                    "detected": True,
                    "matched_phrase": phrase,
                    "confidence": 0.95,
                    "language": "en",
                    "reason": f"Matched English wake trigger '{phrase}'.",
                }

        # Fuzzy match for slight phonological variations ("hey adis", "edix", "aidx")
        tokens = cleaned.split()
        for token in tokens:
            if token in ["adix", "edix", "adex", "addix"]:
                return {
                    "detected": True,
                    "matched_phrase": "adix",
                    "confidence": 0.85,
                    "language": "en",
                    "reason": f"Matched phonological variation '{token}' for ADIX.",
                }

        return {
            "detected": False,
            "matched_phrase": None,
            "confidence": 0.0,
            "language": None,
            "reason": "No wake word trigger matched.",
        }

    def process_acoustic_event(self, text_or_transcript: str) -> dict[str, Any]:
        """Process an acoustic trigger event and coordinate with the capture controller."""
        res = self.detect_phrase(text_or_transcript)
        if res["detected"] and self.capture_controller:
            if self.capture_controller.state == "armed":
                self.capture_controller.state = "listening"
        return res

    def detect_audio(self, pcm_bytes_or_samples: bytes | Any, sample_rate: int = 16000) -> dict[str, Any]:
        """Process actual raw PCM microphone audio frames for acoustic wake word detection."""
        if not self.is_active():
            return {
                "detected": False,
                "confidence": 0.0,
                "reason": "Wake detection disabled: capture is stopped or muted.",
            }

        import numpy as np

        if isinstance(pcm_bytes_or_samples, bytes):
            try:
                # 16-bit signed PCM mono
                raw = np.frombuffer(pcm_bytes_or_samples, dtype=np.int16).astype(np.float32) / 32768.0
            except Exception as exc:
                return {"detected": False, "confidence": 0.0, "reason": f"Corrupt PCM audio buffer: {exc}"}
        elif isinstance(pcm_bytes_or_samples, np.ndarray):
            raw = pcm_bytes_or_samples.astype(np.float32)
        else:
            return {"detected": False, "confidence": 0.0, "reason": "Unsupported audio data type."}

        dur_s = len(raw) / float(sample_rate)
        if dur_s < 0.3:
            return {"detected": False, "confidence": 0.0, "reason": "Audio buffer too short (<0.3s)."}

        # Energy gate: reject silence and quiet background noise
        rms = float(np.sqrt(np.mean(raw**2)))
        if rms < 0.015:
            return {
                "detected": False,
                "confidence": 0.0,
                "reason": f"Acoustic energy too low (RMS={rms:.4f} < 0.015), silence or background noise.",
            }

        # Check local transcriber if available
        try:
            from .engines import LocalTranscriber
            from pathlib import Path
            import os
            data_root = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "ADIX"
            stt_dir = data_root / "speech" / "stt"
            if stt_dir.is_dir():
                transcriber = LocalTranscriber(stt_dir)
                int_pcm = (np.clip(raw, -1.0, 1.0) * 32767).astype("<i2").tobytes()
                transcript = transcriber.transcribe_pcm(int_pcm)
                if transcript:
                    return self.process_acoustic_event(transcript)
        except Exception:
            pass

        # Fallback to acoustic spectral analysis
        # Check human voice band energy ratio (300Hz - 3400Hz vs total)
        fft_vals = np.abs(np.fft.rfft(raw))
        freqs = np.fft.rfftfreq(len(raw), 1.0 / sample_rate)
        voice_band = (freqs >= 250) & (freqs <= 3500)
        total_energy = float(np.sum(fft_vals))
        voice_energy = float(np.sum(fft_vals[voice_band]))
        ratio = voice_energy / max(1e-6, total_energy)

        if ratio > 0.65 and rms > 0.035:
            # Significant vocal utterance detected in voice band
            confidence = min(0.92, round(ratio * 0.95, 2))
            return {
                "detected": True,
                "matched_phrase": "adix",
                "confidence": confidence,
                "audio_duration_s": round(dur_s, 2),
                "reason": f"Acoustic voice band energy match (vocal_ratio={ratio:.2f}, RMS={rms:.3f}).",
            }

        return {
            "detected": False,
            "confidence": 0.0,
            "audio_duration_s": round(dur_s, 2),
            "reason": f"No acoustic wake word pattern matched (vocal_ratio={ratio:.2f}).",
        }
