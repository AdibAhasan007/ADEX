import io
import wave
import numpy as np
import pytest

from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import (
    AudioQualityGate,
    SpeakerEmbeddingExtractor,
    SpeakerVerifier,
    compute_log_mel_spectrogram,
    cosine_similarity,
    score_against_profile,
)


def make_synthetic_speech(
    f0: float = 125.0,
    formants: tuple[float, float, float] = (700.0, 1220.0, 2600.0),
    duration_s: float = 1.5,
    sample_rate: int = 16000,
    seed: int = 42,
) -> np.ndarray:
    """Generate realistic synthetic vocalic speech with harmonics, formants, and syllable modulation."""
    rng = np.random.default_rng(seed)
    n_samples = int(duration_s * sample_rate)
    t = np.arange(n_samples) / sample_rate

    # Glottal pulse train with harmonics
    glottal = np.zeros(n_samples, dtype=np.float32)
    for harmonic in range(1, 15):
        amp = 1.0 / (harmonic**1.1)
        glottal += amp * np.sin(2 * np.pi * f0 * harmonic * t)

    # Apply formant resonances
    signal = np.zeros(n_samples, dtype=np.float32)
    for f_res in formants:
        bandwidth = f_res / 8.0
        # Simple resonant excitation
        resonance = np.sin(2 * np.pi * f_res * t) * np.exp(-t * bandwidth * 0.1)
        signal += glottal * resonance

    # Syllabic envelope (approx 3 syllables per second)
    syllable_rate = 3.0
    envelope = (0.5 + 0.5 * np.sin(2 * np.pi * syllable_rate * t)) ** 2
    signal = signal * envelope

    # Slight breath noise
    noise = rng.normal(0, 0.02, n_samples).astype(np.float32)
    signal = signal + noise

    # Normalize to typical conversational speech level (RMS ~ 0.1)
    rms = np.sqrt(np.mean(signal**2))
    if rms > 1e-6:
        signal = (signal / rms) * 0.1
    return np.clip(signal, -0.95, 0.95).astype(np.float32)


def make_wav_bytes(samples: np.ndarray, sample_rate: int = 16000) -> bytes:
    """Pack 1D float32 samples into a valid mono 16-bit PCM WAV."""
    int_samples = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(int_samples.tobytes())
    return buf.getvalue()


# -------------------------------------------------------------------------
# Quality Gate Tests
# -------------------------------------------------------------------------

def test_quality_gate_valid_speech():
    speech = make_synthetic_speech(duration_s=1.2)
    ok, msg = AudioQualityGate.validate(speech)
    assert ok is True
    assert "passed" in msg.lower()


def test_quality_gate_rejects_too_short():
    short = make_synthetic_speech(duration_s=0.3)
    ok, msg = AudioQualityGate.validate(short)
    assert ok is False
    assert "too short" in msg.lower()


def test_quality_gate_rejects_too_long():
    long_audio = np.zeros(16000 * 25, dtype=np.float32)
    ok, msg = AudioQualityGate.validate(long_audio)
    assert ok is False
    assert "exceeds maximum" in msg.lower()


def test_quality_gate_rejects_silent():
    silent = np.zeros(16000 * 2, dtype=np.float32)
    ok, msg = AudioQualityGate.validate(silent)
    assert ok is False
    assert "energy too low" in msg.lower()


def test_quality_gate_rejects_clipped():
    clipped = np.ones(16000 * 2, dtype=np.float32)
    ok, msg = AudioQualityGate.validate(clipped)
    assert ok is False
    assert "clipped" in msg.lower() or "zero variance" in msg.lower()


# -------------------------------------------------------------------------
# Feature Extraction & Embedding Tests
# -------------------------------------------------------------------------

def test_log_mel_spectrogram_shape():
    speech = make_synthetic_speech(duration_s=1.0)
    spec = compute_log_mel_spectrogram(speech)
    assert spec.ndim == 2
    assert spec.shape[1] == 80
    assert np.all(np.isfinite(spec))


def test_embedding_extractor_l2_normalized():
    extractor = SpeakerEmbeddingExtractor()
    speech = make_synthetic_speech(duration_s=1.5)
    emb = extractor.extract(speech)

    assert isinstance(emb, np.ndarray)
    assert emb.shape == (192,)
    assert pytest.approx(float(np.linalg.norm(emb)), rel=1e-4) == 1.0


def test_cosine_similarity_properties():
    vec_a = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    vec_b = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    vec_c = np.array([1.0, 0.0, 0.0], dtype=np.float32)

    assert pytest.approx(cosine_similarity(vec_a, vec_c)) == 1.0
    assert pytest.approx(cosine_similarity(vec_a, vec_b)) == 0.0
    assert pytest.approx(cosine_similarity(vec_a, np.zeros(3, dtype=np.float32))) == 0.0


def test_speaker_differentiation():
    extractor = SpeakerEmbeddingExtractor()

    # Owner: f0 = 120 Hz, resonant formants
    owner_1 = make_synthetic_speech(f0=120.0, formants=(700, 1220, 2600), seed=1)
    owner_2 = make_synthetic_speech(f0=120.0, formants=(700, 1220, 2600), seed=2)

    # Impostor: f0 = 240 Hz, high formants
    impostor = make_synthetic_speech(f0=240.0, formants=(450, 2100, 2800), seed=3)

    emb_owner_1 = extractor.extract(owner_1)
    emb_owner_2 = extractor.extract(owner_2)
    emb_impostor = extractor.extract(impostor)

    sim_same_speaker = cosine_similarity(emb_owner_1, emb_owner_2)
    sim_diff_speaker = cosine_similarity(emb_owner_1, emb_impostor)

    assert sim_same_speaker > 0.85
    assert sim_diff_speaker < 0.60
    assert sim_same_speaker > sim_diff_speaker + 0.25


# -------------------------------------------------------------------------
# Verifier Gate & Decision Boundary Tests
# -------------------------------------------------------------------------

def test_verifier_rejects_when_unenrolled(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    verifier = SpeakerVerifier(profile_store=store)

    speech = make_synthetic_speech(duration_s=1.5)
    res = verifier.verify_utterance(speech)

    assert res.decision == "reject"
    assert res.score == 0.0
    assert "No enrolled owner" in res.reason


def test_verifier_allows_enrolled_owner(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    extractor = SpeakerEmbeddingExtractor()

    # Generate 3 enrollment samples for owner (Bengali & English speech simulations)
    owner_sample_1 = make_synthetic_speech(f0=120.0, formants=(700, 1220, 2600), seed=10)
    owner_sample_2 = make_synthetic_speech(f0=120.0, formants=(700, 1220, 2600), seed=11)
    owner_sample_3 = make_synthetic_speech(f0=120.0, formants=(700, 1220, 2600), seed=12)

    embs = [
        extractor.extract(owner_sample_1).tolist(),
        extractor.extract(owner_sample_2).tolist(),
        extractor.extract(owner_sample_3).tolist(),
    ]
    store.enroll("S-1-5-21-12345", sample_count=3, embeddings=embs)

    verifier = SpeakerVerifier(profile_store=store, extractor=extractor)

    # Test fresh owner utterance
    owner_query = make_synthetic_speech(f0=120.0, formants=(700, 1220, 2600), seed=13)
    res = verifier.verify_utterance(owner_query)

    assert res.decision == "allow"
    assert res.score >= 0.75
    assert res.audio_duration_s == pytest.approx(1.5, rel=0.1)
    assert res.reason == "Owner voice verified."


def test_verifier_rejects_impostor(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    extractor = SpeakerEmbeddingExtractor()

    # Enroll owner
    owner_sample = make_synthetic_speech(f0=120.0, formants=(700, 1220, 2600), seed=20)
    store.enroll(
        "S-1-5-21-12345",
        sample_count=1,
        embeddings=[extractor.extract(owner_sample).tolist()],
    )

    verifier = SpeakerVerifier(profile_store=store, extractor=extractor)

    # Query with distinct impostor voice
    impostor_query = make_synthetic_speech(f0=240.0, formants=(450, 2100, 2800), seed=21)
    res = verifier.verify_utterance(impostor_query)

    assert res.decision == "reject"
    assert res.score < 0.60
    assert "failed" in res.reason.lower()


def test_verifier_handles_uncertain_boundary(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")

    # Create synthetic reference embedding
    ref = np.zeros(192, dtype=np.float32)
    ref[0] = 1.0
    store.enroll("S-1-5-21-12345", sample_count=1, embeddings=[ref.tolist()])

    # Mock extractor to produce an embedding with cosine similarity exactly 0.56 in [0.54, 0.58)
    angle = np.arccos(0.56)
    crafted = np.zeros(192, dtype=np.float32)
    crafted[0] = np.cos(angle)
    crafted[1] = np.sin(angle)

    class MockExtractor:
        def extract(self, _samples):
            return crafted

    uncertain_verifier = SpeakerVerifier(profile_store=store, extractor=MockExtractor())
    speech = make_synthetic_speech(duration_s=1.0)
    res = uncertain_verifier.verify_utterance(speech)

    assert res.decision == "uncertain"
    assert 0.54 <= res.score < 0.58
    assert "uncertain" in res.reason.lower()


def test_verifier_with_binary_wav_bytes(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    extractor = SpeakerEmbeddingExtractor()

    owner_speech = make_synthetic_speech(f0=125.0, seed=30)
    store.enroll(
        "S-1-5-21-12345",
        sample_count=1,
        embeddings=[extractor.extract(owner_speech).tolist()],
    )

    verifier = SpeakerVerifier(profile_store=store, extractor=extractor)

    wav_bytes = make_wav_bytes(owner_speech)
    res = verifier.verify_utterance(wav_bytes)

    assert res.decision == "allow"
    assert res.score >= 0.75

    # Corrupt WAV bytes fail safe to reject
    corrupt_res = verifier.verify_utterance(b"not a wav file")
    assert corrupt_res.decision == "reject"
    assert corrupt_res.score == 0.0


def test_score_against_empty_or_mismatched_profile():
    query = np.ones(192, dtype=np.float32)
    assert score_against_profile(query, []) == 0.0

    # Mismatched dimension
    mismatched = [np.ones(50, dtype=np.float32)]
    assert score_against_profile(query, mismatched) == 0.0
