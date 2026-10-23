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
