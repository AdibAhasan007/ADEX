# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
"""Tests for Voice Pipeline, Wake-Word False Positive Defense, and Owner Authentication Binding."""

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock
import numpy as np
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import SpeakerVerifier
from adix.owner.action_binding import ActionBinding
from adix.schemas import TaskRequest
from adix.speech.wakeword import WakeWordDetector


# --- 1. Wake-Word False Positive Acoustic Rejection ---
def test_wakeword_rejects_pure_tones_and_stationary_signals():
    """No acoustic input may claim a wake match while its model is unavailable."""
    detector = WakeWordDetector()
    sample_rate = 16000
    t = np.linspace(0, 1.0, sample_rate, endpoint=False)

    # 1. 440 Hz standard tone (A4)
    tone_440 = (0.25 * np.sin(2 * np.pi * 440.0 * t)).astype(np.float32)
    pcm_440 = (tone_440 * 32767).astype(np.int16).tobytes()
    res_440 = detector.detect_audio(pcm_440)
    assert res_440["detected"] is False
    assert res_440["state"] == "unavailable"

    # 2. 1000 Hz reference tone
    tone_1000 = (0.25 * np.sin(2 * np.pi * 1000.0 * t)).astype(np.float32)
    pcm_1000 = (tone_1000 * 32767).astype(np.int16).tobytes()
    res_1000 = detector.detect_audio(pcm_1000)
    assert res_1000["detected"] is False
    assert res_1000["state"] == "unavailable"

    # 3. Flat white noise
    noise = (0.04 * np.random.randn(sample_rate)).astype(np.float32)
    pcm_noise = (np.clip(noise, -1.0, 1.0) * 32767).astype(np.int16).tobytes()
    res_noise = detector.detect_audio(pcm_noise)
    assert res_noise["detected"] is False

    # 4. Silence
    silence = np.zeros(sample_rate, dtype=np.int16).tobytes()
    res_silence = detector.detect_audio(silence)
    assert res_silence["detected"] is False
    assert res_silence["state"] == "unavailable"


# --- 2. Tamper-Evident Utterance Receipt & Transcript Binding ---
def test_utterance_receipt_transcript_binding(tmp_path):
    """Verify that a receipt binds the verified transcript and prevents command alteration."""
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    dummy_emb = [0.1] * 192
    store.enroll(owner_sid="S-OWNER", embeddings=[dummy_emb], languages=["en", "bn"], sample_count=1)

    verifier = SpeakerVerifier(profile_store=store)

    # Mock extract to match enrolled embedding
    verifier.extractor.extract = lambda samples: np.array(dummy_emb, dtype=np.float32)

    # 1. Verify utterance with bound transcript "open visual studio"
    t = np.linspace(0, 1.0, 16000, endpoint=False)
    speech = (0.15 * np.sin(2 * np.pi * 150.0 * t) + 0.05 * np.sin(2 * np.pi * 500.0 * t)).astype(np.float32)
    pcm_bytes = (speech * 32767).astype(np.int16).tobytes()

    # Wrap in simple WAV
    import io
    import wave
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm_bytes)
    wav_data = buf.getvalue()

    result = verifier.verify_utterance(wav_data, transcript="open visual studio")
    assert result.decision == "allow"
    assert result.transcript == "open visual studio"
    req_id = result.request_id

    # 2. Validating matching command succeeds
    valid_res = verifier.validate_receipt(req_id, expected_text="open visual studio", consume=False)
    assert valid_res.valid is True
    assert valid_res.receipt.transcript == "open visual studio"

    # 3. Validating altered command fails with Transcript Mismatch
    mismatch_res = verifier.validate_receipt(req_id, expected_text="delete all system files", consume=False)
    assert mismatch_res.valid is False
    assert "Transcript mismatch" in mismatch_res.reason

    # 4. Consuming receipt prevents replay
    consumed_res = verifier.validate_receipt(req_id, expected_text="open visual studio", consume=True)
    assert consumed_res.valid is True

    # 5. Immediate second use triggers Replay Attack Detection
    replay_res = verifier.validate_receipt(req_id, expected_text="open visual studio", consume=True)
    assert replay_res.valid is False
    assert "Replay attack detected" in replay_res.reason


# --- 3. Receipt Expiration Window ---
def test_utterance_receipt_expiration(tmp_path):
    """Verify that receipts expire after max_age_s."""
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    dummy_emb = [0.1] * 192
    store.enroll(owner_sid="S-OWNER", embeddings=[dummy_emb], languages=["en"], sample_count=1)

    verifier = SpeakerVerifier(profile_store=store)
    verifier.extractor.extract = lambda samples: np.array(dummy_emb, dtype=np.float32)

    t = np.linspace(0, 1.0, 16000, endpoint=False)
    speech = (0.15 * np.sin(2 * np.pi * 150.0 * t)).astype(np.float32)
    pcm = (speech * 32767).astype(np.int16).tobytes()
    import io
    import wave
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm)

    res = verifier.verify_utterance(buf.getvalue(), transcript="check status")
    assert res.decision == "allow"
    req_id = res.request_id

    # Validate with max_age_s = 0.005 (simulate timeout with Windows timer resolution)
    time.sleep(0.06)
    exp_res = verifier.validate_receipt(req_id, max_age_s=0.005)
    assert exp_res.valid is False
    assert "expired" in exp_res.reason.lower()


# --- 4. API Endpoints Enforce Transcript Integrity and Replay Defense ---
def test_voice_intake_enforces_receipt_binding(tmp_path):
    """Verify that /api/voice/intake rejects altered transcripts and replayed receipts."""
    app = create_app(tmp_path / "test_state.sqlite3", manage_runtime=False, allow_test_bypass=True)

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}
        client.app.state.ai_router.generate = AsyncMock(
            return_value=SimpleNamespace(text="Your request was received.")
        )

        # Enroll owner
        client.app.state.owner_profile.enroll(
            owner_sid="S-OWNER",
            embeddings=[[0.1] * 192],
            languages=["en"],
            sample_count=1,
        )
        client.app.state.verifier.extractor.extract = lambda s: np.array([0.1] * 192, dtype=np.float32)

        # Generate audio and verify
        t = np.linspace(0, 1.0, 16000, endpoint=False)
        speech = (0.15 * np.sin(2 * np.pi * 150.0 * t)).astype(np.float32)
        pcm = (speech * 32767).astype(np.int16).tobytes()
        import io
        import wave
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(pcm)

        diagnostic = client.app.state.verifier.verify_utterance(buf.getvalue(), transcript="run tests")
        denied = client.post("/api/requests", json={"request_id": diagnostic.request_id, "text": "run tests"}, headers=headers)
        assert denied.status_code == 403
        assert "Action mismatch" in denied.json()["detail"]
        action = ActionBinding.for_request("POST", "/api/requests", TaskRequest(text="run tests").model_dump(exclude={"request_id", "audio_base64"}))
        v_res = client.app.state.verifier.verify_utterance(buf.getvalue(), transcript="run tests", bind_action=action)
        assert v_res.decision == "allow"
        req_id = v_res.request_id

        # 1. Submitting altered command "drop database" with receipt for "run tests" fails with 403
        bad_req = client.post(
            "/api/requests",
            json={"request_id": req_id, "text": "drop database"},
            headers=headers,
        )
        assert bad_req.status_code == 403
        assert "Transcript mismatch" in bad_req.json()["detail"]

        # Routine voice conversation no longer uses owner receipts. Native typing
        # and task routes retain action-bound receipt protection.
        conversation = client.post(
            "/api/voice/interaction",
            json={"request_id": req_id, "text": "run tests"},
            headers=headers,
        )
        assert conversation.status_code == 200
        dictate = client.post(
            "/api/desktop/dictate",
            json={"request_id": req_id, "text": "run tests"},
            headers=headers,
        )
        assert dictate.status_code == 403
        assert "Action mismatch" in dictate.json()["detail"]

        # 2. Submitting matching command succeeds and consumes receipt
        good_req = client.post(
            "/api/requests",
            json={"request_id": req_id, "text": "run tests"},
            headers=headers,
        )
        assert good_req.status_code == 200
        assert good_req.json()["accepted"] is True

        # 3. Replay attack: submitting same request_id again fails with 403
        replay_req = client.post(
            "/api/requests",
            json={"request_id": req_id, "text": "run tests"},
            headers=headers,
        )
        assert replay_req.status_code == 403
        assert "Replay attack detected" in replay_req.json()["detail"]
