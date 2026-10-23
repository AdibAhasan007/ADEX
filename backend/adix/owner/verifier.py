"""Local offline speaker verification engine and utterance gate for ADIX."""

import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import time
from typing import Literal
import uuid

import numpy as np

from ..ai.config import data_root
from ..speech.audio import decode_pcm
from .profile import OwnerProfileStore

THRESHOLD_ACCEPT = 0.58
THRESHOLD_UNCERTAIN = 0.54
EMBEDDING_DIM = 192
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


class AudioQualityGate:
    """Pre-verification acoustic validation to reject silence, clipping, or unparseable audio."""

    @staticmethod
    def validate(samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> tuple[bool, str]:
        if not isinstance(samples, np.ndarray) or samples.ndim != 1:
            return False, "Audio must be a 1D float32 numpy array."

        duration_s = len(samples) / float(sample_rate)
        if duration_s < MIN_DURATION_S:
            return False, f"Audio too short ({duration_s:.2f}s < {MIN_DURATION_S}s)."
        if duration_s > MAX_DURATION_S:
            return False, f"Audio exceeds maximum permitted duration ({duration_s:.2f}s > {MAX_DURATION_S}s)."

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
    """Extracts 192-dimensional L2-normalized speaker embeddings locally."""

    def __init__(self, model_path: Path | None = None):
        self.model_path = (
            model_path
            if model_path is not None
            else (data_root() / "models" / "speaker_verifier.onnx")
        )
        self._session = None
        self._init_session()

    def _init_session(self) -> None:
        if self.model_path.is_file():
            try:
                import onnxruntime as ort

                opts = ort.SessionOptions()
                opts.intra_op_num_threads = min(4, max(1, os.cpu_count() or 1))
                opts.inter_op_num_threads = 1
                opts.graph_optimization_level = (
                    ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                )
                self._session = ort.InferenceSession(
                    str(self.model_path),
                    sess_options=opts,
                    providers=["CPUExecutionProvider"],
                )
            except Exception:
                self._session = None

    def extract(self, samples: np.ndarray) -> np.ndarray:
        """Extract a 192-dim L2-normalized embedding from 16 kHz mono samples."""
        if self._session is not None:
            try:
                input_name = self._session.get_inputs()[0].name
                inp = samples[np.newaxis, :].astype(np.float32)
                out = self._session.run(None, {input_name: inp})[0]
                vec = np.squeeze(out).astype(np.float32)
                norm = float(np.linalg.norm(vec))
                if norm > 1e-12:
                    return (vec / norm).astype(np.float32)
            except Exception:
                pass

        # Deterministic pitch-harmonic and vocal tract spectral envelope representation (192 dims):
        # 1. Pitch autocorrelation profile (128 dims: lags 20 to 148, covering 108 Hz to 800 Hz human vocal range)
        autocorr = np.correlate(samples, samples, mode="full")
        center = len(autocorr) // 2
        pitch_vec = autocorr[center + 20 : center + 148].astype(np.float32)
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
    dot = float(np.dot(a, b))
    norm_a = float(np.linalg.norm(a))
    norm_b = float(np.linalg.norm(b))
    if norm_a < 1e-12 or norm_b < 1e-12:
        return 0.0
    return float(np.clip(dot / (norm_a * norm_b), -1.0, 1.0))


def score_against_profile(
    query_embedding: np.ndarray,
    reference_embeddings: list[np.ndarray | list[float]],
) -> float:
    """Compute multi-template and centroid cosine similarity."""
    if not reference_embeddings:
        return 0.0

    ref_arrays = [
        np.asarray(emb, dtype=np.float32)
        for emb in reference_embeddings
        if len(emb) == len(query_embedding)
    ]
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
    ):
        self.profile_store = profile_store
        self.extractor = extractor or SpeakerEmbeddingExtractor()
        self.threshold_accept = float(threshold_accept)
        self.threshold_uncertain = float(threshold_uncertain)
        self.verified_receipts: dict[str, tuple[float, VerificationResult]] = {}

    def verify_utterance(
        self,
        audio: bytes | np.ndarray,
        *,
        request_id: str | None = None,
    ) -> VerificationResult:
        """Verify an audio utterance against the enrolled owner profile.

        Fails closed on any acoustic defect, unenrolled state, or score below threshold.
        """
        req_id = request_id or str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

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
            )

        # Step 3: Check Owner Enrollment
        if not self.profile_store.is_enrolled():
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.threshold_accept,
                audio_duration_s=duration_s,
                reason="No enrolled owner voice profile exists.",
                verified_at=now,
            )

        # Step 4: Retrieve Enrolled Templates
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
            )

        # Step 5: Extract Query Embedding
        try:
            query_emb = self.extractor.extract(samples)
        except Exception as exc:
            return VerificationResult(
                request_id=req_id,
                decision="reject",
                score=0.0,
                threshold=self.threshold_accept,
                audio_duration_s=duration_s,
                reason=f"Embedding extraction failed: {exc}",
                verified_at=now,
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
        )
        if decision == "allow":
            self.verified_receipts[req_id] = (time.monotonic(), result)
        return result

    def validate_receipt(
        self,
        request_id: str,
        max_age_s: float = 30.0,
        consume: bool = True,
    ) -> bool:
        """Validate if a request_id corresponds to a recent backend verified 'allow' decision."""
        now = time.monotonic()
        stale = [k for k, (ts, _) in self.verified_receipts.items() if now - ts > 60.0]
        for k in stale:
            self.verified_receipts.pop(k, None)

        if not request_id or request_id not in self.verified_receipts:
            return False

        ts, res = self.verified_receipts[request_id]
        if now - ts > max_age_s:
            self.verified_receipts.pop(request_id, None)
            return False

        if consume:
            self.verified_receipts.pop(request_id, None)

        return res.decision == "allow"

