"""Fixed public voice setup API; no cloud, private recordings or native identity UI."""

import asyncio
import threading
import time
from unittest.mock import AsyncMock
import uuid

from fastapi.testclient import TestClient
import pytest

from adix.app import create_app
from test_conversation_speech import fixture_wav
from test_pinned_enrollment_service import Identity


@pytest.fixture
def setup(tmp_path):
    identity = Identity()
    identity.cancel, identity.close = AsyncMock(return_value=False), AsyncMock()
    app = create_app(tmp_path / "state.db", manage_runtime=False, owner_identity=identity)
    with TestClient(app) as client:
        async def synthesize(_text, _language, _gender, output):
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(fixture_wav())
            return output
        app.state.conversation_speech.synthesize_to_file = AsyncMock(side_effect=synthesize)
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        yield app, client, identity, headers


def start_body(plan, **patch):
    return {"request_id": str(uuid.uuid4()), "plan_digest": plan["digest"], "consent": True, **patch}


def current(client):
    response = client.get("/api/speech/auditions")
    assert response.status_code == 200
    return response.json()


def await_run(client):
    for _ in range(100):
        result = current(client)
        if result["run"]["state"] != "running":
            return result
        time.sleep(0.01)
    raise AssertionError("Controlled public speech run did not finish")


def test_plan_is_available_without_inference_or_owner_grant(setup):
    app, client, _, _ = setup
    result = current(client)
    assert [case["id"] for case in result["plan"]["cases"]] == ["adex_en", "adex_bn", "mimi_en", "mimi_bn"]
    assert result["run"] is None and result["plan"]["ready"]
    app.state.conversation_speech.synthesize_to_file.assert_not_awaited()
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["voice"]["command_authorization_ready"] and not snapshot["voice"]["capturing"]


def test_start_requires_csrf_native_identity_and_current_plan(setup):
    app, client, identity, headers = setup
    plan = current(client)["plan"]
    body = start_body(plan)
    assert client.post("/api/speech/auditions/start", json=body).status_code == 403
    identity.state = "expired"
    assert client.post("/api/speech/auditions/start", json=body, headers=headers).status_code == 403
    identity.state = "verified"
    assert client.post("/api/speech/auditions/start", json={**body, "plan_digest": "0" * 64}, headers=headers).status_code == 409
    app.state.conversation_speech.synthesize_to_file.assert_not_awaited()


@pytest.mark.parametrize("patch", [{"consent": False}, {"consent": 1}, {"consent": "true"}, {"text": "PRIVATE-SENTINEL"}])
def test_only_strict_explicit_fixed_phrase_consent_is_accepted(setup, patch):
    app, client, _, headers = setup
    body = start_body(current(client)["plan"], **patch)
    response = client.post("/api/speech/auditions/start", json=body, headers=headers)
    assert response.status_code in {409, 422}
    assert "PRIVATE-SENTINEL" not in response.text
    app.state.conversation_speech.synthesize_to_file.assert_not_awaited()


def test_fixed_run_playback_and_manual_review_do_not_unlock_commands_or_switch_persona(setup):
    app, client, _, headers = setup
    body = start_body(current(client)["plan"])
    response = client.post("/api/speech/auditions/start", json=body, headers=headers)
    assert response.status_code == 202, response.text
    result = await_run(client)
    assert result["run"]["state"] == "completed"
    assert app.state.conversation_speech.synthesize_to_file.await_count == 4
    assert client.post("/api/speech/auditions/start", json=body, headers=headers).status_code == 202
    assert app.state.conversation_speech.synthesize_to_file.await_count == 4
    row = result["run"]["cases"][0]
    assert row["review"] == {"clarity": "not_reviewed", "voice_match": "not_reviewed"}
    audio = client.get(row["audio_url"])
    assert audio.status_code == 200 and audio.headers["content-type"].startswith("audio/wav")
    reviewed = client.post("/api/speech/auditions/review", headers=headers, json={
        "run_id": body["request_id"], "case_id": row["id"], "clarity": "clear", "voice_match": "matches",
    })
    assert reviewed.status_code == 200
    assert reviewed.json()["run"]["cases"][0]["review"]["clarity"] == "clear"
    snapshot = client.get("/api/snapshot").json()
    assert snapshot["persona"]["active"] == "adex" and snapshot["persona"]["state"] != "ready"
    assert not snapshot["voice"]["capturing"] and snapshot["voice"]["command_authorization_ready"]
    assert client.post("/api/requests", headers=headers, json={"text": "Never run this typed task"}).status_code == 403


def test_physical_stop_cancels_only_owned_audition_and_no_late_audio(setup):
    app, client, _, headers = setup
    entered = threading.Event()
    async def waiting(*_args):
        entered.set()
        await asyncio.Event().wait()
    app.state.conversation_speech.synthesize_to_file.side_effect = waiting
    response = client.post("/api/speech/auditions/start", headers=headers, json=start_body(current(client)["plan"]))
    assert response.status_code == 202
    assert entered.wait(2)
    assert client.post("/api/control", headers=headers, json={"action": "stop_all"}).status_code == 200
    result = current(client)
    assert result["run"]["state"] == "cancelled"
    assert all(not row.get("audio_url") for row in result["run"]["cases"])


def test_expired_identity_allows_owned_cancel_but_rejects_new_run_or_reviews(setup):
    _, client, identity, headers = setup
    identity.state = "expired"
    assert client.post("/api/speech/auditions/cancel", headers=headers, json={}).status_code == 200
    assert client.post("/api/speech/auditions/review", headers=headers, json={
        "run_id": str(uuid.uuid4()), "case_id": "adex_en", "clarity": "clear", "voice_match": "matches",
    }).status_code == 403


@pytest.mark.parametrize("stop", ["exact", "global"])
def test_stop_before_delayed_start_cannot_create_a_late_paid_request(setup, stop):
    app, client, _, headers = setup
    body = start_body(current(client)["plan"])
    if stop == "exact":
        response = client.post("/api/speech/auditions/cancel", headers=headers, json={"request_id": body["request_id"]})
    else:
        response = client.post("/api/control", headers=headers, json={"action": "stop_all"})
    assert response.status_code == 200
    late = client.post("/api/speech/auditions/start", headers=headers, json=body)
    assert late.status_code == 409
    app.state.conversation_speech.synthesize_to_file.assert_not_awaited()


def test_changed_mode_after_consent_blocks_without_inference_or_fallback(setup):
    app, client, _, headers = setup
    body = start_body(current(client)["plan"])
    app.state.ai_settings.update_general_settings({"mode": "cloud_only", "cloud_enabled": False})
    result = current(client)
    assert not result["plan"]["ready"]
    assert client.post("/api/speech/auditions/start", headers=headers, json=body).status_code == 409
    app.state.conversation_speech.synthesize_to_file.assert_not_awaited()


def test_unknown_audio_never_exposes_arbitrary_files(setup):
    _, client, _, _ = setup
    assert client.get(f"/api/speech/auditions/audio/{uuid.uuid4()}/adex_en").status_code == 404
    assert client.get(f"/api/speech/auditions/audio/{uuid.uuid4()}/unknown").status_code == 404
