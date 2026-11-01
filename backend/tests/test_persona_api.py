"""Persona API integration with deterministic speech and authorization fixtures."""

import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
import uuid

from fastapi.testclient import TestClient
import pytest

from adix.app import create_app
from adix.speech.config import REVISION
from adix.speech.recognition_service import RecognitionResult
from test_owner_validation_service import audio


@pytest.fixture
def setup(tmp_path):
    app = create_app(tmp_path / "state.db", manage_runtime=False)
    with TestClient(app) as client:
        async def synthesize(text, language, gender, output):
            output = Path(output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(audio())
            return output
        app.state.conversation_speech.synthesize_to_file = AsyncMock(side_effect=synthesize)
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        yield app, client, headers


def payload(target="mimi", language="en"):
    return {"persona": target, "language": language, "request_id": str(uuid.uuid4())}


def test_default_adex_preserves_saved_female_preference(setup):
    app, client, headers = setup
    app.state.store.update_settings({"voice_gender": "female"})
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["settings"]["voice_gender"] == "female"
    assert snapshot["persona"]["active"] == "adex"
    assert snapshot["persona"]["gender"] == "male"
    assert snapshot["persona"]["state"] == "unverified"
    assert snapshot["engine_mode"] == "local_only"
    assert client.get("/api/persona/status").json() == snapshot["persona"]
    assert not snapshot["voice"]["capturing"]
    app.state.conversation_speech.synthesize_to_file.assert_not_awaited()


def test_manual_switch_requires_csrf_and_valid_voice_output_without_unlocking_tools(setup):
    app, client, headers = setup
    assert client.post("/api/persona/switch", json=payload()).status_code == 403
    response = client.post("/api/persona/switch", json=payload(), headers=headers)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["persona"]["active"] == "mimi" and result["persona"]["state"] == "ready"
    assert result["persona"]["voice"]["en"] == "af_heart"
    assert client.get(result["audio_url"]).status_code == 200
    assert client.get("/api/snapshot").json()["persona"]["active"] == "mimi"
    assert app.state.store.settings()["voice_gender"] == "male"
    assert client.post("/api/projects/build", json={"target": "web", "title": "no"}, headers=headers).status_code == 403
    assert client.post("/api/control", json={"action": "unmute"}, headers=headers).status_code == 409


def test_failed_voice_does_not_change_persona_or_echo_native_error(setup):
    from adix.speech.conversation_service import ConversationSpeechError
    app, client, headers = setup
    app.state.conversation_speech.synthesize_to_file.side_effect = ConversationSpeechError("PRIVATE-VOICE-ERROR")
    response = client.post("/api/persona/switch", json=payload(), headers=headers)
    assert response.status_code == 409
    assert "PRIVATE" not in response.text
    assert client.get("/api/persona/status").json()["active"] == "adex"


def test_cancel_before_delayed_request_is_exact_and_csrf_protected(setup):
    app, client, headers = setup
    body = payload()
    assert client.post("/api/persona/cancel", json={"request_id": body["request_id"]}).status_code == 403
    assert client.post("/api/persona/cancel", json={"request_id": body["request_id"]}, headers=headers).status_code == 200
    assert client.post("/api/persona/switch", json=body, headers=headers).status_code == 409
    app.state.conversation_speech.synthesize_to_file.assert_not_awaited()


@pytest.mark.parametrize("operation", ["cancel", "stop"])
def test_stop_and_cancel_join_pending_speech_without_late_theme_commit(setup, operation):
    app, client, headers = setup
    started, cleaned = threading.Event(), threading.Event()
    async def slow(*args):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cleaned.set()
    app.state.conversation_speech.synthesize_to_file.side_effect = slow
    body = payload()
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(client.post, "/api/persona/switch", json=body, headers=headers)
        assert started.wait(3)
        if operation == "cancel":
            response = client.post("/api/persona/cancel", json={"request_id": body["request_id"]}, headers=headers)
        else:
            response = client.post("/api/control", json={"action": "stop_all"}, headers=headers)
        assert response.status_code == 200, response.text
        assert pending.result(timeout=3).status_code == 409
    assert cleaned.is_set()
    assert client.get("/api/persona/status").json()["active"] == "adex"


def test_unrecognized_voice_request_never_activates_persona(setup):
    app, client, headers = setup
    from adix.speech.recognition_router import RecognitionRouterError
    app.state.recognition.transcribe = AsyncMock(side_effect=RecognitionRouterError("recognition_evidence_mismatch"))
    response = client.post("/api/voice/interaction", json={"text": "Call Mimi", "audio_base64": base64.b64encode(audio()).decode()}, headers=headers)
    assert response.status_code == 503
    assert response.json()["code"] == "recognition_evidence_mismatch"
    app.state.conversation_speech.synthesize_to_file.assert_not_awaited()


def test_authorized_switch_uses_backend_transcript_and_candidate_voice(tmp_path):
    app = create_app(tmp_path / "state.db", manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        app.state.owner_profile.enroll("synthetic fixture", embeddings=[[0.1] * 192], sample_count=3)
        app.state.verifier.verify_utterance = Mock(return_value=SimpleNamespace(decision="allow", audio_duration_s=1, request_id="fixture", reason="fixture"))
        app.state.verifier.validate_receipt = Mock(return_value=SimpleNamespace(valid=True, reason="fixture"))
        async def transcribe(data, language):
            return RecognitionResult("ADEX, Mimi koi?", "en", hashlib.sha256(data).hexdigest(), REVISION, 0.1)
        app.state.local_recognition.transcribe = AsyncMock(side_effect=transcribe)
        async def synthesize(text, language, gender, output):
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(audio())
            return output
        app.state.conversation_speech.synthesize_to_file = AsyncMock(side_effect=synthesize)
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        response = client.post("/api/voice/interaction", json={"audio_base64": base64.b64encode(audio()).decode(), "language": "en"}, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["persona"]["active"] == "mimi"
        assert response.json()["owner_message"]["text"] == "ADEX, Mimi koi?"
        assert app.state.conversation_speech.synthesize_to_file.await_args.args[2] == "female"


@pytest.mark.parametrize("action", ["mute", "stop_all"])
def test_stop_before_late_recognition_delivery_cannot_activate_persona(tmp_path, action):
    app = create_app(tmp_path / "state.db", manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        app.state.owner_profile.enroll("synthetic fixture", embeddings=[[0.1] * 192], sample_count=3)
        app.state.verifier.verify_utterance = Mock(return_value=SimpleNamespace(decision="allow", audio_duration_s=1, request_id="fixture", reason="fixture"))
        app.state.verifier.validate_receipt = Mock(return_value=SimpleNamespace(valid=True, reason="fixture"))
        started, release = threading.Event(), threading.Event()

        async def transcribe(data, language):
            # A completed recognition result may be delivered after Stop's worker
            # cancellation fanout. This fixture tests the route's own Stop guard.
            started.set()
            assert await asyncio.to_thread(release.wait, 3)
            return RecognitionResult("Call Mimi", "en", hashlib.sha256(data).hexdigest(), REVISION, 0.1)

        async def synthesize(text, language, gender, output):
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(audio())
            return output

        app.state.local_recognition.transcribe = AsyncMock(side_effect=transcribe)
        app.state.conversation_speech.synthesize_to_file = AsyncMock(side_effect=synthesize)
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(client.post, "/api/voice/interaction", json={"audio_base64": base64.b64encode(audio()).decode(), "language": "en"}, headers=headers)
            try:
                assert started.wait(3)
                response = client.post("/api/control", json={"action": action}, headers=headers)
                assert response.status_code == 200, response.text
            finally:
                release.set()
            assert pending.result(timeout=3).status_code == 409
        assert client.get("/api/persona/status").json()["active"] == "adex"
        app.state.conversation_speech.synthesize_to_file.assert_not_awaited()


def test_shutdown_closes_speech_even_if_persona_cleanup_fails(tmp_path):
    app = create_app(tmp_path / "state.db", manage_runtime=False)
    with pytest.raises(RuntimeError, match="fixture persona cleanup"):
        with TestClient(app):
            app.state.persona.close = AsyncMock(side_effect=RuntimeError("fixture persona cleanup"))
            speech_close = app.state.conversation_speech.close = AsyncMock()
    speech_close.assert_awaited_once()
