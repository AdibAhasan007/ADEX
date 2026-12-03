"""Literal transcript wake-phrase diagnostics, without acoustic or identity claims.

The old spectral heuristics were not a trained wake detector. Audio detection stays
unavailable until an owned, pinned backend implementation is integrated and tested.
A phrase match never enables capture, changes capture state or authorizes commands.
"""

from __future__ import annotations

from typing import Any
import unicodedata

from ..owner.capture import CaptureController

WAKE_PHRASES_EN = [
    "hey adix", "adix", "hey adix assistant", "ok adix", "hello adix", "hi adix",
    "hey addicts", "hey addix", "hey adex", "ok adex", "hello adex", "hi adex",
    "hey adex assistant",
]
WAKE_PHRASES_BN = [
    "এই এডিক্স", "এডিক্স", "শুনুন এডিক্স", "হ্যালো এডিক্স", "এডিএক্স",
    "এডিকস", "এই এডিকস", "হে এডিক্স", "শোনো এডিক্স",
    "এই এডেক্স", "এডেক্স", "শুনুন এডেক্স", "হ্যালো এডেক্স", "হে এডেক্স", "শোনো এডেক্স",
]
MAX_TRANSCRIPT_CHARS = 4000


def _tokens(text: str) -> tuple[str, ...]:
    """Keep Bengali combining marks and joiners attached to their word.

    Python regex word boundaries split Bengali combining marks. Removing spaces,
    or treating a joiner as a boundary, also turns unrelated words into ADIX.
    """
    result: list[str] = []
    word: list[str] = []
    for character in unicodedata.normalize("NFC", text).casefold():
        category = unicodedata.category(character)
        if category[0] in "LMN" or category == "Cf" or character == "_":
            word.append(character)
        else:
            if word:
                result.append("".join(word))
                word.clear()
    if word:
        result.append("".join(word))
    return tuple(result)


def _result(reason: str, *, state: str = "not_matched", phrase: str | None = None,
            language: str | None = None) -> dict[str, Any]:
    return {
        "detected": phrase is not None,
        "matched_phrase": phrase,
        # Compatibility field: deterministic text-match score, not an acoustic
        # likelihood, speaker similarity or identity confidence.
        "confidence": 1.0 if phrase is not None else 0.0,
        "language": language,
        "reason": reason,
        "state": state,
        "evidence": "transcript_only" if state != "unavailable" else "none",
        "authorization_ready": False,
    }


class WakeWordDetector:
    """Diagnostic transcript matcher that preserves physical mute interlocks."""

    def __init__(
        self,
        capture_controller: CaptureController | None = None,
        confidence_threshold: float = 0.70,
        acoustic_spotter: Any | None = None,
    ):
        self.capture_controller = capture_controller
        # Retained constructor compatibility only; there is no acoustic score to
        # threshold. Model-specific thresholds require a validated audio model.
        self.confidence_threshold = confidence_threshold
        self.acoustic_spotter = acoustic_spotter
        self.wake_phrases_en = list(WAKE_PHRASES_EN)
        self.wake_phrases_bn = list(WAKE_PHRASES_BN)

    def is_active(self) -> bool:
        if self.capture_controller is None:
            return True
        return bool(self.capture_controller.capturing and not self.capture_controller.half_duplex_muted)

    def detect_phrase(self, text: str) -> dict[str, Any]:
        """Match complete phrase tokens at the start of a supplied transcript.

        This accepts text for diagnostics only. A caller must obtain independent
        backend acoustic/owner evidence before treating it as an activation.
        """
        if not self.is_active():
            return _result("Wake detection disabled: capture is muted, stopped, or half-duplex muted.", state="disabled")
        if not isinstance(text, str) or not 1 <= len(text) <= MAX_TRANSCRIPT_CHARS:
            return _result("Use a non-empty, bounded transcript.")
        if any(unicodedata.category(character) == "Cc" and character not in "\t\n\r" for character in text):
            return _result("Transcript contains unsupported control characters.")
        tokens = _tokens(text)
        if not tokens:
            return _result("Empty input text.")
        candidates = [
            (phrase, language, _tokens(phrase))
            for language, phrases in (("en", self.wake_phrases_en), ("bn", self.wake_phrases_bn))
            for phrase in phrases
        ]
        # Prefer the full matched phrase to a shorter prefix such as bare ADIX.
        for phrase, language, expected in sorted(candidates, key=lambda item: len(item[2]), reverse=True):
            if tokens[:len(expected)] == expected:
                return _result(
                    "Literal transcript prefix matched; acoustic detection and owner identity are not established.",
                    state="transcript_match", phrase=phrase, language=language,
                )
        return _result("No complete wake phrase at the start of the transcript.")

    def process_acoustic_event(self, text_or_transcript: str) -> dict[str, Any]:
        """Compatibility helper: supplied text cannot mutate the capture state."""
        return self.detect_phrase(text_or_transcript)

    def detect_audio(self, pcm_bytes_or_samples: bytes | Any, sample_rate: int = 16000) -> dict[str, Any]:
        """Acoustic wake detection with physical interlocks and optional trained spotter.

        Fails closed without parsing audio or claiming a match when no spotter is present.
        """
        if not self.is_active():
            return _result("Wake detection disabled: capture is muted, stopped, or half-duplex muted.", state="disabled")
        if self.acoustic_spotter is None:
            return _result(
                "Acoustic wake detection is unavailable: no owned, validated ADIX wake model is integrated.",
                state="unavailable",
            )
        return self.acoustic_spotter.detect(pcm_bytes_or_samples, sample_rate)

