"""Consented microphone capture controller, energy VAD chunking, and half-duplex interlock."""

from collections import deque
from datetime import datetime, timezone
from typing import Literal
import uuid

import numpy as np

from .profile import OwnerProfileStore
from .verifier import (
    MAX_DURATION_S,
    MIN_DURATION_S,
    SAMPLE_RATE,
    SpeakerVerifier,
    VerificationResult,
)

FRAME_SIZE = 320  # 20 ms @ 16 kHz
VAD_THRESHOLD = 0.015  # RMS energy threshold for speech onset
ONSET_FRAMES = 3  # 3 consecutive speech frames (60 ms) to confirm speech onset
HANGOVER_FRAMES = 25  # 25 consecutive silent frames (500 ms) to confirm speech end
PRE_TRIGGER_FRAMES = 5  # 100 ms lookback buffer to preserve leading plosives/consonants


class EnergyVAD:
    """Zero-dependency, energy-based voice activity detector and utterance chunker."""

    def __init__(
        self,
        sample_rate: int = SAMPLE_RATE,
        frame_size: int = FRAME_SIZE,
        threshold: float = VAD_THRESHOLD,
        onset_frames: int = ONSET_FRAMES,
        hangover_frames: int = HANGOVER_FRAMES,
        min_duration_s: float = MIN_DURATION_S,
        max_duration_s: float = MAX_DURATION_S,
    ):
        self.sample_rate = sample_rate
        self.frame_size = frame_size
        self.threshold = threshold
        self.onset_frames = onset_frames
        self.hangover_frames = hangover_frames
        self.min_duration_s = min_duration_s
        self.max_duration_s = max_duration_s

        self.in_speech: bool = False
        self._speech_count: int = 0
        self._silence_count: int = 0
        self._buffer: list[np.ndarray] = []
        self._pre_buffer: deque[np.ndarray] = deque(maxlen=PRE_TRIGGER_FRAMES)

    def reset(self) -> None:
        """Clear all active buffers and reset VAD state to initial silence."""
        self.in_speech = False
        self._speech_count = 0
        self._silence_count = 0
        self._buffer.clear()
        self._pre_buffer.clear()

    def process_frame(self, frame: np.ndarray) -> tuple[bool, np.ndarray | None]:
        """Process a single 16 kHz mono frame (typically 320 samples / 20ms).

        Returns (True, utterance_array) when an utterance is successfully completed,
        or (False, None) when speech is still accumulating or silent.
        """
        if len(frame) != self.frame_size:
            # Reshape or pad if needed
            if len(frame) < self.frame_size:
                frame = np.pad(frame, (0, self.frame_size - len(frame)))
            else:
                frame = frame[: self.frame_size]

        rms = float(np.sqrt(np.mean(frame**2)))

        if not self.in_speech:
            self._pre_buffer.append(frame)
            if rms >= self.threshold:
                self._speech_count += 1
                if self._speech_count >= self.onset_frames:
                    # Speech onset confirmed
                    self.in_speech = True
                    self._silence_count = 0
                    self._buffer.extend(list(self._pre_buffer))
                    self._pre_buffer.clear()
            else:
                self._speech_count = 0
            return False, None

        # Already in speech: accumulate frame
        self._buffer.append(frame)

        if rms < self.threshold:
            self._silence_count += 1
        else:
            self._silence_count = 0

        # Check for utterance completion (hangover silence reached or max duration exceeded)
        total_samples = len(self._buffer) * self.frame_size
        max_samples = int(self.max_duration_s * self.sample_rate)

        if self._silence_count >= self.hangover_frames or total_samples >= max_samples:
            # Trim trailing silence frames beyond comfort padding (keep at most 5 frames / 100ms)
            keep_silence = min(self._silence_count, 5)
            trim_count = self._silence_count - keep_silence
            buffered = self._buffer[:-trim_count] if trim_count > 0 else self._buffer

            accumulated = (
                np.concatenate(buffered).astype(np.float32)
                if buffered
                else np.array([], dtype=np.float32)
            )
            self.reset()

            min_samples = int(self.min_duration_s * self.sample_rate)
            if len(accumulated) >= min_samples:
                return True, accumulated
            # Discard too short acoustic click
            return False, None

        return False, None


CaptureState = Literal[
    "mic_off", "armed", "listening", "verifying", "speaking_muted"
]


class CaptureController:
    """Stateful coordinator for microphone capture, half-duplex interlock, and verification."""

    def __init__(
        self,
        profile_store: OwnerProfileStore,
        verifier: SpeakerVerifier,
        sample_rate: int = SAMPLE_RATE,
    ):
        self.profile_store = profile_store
        self.verifier = verifier
        self.sample_rate = sample_rate

        self.state: CaptureState = "mic_off"
        self.capturing: bool = False
        self.half_duplex_muted: bool = False
        self.rms_level: float = 0.0

        self.vad = EnergyVAD(sample_rate=sample_rate)

    def unmute(self) -> dict:
        """Arm microphone capture. Strictly requires an enrolled owner profile with voice embeddings."""
        has_enrolled = (
            (hasattr(self.verifier, "pinned_profile") and self.verifier.pinned_profile is not None and self.verifier.pinned_profile.snapshot() is not None and bool(self.verifier.pinned_profile.snapshot().embeddings))
            or (self.profile_store.is_enrolled() and bool(self.profile_store.get_embeddings()))
        )
        if not has_enrolled:
            raise ValueError(
                "Set up trusted owner verification before enabling the microphone."
            )

        self.capturing = True
        self.state = "speaking_muted" if self.half_duplex_muted else "armed"
        self.vad.reset()
        return self.status()

    def mute(self) -> dict:
        """Authoritatively stop capture and reset VAD."""
        self.capturing = False
        self.state = "mic_off"
        self.rms_level = 0.0
        self.vad.reset()
        return self.status()

    def stop(self) -> dict:
        """Physical Stop action: unconditionally disables capture."""
        return self.mute()

    def set_speaking(self, speaking: bool) -> None:
        """Half-duplex interlock: mute microphone while assistant TTS playback is active."""
        self.half_duplex_muted = bool(speaking)
        if self.capturing:
            if self.half_duplex_muted:
                self.state = "speaking_muted"
                self.vad.reset()
            else:
                self.state = "armed"

    def push_frame(self, frame: np.ndarray) -> VerificationResult | None:
        """Push a 20ms audio frame into the capture pipeline.

        Returns VerificationResult if an utterance completed and was evaluated, else None.
        """
        if not self.capturing or self.half_duplex_muted:
            self.rms_level = 0.0
            return None

        rms = float(np.sqrt(np.mean(frame**2)))
        self.rms_level = float(np.clip(rms, 0.0, 1.0))

        completed, utterance = self.vad.process_frame(frame)

        if self.vad.in_speech:
            self.state = "listening"
        else:
            self.state = "armed"

        if completed and utterance is not None:
            self.state = "verifying"
            result = self.verifier.verify_utterance(utterance)
            self.state = "armed"
            return result

        return None

    def process_utterance(
        self,
        audio: bytes | np.ndarray,
        *,
        request_id: str | None = None,
    ) -> VerificationResult:
        """Directly verify an uploaded or push-to-talk utterance against the active gate."""
        req_id = request_id or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        if not self.capturing:
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.verifier.threshold_accept,
                audio_duration_s=0.0,
                reason="Microphone capture is off.",
                verified_at=now,
            )

        if self.half_duplex_muted:
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.verifier.threshold_accept,
                audio_duration_s=0.0,
                reason="Microphone capture is muted while assistant is speaking.",
                verified_at=now,
            )

        self.state = "verifying"
        try:
            return self.verifier.verify_utterance(audio, request_id=req_id)
        finally:
            self.state = "armed"

    def status(self) -> dict:
        """Sanitized live capture state and level."""
        return {
            "capturing": self.capturing,
            "state": self.state,
            "half_duplex_muted": self.half_duplex_muted,
            "rms_level": round(self.rms_level, 4),
        }
