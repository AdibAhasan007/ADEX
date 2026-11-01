"""Local offline speaker verification engine and utterance gate for ADIX."""

import hashlib
import math
import threading
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import time
from typing import Any, Literal
import uuid

import numpy as np

from ..ai.config import data_root
from ..speech.audio import decode_pcm
from .profile import OwnerProfileStore
from .action_binding import ActionBinding

THRESHOLD_ACCEPT = 0.58
THRESHOLD_UNCERTAIN = 0.54
SAMPLE_RATE = 16000
MIN_DURATION_S = 0.5
MAX_DURATION_S = 20.0
MIN_RMS_ENERGY = 0.005


@dataclass(frozen=True)
class VerificationResult:
    """Tamper-evident verification evidence produced exclusively by the backend."""

    request_id: str
    decision: Literal["allow", "reject", "uncertain"]
    score: float
    threshold: float
    audio_duration_s: float
    reason: str
    verified_at: str
    transcript: str | None = None
    audio_sha256: str | None = None


@dataclass
class UtteranceReceipt:
    request_id: str
    issued_monotonic: float
    decision: str
    score: float
    transcript: str | None
    audio_sha256: str
    consumed: bool = False
    expires_monotonic: float = 0.0
    profile_revision: str | None = None
    action: ActionBinding | None = None


@dataclass
class ReceiptValidationResult:
    valid: bool
    reason: str
    receipt: UtteranceReceipt | None = None

    def __bool__(self) -> bool:
        return self.valid

    def __iter__(self):
        return iter((self.valid, self.reason, self.receipt))


class AudioQualityGate:
    """Pre-verification acoustic validation to reject silence, clipping, or unparseable audio."""

    @staticmethod
    def validate(samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> tuple[bool, str]:
        if not isinstance(samples, np.ndarray) or samples.ndim != 1 or samples.dtype.kind not in "fiu":
            return False, "Audio must be a 1D float32 numpy array."
        if (
            isinstance(sample_rate, bool) or not isinstance(sample_rate, (int, float))
            or not math.isfinite(sample_rate) or sample_rate <= 0
            or not np.all(np.isfinite(samples))
        ):
            return False, "Audio must contain finite samples at a positive sample rate."

        duration_s = len(samples) / float(sample_rate)
        if duration_s < MIN_DURATION_S:
            return False, f"Audio too short ({duration_s:.2f}s < {MIN_DURATION_S}s)."
        if duration_s > MAX_DURATION_S:
            return False, f"Audio exceeds maximum permitted duration ({duration_s:.2f}s > {MAX_DURATION_S}s)."

        samples = samples.astype(np.float64)
        if np.any(np.abs(samples) > 1.0):
            return False, "Audio samples must be normalized to the range [-1, 1]."
        rms = float(np.sqrt(np.mean(samples**2)))
        if rms < MIN_RMS_ENERGY:
            return False, f"Audio energy too low or silent (RMS={rms:.4f} < {MIN_RMS_ENERGY})."

        # Check for extreme clipping (> 95% samples pegged at max amplitude)
        clipped_ratio = float(np.mean(np.abs(samples) >= 0.99))
        if clipped_ratio > 0.95:
            return False, "Audio is severely clipped or saturated."

        # Check for zero-variance flatline
        std = float(np.std(samples))
        if std < 1e-4:
            return False, "Audio has zero variance (flatline signal)."

        return True, "Audio quality passed."


def compute_log_mel_spectrogram(
    samples: np.ndarray,
    sample_rate: int = SAMPLE_RATE,
    n_mels: int = 80,
    n_fft: int = 512,
    win_len: int = 400,
    hop_len: int = 160,
) -> np.ndarray:
    """Compute 80-channel log-mel spectrogram using standard NumPy operations."""
    window = np.hanning(win_len).astype(np.float32)
    pad = (n_fft - win_len) // 2
    padded = np.pad(samples, (pad, pad), mode="reflect")

    num_frames = max(1, 1 + (len(padded) - win_len) // hop_len)
    shape = (num_frames, win_len)
    strides = (padded.strides[0] * hop_len, padded.strides[0])
    frames = np.lib.stride_tricks.as_strided(padded, shape=shape, strides=strides)

    windowed = frames * window
    stft = np.fft.rfft(windowed, n=n_fft)
    mag = np.abs(stft) ** 2

    # Mel filterbank construction
    def hz_to_mel(hz: float) -> float:
        return 2595.0 * np.log10(1.0 + hz / 700.0)

    def mel_to_hz(mel: float) -> float:
        return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)

    mel_points = np.linspace(hz_to_mel(0.0), hz_to_mel(sample_rate / 2.0), n_mels + 2)
    hz_points = mel_to_hz(mel_points)
    bin_points = np.floor((n_fft + 1) * hz_points / sample_rate).astype(int)

    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for m in range(1, n_mels + 1):
        f_m_minus = bin_points[m - 1]
        f_m = bin_points[m]
        f_m_plus = bin_points[m + 1]
        for k in range(f_m_minus, f_m):
            if f_m != f_m_minus:
                fb[m - 1, k] = (k - f_m_minus) / (f_m - f_m_minus)
        for k in range(f_m, f_m_plus):
            if f_m_plus != f_m:
                fb[m - 1, k] = (f_m_plus - k) / (f_m_plus - f_m)

    mel_spec = np.dot(mag, fb.T)
    log_mel = np.log(np.maximum(mel_spec, 1e-6))
    return log_mel.astype(np.float32)


class SpeakerEmbeddingExtractor:
    """Uncalibrated 192-dimensional acoustic features for local diagnostics only.

    No speaker-model architecture, preprocessing contract or approved digest has
    been registered yet. Merely placing an ONNX file in the models folder must
    never switch algorithms or turn these features into identity evidence.
    """

    def __init__(self, model_path: Path | None = None):
        self.model_path = (
            model_path
            if model_path is not None
            else (data_root() / "models" / "speaker_verifier.onnx")
        )

    def readiness(self) -> dict:
        return {
            "state": "diagnostic_only",
            "trusted_model_ready": False,
            "model": "adix-pitch-mfcc-diagnostic-v1",
            "reason": "No pinned speaker model, preprocessing contract or real owner/non-owner acceptance is configured.",
        }

    def extract(self, samples: np.ndarray) -> np.ndarray:
        """Extract a 192-dim L2-normalized embedding from 16 kHz mono samples."""
        # Deterministic pitch-harmonic and vocal tract spectral envelope representation (192 dims):
        # 1. Pitch autocorrelation profile (128 dims: lags 20 to 148, covering 108 Hz to 800 Hz human vocal range)
        # Only 128 lags are used. Full autocorrelation did quadratic work over
        # the entire 20-second recording and could hold up Stop for seconds.
        pitch_vec = np.array([
            np.dot(samples[lag:], samples[:-lag]) for lag in range(20, 148)
        ], dtype=np.float32)
        p_norm = float(np.linalg.norm(pitch_vec))
        if p_norm > 1e-12:
            pitch_vec = pitch_vec / p_norm

        # 2. MFCC vocal tract formant resonance (64 dims: 32 mean + 32 std across non-energy DCT-II bases)
        log_mel = compute_log_mel_spectrogram(samples)
        n_mels = log_mel.shape[1]
        n = np.arange(n_mels)
        k = np.arange(1, 33)[:, np.newaxis]
        dct_mat = np.cos(np.pi * k * (n + 0.5) / n_mels)
        mfcc = np.dot(log_mel, dct_mat.T)
        mfcc_mean = np.mean(mfcc, axis=0)
        mfcc_std = np.std(mfcc, axis=0)
        mfcc_vec = np.concatenate([mfcc_mean, mfcc_std]).astype(np.float32)
        m_norm = float(np.linalg.norm(mfcc_vec))
        if m_norm > 1e-12:
            mfcc_vec = mfcc_vec / m_norm

        emb = np.concatenate([pitch_vec, mfcc_vec]).astype(np.float32)
        norm = float(np.linalg.norm(emb))
        if norm > 1e-12:
            emb = emb / norm
        return emb.astype(np.float32)


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Compute cosine similarity between two 1D vectors."""
    try:
        a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    if a.ndim != 1 or a.size == 0 or a.shape != b.shape or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):
        return 0.0
    dot = float(np.dot(a, b))
    norm_a = float(np.linalg.norm(a))
    norm_b = float(np.linalg.norm(b))
    if not math.isfinite(norm_a * norm_b) or norm_a < 1e-12 or norm_b < 1e-12:
        return 0.0
    return float(np.clip(dot / (norm_a * norm_b), -1.0, 1.0))


def score_against_profile(
    query_embedding: np.ndarray,
    reference_embeddings: list[np.ndarray | list[float]],
) -> float:
    """Compute multi-template and centroid cosine similarity."""
    if not isinstance(reference_embeddings, list) or not reference_embeddings:
        return 0.0

    ref_arrays = []
    for emb in reference_embeddings:
        if not isinstance(emb, (np.ndarray, list, tuple)):
            return 0.0
        try:
            ref = np.asarray(emb, dtype=np.float64)
        except (TypeError, ValueError, OverflowError):
            return 0.0
        if ref.shape != query_embedding.shape or ref.ndim != 1 or not np.all(np.isfinite(ref)):
            return 0.0
        ref_arrays.append(ref)
    if not ref_arrays:
        return 0.0

    # Max similarity across all enrolled templates
    max_sim = max(cosine_similarity(query_embedding, ref) for ref in ref_arrays)

    # Centroid similarity
    centroid = np.mean(ref_arrays, axis=0)
    norm = float(np.linalg.norm(centroid))
    if norm > 1e-12:
        centroid = centroid / norm
    centroid_sim = cosine_similarity(query_embedding, centroid)

    # Multi-template ensemble: prioritize closest matching template with centroid reinforcement.
    # In multi-lingual multi-template enrollments, centroid averages out distinct phonetic formants.
    # Weighting closest template avoids centroid attenuation while preserving fail-closed security.
    return float(max(max_sim, 0.70 * max_sim + 0.30 * centroid_sim))


class SpeakerVerifier:
    """Local, offline, per-utterance owner verification gate."""

    def __init__(
        self,
        profile_store: OwnerProfileStore,
        extractor: SpeakerEmbeddingExtractor | None = None,
        threshold_accept: float = THRESHOLD_ACCEPT,
        threshold_uncertain: float = THRESHOLD_UNCERTAIN,
        issue_receipts: bool = True,
        pinned_profile: Any | None = None,
    ):
        self.profile_store = profile_store
        self.pinned_profile = pinned_profile
        self.extractor = extractor or SpeakerEmbeddingExtractor()
        self.threshold_accept = float(threshold_accept)
        self.threshold_uncertain = float(threshold_uncertain)
        self.issue_receipts = issue_receipts
        self.verified_receipts: dict[str, UtteranceReceipt] = {}
        self._receipt_lock = threading.RLock()
        self._receipt_attempts: dict[str, object] = {}

    def _diagnostic_profile_revision(self) -> str | None:
        """Legacy receipts cannot survive a switch to pinned enrollment."""
        pinned = self.pinned_profile.snapshot() if self.pinned_profile is not None else None
        if pinned is not None and pinned.embeddings:
            return None
        return self.profile_store.evidence_revision()

    def verify_utterance(
        self,
        audio: bytes | np.ndarray,
        *,
        request_id: str | None = None,
        transcript: str | None = None,
        bind_action: ActionBinding | None = None,
    ) -> VerificationResult:
        req_id = request_id or str(uuid.uuid4())
        attempt = object()
        with self._receipt_lock:
            self.verified_receipts.pop(req_id, None)
            self._receipt_attempts[req_id] = attempt
        try:
            return self._verify_utterance(audio, req_id, transcript, attempt, bind_action)
        finally:
            with self._receipt_lock:
                if self._receipt_attempts.get(req_id) is attempt:
                    self._receipt_attempts.pop(req_id, None)

    def _verify_utterance(
        self, audio: bytes | np.ndarray, req_id: str,
        transcript: str | None, attempt: object,
        bind_action: ActionBinding | None,
    ) -> VerificationResult:
        """Verify an audio utterance against the enrolled owner profile.

        Fails closed on any acoustic defect, unenrolled state, or score below threshold.
        Binds transcript and SHA-256 digest to single-use authorization receipt.
        """
        now = datetime.now(timezone.utc).isoformat()
        if isinstance(audio, np.ndarray) and (
            audio.ndim != 1 or audio.dtype.kind not in "fiu" or audio.size > SAMPLE_RATE * MAX_DURATION_S
        ):
            return VerificationResult(
                req_id, "reject", 0.0, self.threshold_accept, 0.0,
                "Audio must be a bounded 1D real sample array.", now,
            )
        audio_sha256 = None
        if isinstance(audio, (bytes, bytearray, np.ndarray)):
            audio_sha256 = hashlib.sha256(
                audio if isinstance(audio, (bytes, bytearray)) else audio.tobytes()
            ).hexdigest()

        # Step 1: Decode PCM if binary WAV
        if isinstance(audio, (bytes, bytearray)):
            try:
                samples = decode_pcm(audio)
            except Exception as exc:
                return VerificationResult(
                    request_id=req_id,
                    decision="reject",
                    score=0.0,
                    threshold=self.threshold_accept,
                    audio_duration_s=0.0,
                    reason=f"Failed to decode audio: {exc}",
                    verified_at=now,
                    transcript=transcript,
                    audio_sha256=audio_sha256,
                )
        elif isinstance(audio, np.ndarray):
            samples = audio.astype(np.float32)
        else:
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.threshold_accept,
                audio_duration_s=0.0,
                reason="Audio must be bytes or a numpy array.",
                verified_at=now,
                transcript=transcript,
                audio_sha256=audio_sha256,
            )

        duration_s = float(len(samples) / SAMPLE_RATE)

        # Step 2: Audio Quality Gate
        ok, quality_msg = AudioQualityGate.validate(samples)
        if not ok:
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.threshold_accept,
                audio_duration_s=duration_s,
                reason=quality_msg,
                verified_at=now,
                transcript=transcript,
                audio_sha256=audio_sha256,
            )

        # Step 3: Check Owner Enrollment
        pinned_snapshot = self.pinned_profile.snapshot() if getattr(self, "pinned_profile", None) is not None else None
        is_pinned_enrolled = pinned_snapshot is not None and bool(pinned_snapshot.embeddings)
        is_legacy_enrolled = self.profile_store.is_enrolled()

        if is_pinned_enrolled:
            return VerificationResult(
                req_id, "reject", 0.0, self.threshold_accept, duration_s,
                "Pinned verification requires the owned backend speaker and recognition evidence pipeline.", now,
            )

        if not is_pinned_enrolled and not is_legacy_enrolled:
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.threshold_accept,
                audio_duration_s=duration_s,
                reason="No enrolled owner voice profile exists.",
                verified_at=now,
                transcript=transcript,
                audio_sha256=audio_sha256,
            )

        # Step 4: Retrieve Enrolled Templates
        profile_revision = self._diagnostic_profile_revision() if self.issue_receipts else None
        reference_embeddings = self.profile_store.get_embeddings()

        if not reference_embeddings:
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.threshold_accept,
                audio_duration_s=duration_s,
                reason="Enrolled profile does not contain valid speaker embeddings.",
                verified_at=now,
                transcript=transcript,
                audio_sha256=audio_sha256,
            )

        ref_dim = len(reference_embeddings[0])

        # Step 5: Extract Query Embedding
        try:
            query_emb = self.extractor.extract(samples)

            if query_emb.shape != (ref_dim,) or not np.all(np.isfinite(query_emb)):
                raise ValueError("Speaker embedding has invalid dimensions or nonfinite values.")
        except Exception as exc:
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.threshold_accept,
                audio_duration_s=duration_s,
                reason=f"Embedding extraction failed: {exc}",
                verified_at=now,
                transcript=transcript,
                audio_sha256=audio_sha256,
            )

        # Step 6: Compute Similarity Score
        score = score_against_profile(query_emb, reference_embeddings)

        # Step 7: Apply Tri-State Decision Boundary
        if score >= self.threshold_accept:
            decision: Literal["allow", "reject", "uncertain"] = "allow"
            reason = "Owner voice verified."
        elif score >= self.threshold_uncertain:
            decision = "uncertain"
            reason = (
                f"Acoustic match is uncertain ({score:.3f} in [{self.threshold_uncertain}, {self.threshold_accept})); "
                "fail closed to protect session."
            )
        else:
            decision = "reject"
            reason = f"Speaker verification failed (score={score:.3f} < {self.threshold_uncertain})."

        result = VerificationResult(
            request_id=req_id,
            decision=decision,
            score=score,
            threshold=self.threshold_accept,
            audio_duration_s=duration_s,
            reason=reason,
            verified_at=now,
            transcript=transcript.strip() if transcript else None,
            audio_sha256=audio_sha256,
        )
        if decision == "allow" and self.issue_receipts:
            with self._receipt_lock:
                active_profile_revision = self._diagnostic_profile_revision()
                if (
                    self._receipt_attempts.get(req_id) is not attempt
                    or profile_revision is None
                    or profile_revision != active_profile_revision
                ):
                    return VerificationResult(
                        req_id, "reject", 0.0, self.threshold_accept, duration_s,
                        "Verification was superseded or the owner profile changed. Record a new utterance.", now,
                    )
                receipt_now = time.monotonic()
                self._prune_receipts(receipt_now)
                while len(self.verified_receipts) >= 256:
                    self.verified_receipts.pop(next(iter(self.verified_receipts)))
                self.verified_receipts[req_id] = UtteranceReceipt(
                    request_id=req_id,
                    issued_monotonic=receipt_now,
                    decision="allow",
                    score=score,
                    transcript=transcript.strip() if transcript else None,
                    audio_sha256=audio_sha256,
                    consumed=False,
                    expires_monotonic=receipt_now + 30.0,
                    profile_revision=profile_revision,
                    action=bind_action,
                )
        return result

    def _prune_receipts(self, now: float) -> None:
        stale = [
            key for key, receipt in self.verified_receipts.items()
            if now - receipt.issued_monotonic > 60.0
            or (receipt.expires_monotonic and now > receipt.expires_monotonic)
        ]
        for key in stale:
            self.verified_receipts.pop(key, None)

    def validate_receipt(
        self,
        request_id: str,
        expected_text: str | None = None,
        max_age_s: float = 30.0,
        consume: bool = True,
        *,
        expected_action: ActionBinding | None = None,
    ) -> ReceiptValidationResult:
        # Sync FastAPI endpoints execute concurrently in worker threads. Checking
        # and consuming a receipt must be one operation, including expiry cleanup.
        with self._receipt_lock:
            return self._validate_receipt(request_id, expected_text, max_age_s, consume, expected_action)

    def _validate_receipt(
        self, request_id: str, expected_text: str | None,
        max_age_s: float, consume: bool,
        expected_action: ActionBinding | None,
    ) -> ReceiptValidationResult:
        """Validate if a request_id corresponds to a recent backend verified 'allow' decision.

        Enforces single-use consumption (anti-replay), strict expiration, and transcript integrity.
        """
        now = time.monotonic()
        self._prune_receipts(now)

        if not request_id or request_id not in self.verified_receipts:
            return ReceiptValidationResult(False, "Invalid or expired utterance verification receipt.")

        receipt = self.verified_receipts[request_id]

        active_profile_revision = self._diagnostic_profile_revision()
        if receipt.profile_revision is None or receipt.profile_revision != active_profile_revision:
            self.verified_receipts.pop(request_id, None)
            return ReceiptValidationResult(False, "Owner profile changed; record a new utterance.")

        if receipt.consumed:
            return ReceiptValidationResult(False, "Replay attack detected: authorization receipt has already been consumed.")

        if (now - receipt.issued_monotonic > max_age_s) or (receipt.expires_monotonic and now > receipt.expires_monotonic):
            self.verified_receipts.pop(request_id, None)
            return ReceiptValidationResult(False, f"Invalid or expired utterance verification receipt ({now - receipt.issued_monotonic:.1f}s > {max_age_s}s).")

        if receipt.decision != "allow":
            return ReceiptValidationResult(False, f"Utterance decision was '{receipt.decision}', not 'allow'.")

        # Transcript Binding Check (server-side protection against command alteration)
        if expected_text is not None or expected_action is not None:
            norm_expected = unicodedata.normalize("NFC", expected_text or "").strip()
            norm_bound = unicodedata.normalize("NFC", receipt.transcript or "").strip()
            if not norm_expected or not norm_bound or norm_expected != norm_bound:
                return ReceiptValidationResult(
                    False,
                    "Transcript mismatch: command must exactly match a nonempty backend-bound utterance.",
                    receipt,
                )

        if receipt.action != expected_action:
            return ReceiptValidationResult(False, "Action mismatch: utterance evidence belongs to a different backend operation or parameters.")

        if consume:
            receipt.consumed = True

        return ReceiptValidationResult(True, "Receipt verified and valid.", receipt)

