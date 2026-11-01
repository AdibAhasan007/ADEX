# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
import numpy as np
import pytest
from starlette.testclient import TestClient

from adix.app import create_app
from adix.owner.capture import CaptureController, EnergyVAD, FRAME_SIZE
from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import SpeakerEmbeddingExtractor, SpeakerVerifier
import io
import wave


def make_synthetic_speech(
    f0: float = 125.0,
    formants: tuple[float, float, float] = (700.0, 1220.0, 2600.0),
    duration_s: float = 1.5,
    sample_rate: int = 16000,
    seed: int = 42,
) -> np.ndarray:
    """Generate realistic synthetic vocalic speech."""
    rng = np.random.default_rng(seed)
    n_samples = int(duration_s * sample_rate)
    t = np.arange(n_samples) / sample_rate

    glottal = np.zeros(n_samples, dtype=np.float32)
    for harmonic in range(1, 15):
        amp = 1.0 / (harmonic**1.1)
        glottal += amp * np.sin(2 * np.pi * f0 * harmonic * t)

    signal = np.zeros(n_samples, dtype=np.float32)
    for f_res in formants:
        bandwidth = f_res / 8.0
        resonance = np.sin(2 * np.pi * f_res * t) * np.exp(-t * bandwidth * 0.1)
        signal += glottal * resonance

    envelope = (0.5 + 0.5 * np.sin(2 * np.pi * 3.0 * t)) ** 2
    signal = signal * envelope
    noise = rng.normal(0, 0.02, n_samples).astype(np.float32)
    signal = signal + noise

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
# VAD Tests
# -------------------------------------------------------------------------

def test_vad_detects_speech_and_segments_utterance():
    vad = EnergyVAD()
    assert vad.in_speech is False

    # Feed leading silence (10 frames = 200 ms)
    silence_frame = np.zeros(FRAME_SIZE, dtype=np.float32)
    for _ in range(10):
        done, utt = vad.process_frame(silence_frame)
        assert done is False
        assert utt is None
        assert vad.in_speech is False

    # Feed 1.0 second of speech (50 frames of 20 ms each)
    speech = make_synthetic_speech(duration_s=1.0)
    for i in range(0, len(speech), FRAME_SIZE):
        chunk = speech[i : i + FRAME_SIZE]
        if len(chunk) == FRAME_SIZE:
            done, utt = vad.process_frame(chunk)
            assert done is False
            assert utt is None

    assert vad.in_speech is True

    # Feed hangover silence (25 frames = 500 ms)
    completed_utt = None
    for _ in range(25):
        done, utt = vad.process_frame(silence_frame)
        if done:
            completed_utt = utt
            break

    assert completed_utt is not None
    assert len(completed_utt) >= 16000 * 0.9
    assert vad.in_speech is False


def test_vad_discards_short_clicks():
    vad = EnergyVAD()

    # Feed 4 frames (80 ms) of speech followed by silence
    speech_frame = np.ones(FRAME_SIZE, dtype=np.float32) * 0.1
    silence_frame = np.zeros(FRAME_SIZE, dtype=np.float32)

    for _ in range(4):
        vad.process_frame(speech_frame)

    for _ in range(25):
        done, utt = vad.process_frame(silence_frame)
        assert done is False
        assert utt is None

    assert vad.in_speech is False


def test_vad_bounds_maximum_duration():
    vad = EnergyVAD(max_duration_s=2.0)

    # Feed 3.0 seconds of continuous speech frames
    speech_frame = np.ones(FRAME_SIZE, dtype=np.float32) * 0.05
    completed = False
    for _ in range(150):  # 150 * 20ms = 3.0s
        done, utt = vad.process_frame(speech_frame)
        if done:
            completed = True
            assert len(utt) >= 16000 * 1.9
            break

    assert completed is True


# -------------------------------------------------------------------------
# CaptureController State & Interlock Tests
# -------------------------------------------------------------------------

def test_capture_controller_unmute_fails_without_enrolled_profile(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    verifier = SpeakerVerifier(profile_store=store)
    controller = CaptureController(profile_store=store, verifier=verifier)

    with pytest.raises(ValueError, match="trusted owner verification"):
        controller.unmute()

    assert controller.capturing is False
    assert controller.state == "mic_off"


def test_capture_controller_unmute_fails_with_empty_embeddings(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    store.enroll("S-1-5-21-test", sample_count=0, embeddings=[])
    verifier = SpeakerVerifier(profile_store=store)
    controller = CaptureController(profile_store=store, verifier=verifier)

    with pytest.raises(ValueError, match="trusted owner verification"):
        controller.unmute()

    assert controller.capturing is False
    assert controller.state == "mic_off"


def test_capture_controller_unmute_succeeds_with_enrolled_embeddings(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    extractor = SpeakerEmbeddingExtractor()
    sample = make_synthetic_speech(f0=120.0, seed=1)
    store.enroll("S-1-5-21-test", sample_count=1, embeddings=[extractor.extract(sample).tolist()])

    verifier = SpeakerVerifier(profile_store=store, extractor=extractor)
    controller = CaptureController(profile_store=store, verifier=verifier)

    status = controller.unmute()
    assert status["capturing"] is True
    assert status["state"] == "armed"
    assert controller.capturing is True

    # Mute resets
    mute_status = controller.mute()
    assert mute_status["capturing"] is False
    assert mute_status["state"] == "mic_off"


def test_capture_controller_half_duplex_interlock(tmp_path):
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    extractor = SpeakerEmbeddingExtractor()
    sample = make_synthetic_speech(f0=120.0, seed=2)
    store.enroll("S-1-5-21-test", sample_count=1, embeddings=[extractor.extract(sample).tolist()])

    verifier = SpeakerVerifier(profile_store=store, extractor=extractor)
    controller = CaptureController(profile_store=store, verifier=verifier)
    controller.unmute()
    assert controller.state == "armed"

    # Assistant starts speaking (TTS)
    controller.set_speaking(True)
    assert controller.half_duplex_muted is True
    assert controller.state == "speaking_muted"

    # Frames pushed during assistant speech are ignored
    frame = np.ones(FRAME_SIZE, dtype=np.float32) * 0.1
    res = controller.push_frame(frame)
    assert res is None
    assert controller.rms_level == 0.0

    # Assistant stops speaking
    controller.set_speaking(False)
    assert controller.half_duplex_muted is False
    assert controller.state == "armed"


# -------------------------------------------------------------------------
# API Endpoints & Invariant Gate Tests
# -------------------------------------------------------------------------

def test_api_audio_endpoints(tmp_path):
    db_path = tmp_path / "state.sqlite3"
    profile_path = tmp_path / "owner.enc"

    store = OwnerProfileStore(path=profile_path)
    extractor = SpeakerEmbeddingExtractor()
    owner_sample = make_synthetic_speech(f0=120.0, seed=10)
    store.enroll("S-1-5-21-test", sample_count=1, embeddings=[extractor.extract(owner_sample).tolist()])

    verifier = SpeakerVerifier(profile_store=store, extractor=extractor)
    controller = CaptureController(profile_store=store, verifier=verifier)

    app = create_app(
        db_path,
        manage_runtime=False,
        owner_profile=store,
        speaker_verifier=verifier,
        capture_controller=controller,
        allow_test_bypass=True,
    )

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        # Check capture status initial
        status_res = client.get("/api/audio/capture/status")
        assert status_res.status_code == 200
        assert status_res.json()["capturing"] is False

        # Attempting utterance while capture is not armed returns 409
        owner_wav = make_wav_bytes(owner_sample)
        res_not_armed = client.post(
            "/api/audio/utterance",
            headers={**headers, "Content-Type": "audio/wav"},
            content=owner_wav,
        )
        assert res_not_armed.status_code == 409
        assert "not enabled" in res_not_armed.json()["detail"].lower()

        # Arm capture via unmute control
        unmute_res = client.post("/api/control", headers=headers, json={"action": "unmute"})
        assert unmute_res.status_code == 200
        assert unmute_res.json()["capturing"] is True

        # Snapshot reflects capturing == True
        snap = client.get("/api/snapshot").json()
        assert snap["voice"]["capturing"] is True

        # Post owner audio -> verified: True, decision: allow
        res_owner = client.post(
            "/api/audio/utterance",
            headers={**headers, "Content-Type": "audio/wav"},
            content=owner_wav,
        )
        assert res_owner.status_code == 200
        data_owner = res_owner.json()
        assert data_owner["verified"] is True
        assert data_owner["decision"] == "allow"
        assert data_owner["score"] >= 0.75

        # Post impostor audio -> verified: False, decision: reject
        impostor_sample = make_synthetic_speech(f0=240.0, seed=11)
        impostor_wav = make_wav_bytes(impostor_sample)
        res_impostor = client.post(
            "/api/audio/utterance",
            headers={**headers, "Content-Type": "audio/wav"},
            content=impostor_wav,
        )
        assert res_impostor.status_code == 200
        data_impostor = res_impostor.json()
        assert data_impostor["verified"] is False
        assert data_impostor["decision"] == "reject"
        assert data_impostor["score"] < 0.60

        # Physical stop turns off capturing
        stop_res = client.post("/api/control", headers=headers, json={"action": "stop"})
        assert stop_res.status_code == 200
        assert stop_res.json()["capturing"] is False
        assert client.get("/api/snapshot").json()["voice"]["capturing"] is False
