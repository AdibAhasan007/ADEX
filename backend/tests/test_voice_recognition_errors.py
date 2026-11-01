"""Public error contracts keep private worker detail out of HTTP and logs."""

import base64
import logging
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient
import pytest

from adix.app import create_app
from adix.speech.recognition_service import RecognitionError
from test_owner_validation_service import audio


@pytest.mark.parametrize("persona", [False, True])
@pytest.mark.parametrize("code,status", [
    ("resource_exhausted", 503), ("setup_required", 503), ("worker_failed", 503),
    ("timeout", 504), ("busy", 409), ("no_speech", 400), ("unsupported_language", 400),
    ("invalid_audio", 400),
])
def test_recognition_failure_has_safe_specific_public_status(tmp_path, caplog, persona, code, status):
    app = create_app(tmp_path / "state.db", manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        app.state.owner_profile.enroll("synthetic fixture", embeddings=[[0.1] * 192], sample_count=3)
        failure = ValueError("PRIVATE-WORKER-DETAIL") if code == "invalid_audio" else RecognitionError("PRIVATE-WORKER-DETAIL", code=code)
        app.state.local_recognition.transcribe = AsyncMock(side_effect=failure)
        app.state.verifier.verify_utterance = Mock(side_effect=AssertionError("Failed ASR reached verification"))
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        body = {"audio_base64": base64.b64encode(audio()).decode(), "language": "en"}
        if code == "invalid_audio":
            body["audio_base64"] = base64.b64encode(b"invalid WAV fixture").decode()
        if persona:
            body["text"] = "Call Mimi"
        with caplog.at_level(logging.WARNING, logger="adix.voice"):
            response = client.post("/api/voice/interaction", json=body, headers=headers)
        assert response.status_code == status
        assert response.json()["code"] == code
        assert response.json()["stage"] == "recognition"
        assert "PRIVATE" not in response.text
        assert "PRIVATE" not in caplog.text
        if code == "resource_exhausted":
            assert "memory" in response.json()["detail"].lower()
            assert "speak clearly" not in response.text.lower()
        if persona:
            assert "No persona was changed" in response.json()["detail"]
        app.state.verifier.verify_utterance.assert_not_called()
        assert app.state.store.conversation() == []
        assert app.state.persona.active == "adex"


@pytest.mark.parametrize("defect,code,status", [
    ("route", "recognition_route_required", 503),
    ("consent", "cloud_consent_required", 403),
    ("capability", "recognition_audio_capability_required", 503),
])
def test_cloud_recognition_setup_failure_is_actionable_without_local_fallback(tmp_path, defect, code, status):
    app = create_app(tmp_path / "state.db", manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        app.state.owner_profile.enroll("synthetic fixture", embeddings=[[0.1] * 192], sample_count=3)
        app.state.ai_settings.update_general_settings({"mode": "cloud_only", "cloud_enabled": defect != "consent",
            "routing": {} if defect == "route" else {"speech_recognition": {"provider": "gemini", "model": "gemini-3.8-flash"}}})
        app.state.ai_settings.update_provider_config("gemini", {"enabled": True,
            "supported_capabilities": [] if defect == "capability" else ["audio"]})
        app.state.local_recognition.transcribe = AsyncMock(side_effect=AssertionError("Cloud mode started local ASR"))
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        response = client.post("/api/voice/interaction", headers=headers, json={
            "audio_base64": base64.b64encode(audio()).decode(), "language": "en",
        })
        assert response.status_code == status
        assert response.json()["code"] == code and response.json()["stage"] == "recognition"
        app.state.local_recognition.transcribe.assert_not_awaited()
        assert app.state.store.conversation() == []
