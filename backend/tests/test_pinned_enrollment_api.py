"""Production setup integration; all audio/model/account fixtures are synthetic."""

import base64
import hashlib
import uuid
from concurrent.futures import ThreadPoolExecutor
import asyncio
import threading
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
import pytest

from adix.app import create_app
from adix.owner.model_service import SpeakerEvidence, canonical_provenance
from test_owner_enroll_api import FakeIdentity
from test_pinned_enrollment_service import recordings


@pytest.fixture
def setup(tmp_path, monkeypatch):
    identity = FakeIdentity("verified")
    identity.snapshot = lambda: {"state": identity.state, "checked_at": "fixture-check", "expires_at": "fixture-expiry"}
    monkeypatch.setattr("adix.owner.native.current_user_sid", lambda: "S-1-5-21-1001")
    monkeypatch.setattr("adix.owner.enrollment_service.inspect_model", lambda: {"model_valid": True, "runtime_pinned": True})
    app = create_app(tmp_path / "state.db", manage_runtime=False, owner_identity=identity)
    with TestClient(app) as client:
        async def extract(data):
            return SpeakerEvidence(tuple([0.0625] * 256), hashlib.sha256(data).hexdigest(), canonical_provenance())
        app.state.speaker_model.extract = AsyncMock(side_effect=extract)
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        yield client, app, identity, headers


def payload():
    return {"request_id": str(uuid.uuid4()), "samples": [
        {"language": language, "audio_base64": base64.b64encode(data).decode()}
        for language, data in recordings()
    ]}


def test_production_enrollment_uses_only_pinned_backend_and_remains_locked(setup):
    client, app, _, headers = setup
    app.state.verifier.extractor.extract = lambda _: pytest.fail("Diagnostic extractor must not enroll production")
    response = client.post("/api/owner/enroll", json=payload(), headers=headers)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["pinned_profile"]["pinned_enrolled"] is True
    assert result["pinned_profile"]["authorization_ready"] is False
    assert result["enrolled"] is False  # Separate diagnostic store is untouched.
    assert "pinned_model" in result
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["voice"]["owner_pinned_enrolled"] is True
    assert snapshot["voice"]["state"] == "ready"
    assert snapshot["voice"]["command_authorization_ready"] is True
    assert snapshot["owner_profile"]["pinned_profile"]["pinned_enrolled"]
    assert not snapshot["voice"]["capturing"]
    assert client.post("/api/requests", json={"text": "Do not run this"}, headers=headers).status_code == 403
    assert client.post("/api/control", json={"action": "unmute"}, headers=headers).status_code == 200


@pytest.mark.parametrize("defect", ["no_id", "bad_base64", "bad_count", "large", "expired"])
def test_bad_production_enrollment_cannot_change_profile(setup, defect):
    client, app, identity, headers = setup
    body = payload()
    if defect == "no_id":
        body.pop("request_id")
    elif defect == "bad_base64":
        body["samples"][0]["audio_base64"] += "\n"
    elif defect == "bad_count":
        body["samples"] = body["samples"][:2]
    elif defect == "large":
        body["samples"][0]["audio_base64"] = "A" * 2_666_669
    else:
        identity.state = "expired"
    response = client.post("/api/owner/enroll", json=body, headers=headers)
    assert response.status_code in (409, 422), response.text
    assert app.state.pinned_profile.snapshot() is None
    app.state.speaker_model.extract.assert_not_awaited()


def test_cancel_is_csrf_protected_exact_attempt_and_available_after_expiry(setup):
    client, app, identity, headers = setup
    body = payload()
    identity.state = "expired"
    assert client.post("/api/owner/enroll/cancel", json={"request_id": body["request_id"]}).status_code == 403
    response = client.post("/api/owner/enroll/cancel", json={"request_id": body["request_id"]}, headers=headers)
    assert response.status_code == 200, response.text
    identity.state = "verified"
    assert client.post("/api/owner/enroll", json=body, headers=headers).status_code == 409
    assert app.state.pinned_profile.snapshot() is None


def test_explicit_reset_clears_pinned_and_diagnostic_profiles(setup):
    client, app, _, headers = setup
    assert client.post("/api/owner/enroll", json=payload(), headers=headers).status_code == 200
    app.state.owner_profile.enroll("fixture-diagnostic-only")
    response = client.delete("/api/owner/profile", headers=headers)
    assert response.status_code == 200
    result = client.get("/api/owner/profile/status").json()
    assert not result["enrolled"] and not result["pinned_profile"]["pinned_enrolled"]
    assert not app.state.pinned_profile.path.exists()


def test_physical_stop_and_shutdown_own_enrollment(setup):
    client, app, _, headers = setup
    cancel = app.state.owner_enrollment.cancel = AsyncMock(return_value=True)
    close = app.state.owner_enrollment.close = AsyncMock()
    response = client.post("/api/control", json={"action": "stop_all"}, headers=headers)
    assert response.status_code == 200
    cancel.assert_awaited_once_with()
    assert close.await_count == 0


def test_shutdown_closes_enrollment_even_when_another_close_fails(tmp_path):
    app = create_app(tmp_path / "state.db", manage_runtime=False)
    with pytest.raises(RuntimeError, match="fixture close"):
        with TestClient(app):
            close = app.state.owner_enrollment.close = AsyncMock(side_effect=RuntimeError("fixture close"))
            following = app.state.owner_evidence.close = AsyncMock()
    close.assert_awaited_once()
    following.assert_awaited_once()


def test_invalid_enrollment_response_does_not_echo_recordings(setup):
    client, _, _, headers = setup
    body = payload()
    marker = "PRIVATE-RECORDING-" + "A" * 2_666_669
    body["samples"][0]["audio_base64"] = marker
    response = client.post("/api/owner/enroll", json=body, headers=headers)
    assert response.status_code == 422
    assert "PRIVATE-RECORDING-" not in response.text


@pytest.mark.parametrize("action", ["cancel", "stop", "reset"])
def test_cancel_stop_reset_join_inflight_enrollment_without_late_save(setup, action):
    client, app, _, headers = setup
    started, cleaned = threading.Event(), threading.Event()

    async def slow(data):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cleaned.set()

    app.state.speaker_model.extract.side_effect = slow
    app.state.owner_enrollment.timeout_s = 1
    body = payload()
    with ThreadPoolExecutor(max_workers=1) as pool:
        response = pool.submit(client.post, "/api/owner/enroll", json=body, headers=headers)
        assert started.wait(3), "Controlled enrollment did not start"
        if action == "cancel":
            stopped = client.post("/api/owner/enroll/cancel", json={"request_id": body["request_id"]}, headers=headers)
        elif action == "stop":
            stopped = client.post("/api/control", json={"action": "stop_all"}, headers=headers)
        else:
            stopped = client.delete("/api/owner/profile", headers=headers)
        assert stopped.status_code == 200, stopped.text
        assert response.result(timeout=3).status_code == 409
    assert cleaned.is_set()
    assert app.state.pinned_profile.snapshot() is None
