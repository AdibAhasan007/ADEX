# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
import base64
import io
import wave
import numpy as np
import pytest
from starlette.testclient import TestClient

from adix.app import create_app
from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import SpeakerVerifier
from adix.owner.action_binding import ActionBinding
from adix.schemas import TaskRequest
from adix.owner.capture import CaptureController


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

    glottal = np.zeros(n_samples, dtype=np.float32)
    for harmonic in range(1, 15):
        amp = 1.0 / (harmonic**1.1)
        glottal += amp * np.sin(2 * np.pi * f0 * harmonic * t)

    signal = np.zeros(n_samples, dtype=np.float32)
    for f_res in formants:
        bandwidth = f_res / 8.0
        resonance = np.sin(2 * np.pi * f_res * t) * np.exp(-t * bandwidth * 0.1)
        signal += glottal * resonance

    syllable_rate = 3.0
    envelope = (0.5 + 0.5 * np.sin(2 * np.pi * syllable_rate * t)) ** 2
    signal = signal * envelope

    noise = rng.normal(0, 0.02, n_samples).astype(np.float32)
    signal = signal + noise

    rms = np.sqrt(np.mean(signal**2))
    if rms > 1e-6:
        signal = (signal / rms) * 0.1
    return np.clip(signal, -0.95, 0.95).astype(np.float32)


def make_wav_b64(samples: np.ndarray, sample_rate: int = 16000) -> str:
    """Pack 1D float32 samples into a valid mono 16-bit PCM WAV, returned as base64."""
    int_samples = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(int_samples.tobytes())
    return base64.b64encode(buf.getvalue()).decode("ascii")


class StubIdentityChecks:
    def __init__(self, state="verified"):
        self._state = state

    def snapshot(self):
        return {
            "available": True,
            "state": self._state,
            "account_name": "ADIB-PC\\Adib",
            "checked_at": "2026-10-19T10:00:00Z",
            "message": "Windows identity check verified.",
        }

    async def cancel(self):
        return False

    async def close(self):
        pass


@pytest.fixture
def test_setup(tmp_path):
    def factory(identity_state="verified"):
        db_path = tmp_path / "state.sqlite3"
        enc_path = tmp_path / "owner_profile.enc"
        profile_store = OwnerProfileStore(enc_path)
        identity = StubIdentityChecks(identity_state)
        verifier = SpeakerVerifier(profile_store)
        capture = CaptureController(profile_store, verifier)

        app = create_app(
            db_path,
            manage_runtime=False,
            owner_identity=identity,
            owner_profile=profile_store,
            speaker_verifier=verifier,
            capture_controller=capture,
            allow_test_bypass=True,
        )
        return app, profile_store, verifier, capture

    return factory


def auth(client):
    token = client.get("/api/session").json()["token"]
    return {"X-Adix-Token": token}


def test_enroll_requires_token(test_setup):
    app, _, _, _ = test_setup("verified")
    with TestClient(app) as client:
        # Without CSRF token: 403
        res = client.post("/api/owner/enroll", json={"samples": []})
        assert res.status_code == 403


def test_enroll_empty_or_legacy_payload_returns_501(test_setup):
    app, _, _, _ = test_setup("verified")
    with TestClient(app) as client:
        headers = auth(client)
        # Empty json
        res1 = client.post("/api/owner/enroll", headers=headers, json={})
        assert res1.status_code == 501
        assert "not implemented" in res1.json()["detail"].lower()

        # Legacy {"name": "Adib"}
        res2 = client.post("/api/owner/enroll", headers=headers, json={"name": "Adib"})
        assert res2.status_code == 501
        assert "not implemented" in res2.json()["detail"].lower()


def test_enroll_requires_verified_windows_identity(test_setup):
    # Setup with unverified Windows identity
    app, _, _, _ = test_setup("not_checked")
    with TestClient(app) as client:
        headers = auth(client)
        s1 = make_wav_b64(make_synthetic_speech(seed=1))
        payload = {
            "samples": [
                {"language": "bn", "audio_base64": s1},
                {"language": "bn", "audio_base64": s1},
                {"language": "en", "audio_base64": s1},
            ]
        }
        res = client.post("/api/owner/enroll", headers=headers, json=payload)
        assert res.status_code == 409
        assert "Verify Windows identity" in res.json()["detail"]


def test_enroll_rejects_fewer_than_3_samples(test_setup):
    app, _, _, _ = test_setup("verified")
    with TestClient(app) as client:
        headers = auth(client)
        s1 = make_wav_b64(make_synthetic_speech(seed=1))
        payload = {
            "samples": [
                {"language": "bn", "audio_base64": s1},
                {"language": "en", "audio_base64": s1},
            ]
        }
        res = client.post("/api/owner/enroll", headers=headers, json=payload)
        assert res.status_code == 422
        assert "at least 3 audio samples" in res.json()["detail"]


def test_enroll_rejects_missing_language(test_setup):
    app, _, _, _ = test_setup("verified")
    with TestClient(app) as client:
        headers = auth(client)
        s1 = make_wav_b64(make_synthetic_speech(seed=1))
        # 3 English samples, 0 Bengali samples
        payload = {
            "samples": [
                {"language": "en", "audio_base64": s1},
                {"language": "en", "audio_base64": s1},
                {"language": "en", "audio_base64": s1},
            ]
        }
        res = client.post("/api/owner/enroll", headers=headers, json=payload)
        assert res.status_code == 422
        assert "both Bengali ('bn') and English ('en')" in res.json()["detail"]


def test_enroll_rejects_silent_or_clipped_audio(test_setup):
    app, _, _, _ = test_setup("verified")
    with TestClient(app) as client:
        headers = auth(client)
        silent = np.zeros(16000 * 2, dtype=np.float32)
        s_silent = make_wav_b64(silent)
        s_good = make_wav_b64(make_synthetic_speech(seed=1))

        payload = {
            "samples": [
                {"language": "bn", "audio_base64": s_silent},
                {"language": "bn", "audio_base64": s_good},
                {"language": "en", "audio_base64": s_good},
            ]
        }
        res = client.post("/api/owner/enroll", headers=headers, json=payload)
        assert res.status_code == 422
        assert "failed quality gate" in res.json()["detail"] or "silent" in res.json()["detail"].lower()


def test_enroll_rejects_inconsistent_speakers(test_setup):
    app, _, _, _ = test_setup("verified")
    with TestClient(app) as client:
        headers = auth(client)
        # Owner speech: f0=120Hz
        s_owner1 = make_wav_b64(make_synthetic_speech(f0=120.0, seed=1))
        s_owner2 = make_wav_b64(make_synthetic_speech(f0=120.0, seed=2))
        # Impostor speech: female pitch 240Hz, completely different formants
        s_impostor = make_wav_b64(
            make_synthetic_speech(f0=240.0, formants=(450.0, 2100.0, 3100.0), seed=3)
        )

        payload = {
            "samples": [
                {"language": "bn", "audio_base64": s_owner1},
                {"language": "bn", "audio_base64": s_owner2},
                {"language": "en", "audio_base64": s_impostor},
            ]
        }
        res = client.post("/api/owner/enroll", headers=headers, json=payload)
        assert res.status_code == 422
        assert "do not match consistently" in res.json()["detail"]


def test_enroll_succeeds_with_consistent_bilingual_samples(test_setup):
    app, profile_store, _, capture = test_setup("verified")
    with TestClient(app) as client:
        headers = auth(client)
        # Consistent owner voice: f0=130Hz
        s1 = make_wav_b64(make_synthetic_speech(f0=130.0, seed=10))
        s2 = make_wav_b64(make_synthetic_speech(f0=130.0, seed=11))
        s3 = make_wav_b64(make_synthetic_speech(f0=130.0, seed=12))
        s4 = make_wav_b64(make_synthetic_speech(f0=130.0, seed=13))

        payload = {
            "samples": [
                {"language": "bn", "audio_base64": s1, "prompt_id": "bn-1"},
                {"language": "bn", "audio_base64": s2, "prompt_id": "bn-2"},
                {"language": "en", "audio_base64": s3, "prompt_id": "en-1"},
                {"language": "en", "audio_base64": s4, "prompt_id": "en-2"},
            ]
        }
        res = client.post("/api/owner/enroll", headers=headers, json=payload)
        assert res.status_code == 200
        data = res.json()
        assert data["enrolled"] is True
        assert data["sample_count"] == 4
        assert "bn" in data["languages"] and "en" in data["languages"]

        # Profile store on disk reflects enrolled
        assert profile_store.is_enrolled() is True
        assert len(profile_store.get_embeddings()) == 4

        # Snapshot reflects enrolled
        snap = client.get("/api/snapshot").json()
        assert snap["voice"]["owner_enrolled"] is True
        assert snap["voice"]["state"] == "ready"

        # Microphone can now be unmuted
        unmute_res = client.post("/api/control", headers=headers, json={"action": "unmute"})
        assert unmute_res.status_code == 200
        assert unmute_res.json()["capturing"] is True


def test_command_intake_gate_locked_when_unenrolled(test_setup):
    app, _, _, _ = test_setup("verified")
    with TestClient(app) as client:
        headers = auth(client)
        # Direct audio or client assertion when unenrolled -> 403
        s_owner = make_wav_b64(make_synthetic_speech(f0=130.0, seed=10))
        res = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "start dictation", "audio_base64": s_owner},
        )
        assert res.status_code == 403
        assert "owner voice profile is enrolled" in res.json()["detail"]


def test_command_intake_gate_rejects_typed_and_client_assertions_when_enrolled(test_setup):
    app, profile_store, _, _ = test_setup("verified")
    # Enroll owner first
    s_owner1 = make_synthetic_speech(f0=130.0, seed=10)
    s_owner2 = make_synthetic_speech(f0=130.0, seed=11)
    s_owner3 = make_synthetic_speech(f0=130.0, seed=12)

    with TestClient(app) as client:
        headers = auth(client)
        enroll_payload = {
            "samples": [
                {"language": "bn", "audio_base64": make_wav_b64(s_owner1)},
                {"language": "bn", "audio_base64": make_wav_b64(s_owner2)},
                {"language": "en", "audio_base64": make_wav_b64(s_owner3)},
            ]
        }
        client.post("/api/owner/enroll", headers=headers, json=enroll_payload)

        # 1. Typed command is rejected because typed_commands is False by default
        typed_res = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "delete project", "input_source": "typed"},
        )
        assert typed_res.status_code == 403
        assert "Typed commands are disabled" in typed_res.json()["detail"]

        # 2. Client asserting verified=True without audio or request_id is rejected
        assert_res = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "run task", "input_source": "voice", "verified": True},
        )
        assert assert_res.status_code == 403
        assert "Client-asserted verification is not permitted" in assert_res.json()["detail"]


def test_command_intake_gate_verifies_owner_audio_and_rejects_impostor(test_setup):
    app, _, verifier, capture = test_setup("verified")

    with TestClient(app) as client:
        headers = auth(client)
        # Enroll owner with f0=125Hz
        s_owner1 = make_synthetic_speech(f0=125.0, seed=20)
        s_owner2 = make_synthetic_speech(f0=125.0, seed=21)
        s_owner3 = make_synthetic_speech(f0=125.0, seed=22)

        client.post(
            "/api/owner/enroll",
            headers=headers,
            json={
                "samples": [
                    {"language": "bn", "audio_base64": make_wav_b64(s_owner1)},
                    {"language": "bn", "audio_base64": make_wav_b64(s_owner2)},
                    {"language": "en", "audio_base64": make_wav_b64(s_owner3)},
                ]
            },
        )

        # Impostor audio (f0=240Hz, different formants)
        s_impostor = make_synthetic_speech(f0=240.0, formants=(450.0, 2100.0, 3100.0), seed=99)
        imp_res = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "transfer money", "audio_base64": make_wav_b64(s_impostor)},
        )
        assert imp_res.status_code == 403
        assert "Speaker verification failed" in imp_res.json()["detail"]

        # Owner audio (f0=125Hz)
        s_owner_cmd = make_synthetic_speech(f0=125.0, seed=23)
        owner_res = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "আমার আজকের কাজগুলো বলো", "audio_base64": make_wav_b64(s_owner_cmd)},
        )
        assert owner_res.status_code == 200
        data = owner_res.json()
        assert data["accepted"] is True
        assert data["verified"] is True
        assert data["task"]["title"] == "আমার আজকের কাজগুলো বলো"
        assert data["task"]["status"] == "queued"

        # Verify task is visible in snapshot
        tasks = client.get("/api/snapshot").json()["tasks"]
        assert len(tasks) == 1
        assert tasks[0]["title"] == "আমার আজকের কাজগুলো বলো"


def test_command_intake_gate_with_verified_utterance_receipt(test_setup):
    app, _, verifier, capture = test_setup("verified")

    with TestClient(app) as client:
        headers = auth(client)
        # Enroll owner
        s_owner1 = make_synthetic_speech(f0=125.0, seed=30)
        s_owner2 = make_synthetic_speech(f0=125.0, seed=31)
        s_owner3 = make_synthetic_speech(f0=125.0, seed=32)

        client.post(
            "/api/owner/enroll",
            headers=headers,
            json={
                "samples": [
                    {"language": "bn", "audio_base64": make_wav_b64(s_owner1)},
                    {"language": "bn", "audio_base64": make_wav_b64(s_owner2)},
                    {"language": "en", "audio_base64": make_wav_b64(s_owner3)},
                ]
            },
        )

        # Unmute capture
        client.post("/api/control", headers=headers, json={"action": "unmute"})

        # Submit audio utterance via POST /api/audio/utterance
        owner_audio_bytes = base64.b64decode(make_wav_b64(make_synthetic_speech(f0=125.0, seed=33)))
        utt_res = client.post("/api/audio/utterance", headers=headers, content=owner_audio_bytes)
        assert utt_res.status_code == 200
        utt_data = utt_res.json()
        assert utt_data["verified"] is True
        req_id = utt_data["request_id"]

        # Acoustic diagnostics without backend transcription cannot authorize text.
        unbound = client.post(
            "/api/requests", headers=headers,
            json={"text": "Build autonomous website", "request_id": req_id},
        )
        assert unbound.status_code == 403
        assert "Transcript mismatch" in unbound.json()["detail"]

        # Service wiring fixture: simulate the trusted server transcription stage.
        # This does not establish a working production ASR/identity pipeline.
        action = ActionBinding.for_request("POST", "/api/requests", TaskRequest(text="Build autonomous website").model_dump(exclude={"request_id", "audio_base64"}))
        bound = verifier.verify_utterance(owner_audio_bytes, transcript="Build autonomous website", bind_action=action)
        req_id = bound.request_id
        task_res = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "Build autonomous website", "request_id": req_id},
        )
        assert task_res.status_code == 200
        assert task_res.json()["accepted"] is True
        assert task_res.json()["task"]["title"] == "Build autonomous website"

        # Re-using an invalid / fake receipt fails closed
        fake_res = client.post(
            "/api/requests",
            headers=headers,
            json={"text": "Build autonomous website", "request_id": "non-existent-receipt"},
        )
        assert fake_res.status_code == 403
        assert "Invalid or expired utterance verification receipt" in fake_res.json()["detail"]
