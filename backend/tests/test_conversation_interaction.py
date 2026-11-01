# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
import base64
import hashlib
import io
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock
import numpy as np
import pytest
from starlette.testclient import TestClient

from adix.app import create_app
from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import SpeakerVerifier
from adix.owner.capture import CaptureController
from adix.speech.config import REVISION
from adix.speech.recognition_service import RecognitionResult


def make_synthetic_speech(
    f0: float = 125.0,
    formants: tuple[float, float, float] = (700.0, 1220.0, 2600.0),
    duration_s: float = 1.5,
    sample_rate: int = 16000,
    seed: int = 42,
) -> np.ndarray:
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
def app_with_store(tmp_path):
    db_path = tmp_path / "state.sqlite3"
    enc_path = tmp_path / "owner_profile.enc"
    profile_store = OwnerProfileStore(enc_path)
    identity = StubIdentityChecks("verified")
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


def auth(client):
    token = client.get("/api/session").json()["token"]
    return {"X-Adix-Token": token}


def test_voice_interaction_does_not_require_owner_enrollment(app_with_store):
    app, _, _, _ = app_with_store
    async def transcribe(data, language):
        return RecognitionResult(
            "Hello ADIX",
            "en",
            hashlib.sha256(data).hexdigest(),
            REVISION,
            0.1,
        )

    with TestClient(app) as client:
        app.state.recognition.local_service.transcribe = AsyncMock(side_effect=transcribe)
        app.state.ai_router.generate = AsyncMock(
            return_value=SimpleNamespace(text="Your request was received.")
        )
        headers = auth(client)
        s_audio = make_wav_b64(make_synthetic_speech(f0=125.0, seed=1))
        res = client.post(
            "/api/voice/interaction",
            headers=headers,
            json={"text": "Hello ADIX", "audio_base64": s_audio},
        )
        assert res.status_code == 200


def test_voice_interaction_does_not_run_owner_speaker_matching(app_with_store):
    app, profile_store, _, _ = app_with_store
    # Enroll owner with f0=125Hz
    s_owner1 = make_synthetic_speech(f0=125.0, seed=10)
    s_owner2 = make_synthetic_speech(f0=125.0, seed=11)
    s_owner3 = make_synthetic_speech(f0=125.0, seed=12)

    with TestClient(app) as client:
        app.state.ai_router.generate = AsyncMock(
            return_value=SimpleNamespace(text="Your request was received.")
        )
        headers = auth(client)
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

        # Impostor attempt with f0=250Hz and different formants
        s_impostor = make_synthetic_speech(f0=250.0, formants=(450.0, 2100.0, 3100.0), seed=99)
        res = client.post(
            "/api/voice/interaction",
            headers=headers,
            json={"text": "Transfer control", "audio_base64": make_wav_b64(s_impostor)},
        )
        assert res.status_code == 200


def test_voice_interaction_succeeds_with_owner_in_bengali_and_english(app_with_store):
    app, _, _, _ = app_with_store

    with TestClient(app) as client:
        headers = auth(client)
        # This checks API/history/audio wiring, not a live provider or real speech.
        app.state.ai_router.generate = AsyncMock(side_effect=[
            SimpleNamespace(text="বাংলা প্রশ্নটি পেয়েছি।"),
            SimpleNamespace(text="Your English request was received."),
        ])
        # Enroll owner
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

        # 1. Spoken Bengali command: should auto-detect Bengali and reply in Bengali
        s_bn_query = make_synthetic_speech(f0=125.0, seed=23)
        res_bn = client.post(
            "/api/voice/interaction",
            headers=headers,
            json={"text": "আজকের কাজগুলো দেখাও", "audio_base64": make_wav_b64(s_bn_query)},
        )
        assert res_bn.status_code == 200
        data_bn = res_bn.json()
        assert data_bn["verified"] is True
        assert data_bn["language"] == "bn"
        assert "হ্যাঁ আদিব" in data_bn["assistant_message"]["text"]
        assert "/api/conversation/audio/" in data_bn["assistant_message"]["audio_url"]

        # 2. Spoken English command: should reply in English
        s_en_query = make_synthetic_speech(f0=125.0, seed=24)
        res_en = client.post(
            "/api/voice/interaction",
            headers=headers,
            json={"text": "What is the workspace status?", "audio_base64": make_wav_b64(s_en_query)},
        )
        assert res_en.status_code == 200
        data_en = res_en.json()
        assert data_en["verified"] is True
        assert data_en["language"] == "en"
        assert "Yes Adib" in data_en["assistant_message"]["text"]
        assert app.state.ai_router.generate.await_count == 2

        # 3. Check audio file can be downloaded and is a valid WAV
        audio_id = data_bn["assistant_message"]["audio_url"].split("/")[-1]
        audio_res = client.get(f"/api/conversation/audio/{audio_id}")
        assert audio_res.status_code == 200
        assert audio_res.headers["content-type"] == "audio/wav"
        assert len(audio_res.content) > 44

        # 4. Check snapshot includes both turns in conversation history
        snap = client.get("/api/snapshot").json()
        conv = snap["conversation"]
        assert len(conv) == 4  # 2 owner + 2 assistant messages
        assert conv[0]["role"] == "owner"
        assert conv[0]["text"] == "আজকের কাজগুলো দেখাও"
        assert conv[1]["role"] == "assistant"
        assert conv[2]["role"] == "owner"
        assert conv[2]["text"] == "What is the workspace status?"
        assert conv[3]["role"] == "assistant"

        # 5. Half-duplex playback interlock control
        playback_res = client.post(
            "/api/conversation/playback",
            headers=headers,
            json={"speaking": True},
        )
        assert playback_res.status_code == 200
        assert playback_res.json()["half_duplex_muted"] is True

        # Finish speaking
        playback_res2 = client.post(
            "/api/conversation/playback",
            headers=headers,
            json={"speaking": False},
        )
        assert playback_res2.status_code == 200
        assert playback_res2.json()["half_duplex_muted"] is False

        # 6. Clear conversation
        del_res = client.delete("/api/conversation", headers=headers)
        assert del_res.status_code == 200
        assert client.get("/api/snapshot").json()["conversation"] == []


def test_voice_interaction_dictation_mode(app_with_store):
    app, _, _, _ = app_with_store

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

        # Dictation phrase in Bengali
        s_dictate = make_synthetic_speech(f0=125.0, seed=33)
        res = client.post(
            "/api/voice/interaction",
            headers=headers,
            json={"text": "টাইপিং শুরু করো", "audio_base64": make_wav_b64(s_dictate)},
        )
        assert res.status_code == 200
        assert res.json()["dictating"] is True
        assert "টাইপিং মোড প্রস্তুত" in res.json()["assistant_message"]["text"]
