"""Production routes with controlled audio/evidence; no hardware acceptance."""

import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import threading
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.model_service import SpeakerEvidence, canonical_provenance
from adix.speech.config import REVISION
from adix.speech.recognition_service import RecognitionError, RecognitionResult
from test_pinned_enrollment_service import Identity, recordings
from test_owner_validation_service import audio


@pytest.fixture
def setup(tmp_path, monkeypatch):
    identity = Identity()
    monkeypatch.setattr("adix.owner.native.current_user_sid", lambda: "S-1-5-21-1001")
    app = create_app(tmp_path / "state.db", manage_runtime=False, owner_identity=identity)
    # Identity fixtures never invoke native dialogs and support lifecycle cleanup.
    identity.cancel = AsyncMock(return_value=False)
    identity.close = AsyncMock()
    with TestClient(app) as client:
        profile = app.state.pinned_profile
        profile.enroll("S-1-5-21-1001", [(language, SpeakerEvidence(tuple([0.0625] * 256), hashlib.sha256(data).hexdigest(), canonical_provenance())) for language, data in recordings()])
        app.state.owner_validation.readiness = lambda: {"model_valid": True, "runtime_pinned": True}
        async def extract(data):
            return SpeakerEvidence(tuple([0.0625] * 256), hashlib.sha256(data).hexdigest(), canonical_provenance())
        async def transcribe(data, language):
            return RecognitionResult("Hey ADIX, test phrase", language, hashlib.sha256(data).hexdigest(), REVISION, 0.1)
        app.state.speaker_model.extract = AsyncMock(side_effect=extract)
        app.state.local_recognition.transcribe = AsyncMock(side_effect=transcribe)
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        yield client, app, identity, headers


def challenge(client, headers):
    response = client.post("/api/owner/validation/challenge", json={"kind": "owner", "language": "en", "consent": True}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["challenge_id"]


def body(challenge_id):
    return {"challenge_id": challenge_id, "audio_base64": base64.b64encode(audio()).decode()}


def test_real_check_measures_without_unlocking_or_replacing_enrollment(setup):
    client, app, _, headers = setup
    before = app.state.pinned_profile.path.read_bytes()
    response = client.post("/api/owner/validation/submit", json=body(challenge(client, headers)), headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["summary"]["counts"]["owner"]["en"] == 1
    assert response.json()["summary"]["authorization_ready"] is False
    assert response.json()["trial"]["transcript"] == "Hey ADIX, test phrase"
    assert app.state.pinned_profile.path.read_bytes() == before
    status = client.get("/api/owner/validation/status")
    assert status.status_code == 200
    assert "transcript" not in status.text and "embedding" not in status.text
    assert client.post("/api/requests", json={"text": "never run"}, headers=headers).status_code == 403
    assert client.post("/api/control", json={"action": "unmute"}, headers=headers).status_code == 200
    assert client.post("/api/speech/wakeword/detect", json={"phrase": "Hey ADIX"}, headers=headers).status_code == 403


def test_archive_failure_is_safe_and_retains_previous_report(setup, monkeypatch):
    client, app, _, headers = setup
    path = app.state.owner_validation.report_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"retained encrypted fixture")

    def fail_rename(*_args, **_kwargs):
        raise PermissionError("PRIVATE-ARCHIVE-PATH")

    monkeypatch.setattr(type(path), "rename", fail_rename)
    response = client.delete("/api/owner/validation", headers=headers)
    assert response.status_code == 503
    assert "PRIVATE" not in response.text
    assert path.read_bytes() == b"retained encrypted fixture"


def test_expired_identity_denies_measurement_but_allows_exact_cancel(setup):
    client, app, identity, headers = setup
    attempt = challenge(client, headers)
    identity.state = "expired"
    assert client.get("/api/owner/validation/status").status_code == 403
    assert client.post("/api/owner/validation/submit", json=body(attempt), headers=headers).status_code == 409
    assert client.post("/api/owner/validation/cancel", json={"challenge_id": attempt}).status_code == 403
    assert client.post("/api/owner/validation/cancel", json={"challenge_id": attempt}, headers=headers).status_code == 200
    identity.state = "verified"
    assert client.post("/api/owner/validation/submit", json=body(attempt), headers=headers).status_code == 409
    app.state.speaker_model.extract.assert_not_awaited()


@pytest.mark.parametrize("private", ["A" * 2_666_669, {"secret": "PRIVATE-VOICE"}], ids=["oversized", "wrong_type"])
def test_validation_errors_never_echo_private_input(setup, private):
    client, _, _, headers = setup
    data = body(challenge(client, headers))
    data["audio_base64"] = private
    response = client.post("/api/owner/validation/submit", json=data, headers=headers)
    assert response.status_code == 422
    assert "AAAA" not in response.text and "PRIVATE-VOICE" not in response.text


def test_consent_is_explicit_not_coerced_and_no_client_score_accepted(setup):
    client, app, _, headers = setup
    for consent in (False, 1, "true", None):
        response = client.post("/api/owner/validation/challenge", json={"kind": "non_owner", "language": "bn", "consent": consent}, headers=headers)
        assert response.status_code in (409, 422)
    data = body(challenge(client, headers))
    data["score"] = 1
    assert client.post("/api/owner/validation/submit", json=data, headers=headers).status_code == 422
    app.state.speaker_model.extract.assert_not_awaited()


@pytest.mark.parametrize("action", ["cancel", "stop", "reset", "profile_reset"])
def test_cancellation_and_reset_join_workers_without_late_report(setup, action):
    client, app, _, headers = setup
    started, cleaned = threading.Event(), threading.Event()
    async def slow(data):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cleaned.set()
    app.state.speaker_model.extract.side_effect = slow
    attempt = challenge(client, headers)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(client.post, "/api/owner/validation/submit", json=body(attempt), headers=headers)
        assert started.wait(3)
        if action == "cancel":
            response = client.post("/api/owner/validation/cancel", json={"challenge_id": attempt}, headers=headers)
        elif action == "stop":
            response = client.post("/api/control", json={"action": "stop_all"}, headers=headers)
        else:
            response = client.delete("/api/owner/profile" if action == "profile_reset" else "/api/owner/validation", headers=headers)
        assert response.status_code == 200, response.text
        assert pending.result(timeout=3).status_code == 409
    assert cleaned.is_set()
    assert not app.state.owner_validation.report_path.exists()
    assert (app.state.pinned_profile.snapshot() is not None) is (action != "profile_reset")


def test_worker_failure_does_not_echo_error_or_add_result(setup):
    client, app, _, headers = setup
    app.state.local_recognition.transcribe.side_effect = RecognitionError("PRIVATE-RECORDING")
    response = client.post("/api/owner/validation/submit", json=body(challenge(client, headers)), headers=headers)
    assert response.status_code == 409
    assert "PRIVATE-RECORDING" not in response.text
    assert not app.state.owner_validation.report_path.exists()


def test_shutdown_still_closes_next_service_if_validation_cleanup_fails(tmp_path):
    app = create_app(tmp_path / "state.db", manage_runtime=False)
    with pytest.raises(RuntimeError, match="fixture cleanup"):
        with TestClient(app):
            app.state.owner_validation.close = AsyncMock(side_effect=RuntimeError("fixture cleanup"))
            other = app.state.owner_enrollment.close = AsyncMock()
    other.assert_awaited_once()
