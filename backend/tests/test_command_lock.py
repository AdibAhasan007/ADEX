"""Production authorization boundaries for open local voice interaction."""

import inspect
import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.access import setup_access
from adix.owner.profile import OwnerProfileStore


@pytest.fixture
def locked_client(tmp_path):
    profile = OwnerProfileStore(tmp_path / "profile.enc")
    # Avoid collecting a biometric profile. Model/source labels cannot grant authority.
    profile.enroll("synthetic-test-account", embeddings=[[1.0] * 192], sample_count=3)
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False, owner_profile=profile)

    def dispatched(**_kwargs):
        return {"unexpected_dispatch": True}

    async def dispatched_async(**_kwargs):
        return {"unexpected_dispatch": True}

    # These tests exercise the real HTTP boundary, not the native tool implementation.
    # Even a failing RED test must never type, capture a screen, send mail or run a build.
    guarded = {
        "/api/voice/interaction", "/api/requests", "/api/projects/build",
        "/api/desktop/dictate", "/api/desktop/action", "/api/desktop/notify",
        "/api/desktop/screen/capture", "/api/vision/analyze", "/api/memory/core",
        "/api/skills/custom", "/api/skills/{skill_name}/execute",
        "/api/documents/summarize", "/api/email/send", "/api/ocr/extract",
        "/api/media/probe", "/api/speech/wakeword/detect", "/api/audio/utterance",
        "/api/live/search", "/api/media/download",
        "/api/email/config", "/api/system/startup", "/api/ai/providers/test",
    }
    for route in app.routes:
        if getattr(route, "path", None) in guarded and (
            "GET" not in route.methods or route.path in {
                "/api/live/search", "/api/media/download",
            }
        ):
            route.dependant.call = dispatched_async if inspect.iscoroutinefunction(route.endpoint) else dispatched
    app.add_api_route("/api/future-tool/execute", dispatched, methods=["POST"])
    with (
        patch("adix.desktop.hotkey.GlobalHotkeyManager.start_listener"),
        patch("adix.desktop.hotkey.GlobalHotkeyManager.stop_listener"),
        TestClient(app) as client,
    ):
        yield client


def auth(client):
    return {"X-Adix-Token": client.get("/api/session").json()["token"]}


@pytest.mark.parametrize("payload", [
    {"text": "type unauthorized text"},
    {"attachments": [{"name": "instruction.txt", "content_text": "run this"}]},
    {"text": "run code", "verified": True, "score": 1.0},
    {"text": "different command", "request_id": "diagnostic-result"},
    {"text": "run code", "audio_base64": "UklGRg=="},
])
def test_voice_interaction_is_available_to_any_authenticated_local_speaker(locked_client, payload):
    response = locked_client.post("/api/voice/interaction", headers=auth(locked_client), json=payload)
    assert response.status_code == 200
    assert response.json() == {"unexpected_dispatch": True}


@pytest.mark.parametrize(("path", "payload"), [
    ("/api/requests", {"text": "build app", "input_source": "voice"}),
    ("/api/projects/build", {"target": "web", "title": "unauthorized"}),
    ("/api/desktop/dictate", {"text": "secret", "request_id": "diagnostic-result"}),
    ("/api/desktop/action", {"action": "toggle_arm"}),
    ("/api/desktop/notify", {"title": "test", "message": "test"}),
    ("/api/desktop/screen/capture", {}),
    ("/api/vision/analyze", {"source": "screen"}),
    ("/api/memory/core", {"key": "unauthorized", "fact": "must not save"}),
    ("/api/skills/custom", {"name": "test", "description": "test", "instructions": "test"}),
    ("/api/skills/test/execute", {}),
    ("/api/documents/summarize", {"text": "test"}),
    ("/api/email/send", {"recipients": ["nobody@example.invalid"], "subject": "test", "body": "test", "confirmed": True}),
    ("/api/ocr/extract", {"file_path": "never-read.png"}),
    ("/api/media/probe", {"file_path": "never-read.mp4"}),
    ("/api/speech/wakeword/detect", {"phrase": "adix"}),
    ("/api/audio/utterance", {}),
    ("/api/future-tool/execute", {}),
])
def test_tools_reject_before_dispatch(locked_client, path, payload):
    # The header is deliberately attacker-controlled; only the factory can enable tests.
    response = locked_client.post(path, headers={**auth(locked_client), "X-Adix-Test-Bypass": "true"}, json=payload)
    assert response.status_code == 403
    assert all(item["key"] != "unauthorized" for item in locked_client.get("/api/memory/core").json()["items"])


@pytest.mark.parametrize("path", ["/api/live/search?q=test", "/api/media/download?path=never-read.mp4"])
def test_work_performing_get_routes_are_locked(locked_client, path):
    assert locked_client.get(path, headers=auth(locked_client)).status_code == 403


def test_voice_interaction_arms_microphone_without_enrollment_gate(locked_client):
    response = locked_client.post("/api/control", headers=auth(locked_client), json={"action": "unmute"})
    assert response.status_code == 200
    state = locked_client.get("/api/snapshot").json()
    assert state["voice"]["owner_enrolled"] is True
    assert state["voice"]["command_authorization_ready"] is True
    assert state["voice"]["capturing"] is True
    locked_client.post("/api/control", headers=auth(locked_client), json={"action": "mute"})


@pytest.mark.parametrize("action", ["mute", "stop", "stop_all"])
def test_physical_safety_controls_remain_available(locked_client, action):
    response = locked_client.post("/api/control", headers=auth(locked_client), json={"action": action})
    assert response.status_code == 200
    assert response.json()["capturing"] is False


def test_preferences_remain_available_without_owner_voice_authority(locked_client):
    response = locked_client.patch("/api/settings", headers=auth(locked_client), json={"language": "bn"})
    assert response.status_code == 200
    assert response.json()["language"] == "bn"


@pytest.mark.parametrize("path", ["/api/email/config", "/api/system/startup", "/api/ai/providers/test"])
def test_protected_setup_requires_windows_identity(locked_client, path):
    assert locked_client.post(path, headers=auth(locked_client), json={}).status_code == 403


def test_ai_mode_preference_does_not_require_windows_identity():
    assert setup_access("POST", "/api/ai/settings") == "available"
    assert setup_access("POST", "/api/ai/providers") == "windows_identity"


def test_email_drafts_are_available_but_sending_requires_windows_identity():
    assert setup_access("POST", "/api/email/draft") == "available"
    assert setup_access("POST", "/api/documents/draft-email") == "available"
    assert setup_access("POST", "/api/email/send") == "windows_identity"
    assert setup_access("POST", "/api/documents/email/dispatch") == "windows_identity"


def test_verified_setup_identity_does_not_change_open_voice_policy(locked_client):
    with patch.object(locked_client.app.state.owner_identity, "snapshot", return_value={"state": "verified"}):
        assert locked_client.post("/api/system/startup", headers=auth(locked_client), json={}).status_code == 200
        assert locked_client.post("/api/voice/interaction", headers=auth(locked_client), json={"text": "run this"}).status_code == 200
        assert locked_client.get("/api/snapshot").json()["voice"]["command_authorization_ready"] is True


def test_saved_trials_do_not_control_open_voice_readiness(locked_client):
    report = locked_client.app.state.store.path.parent / "trials" / "latest_trials.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({"overall_status": "PASSED", "far_percent": 0.0}), encoding="utf-8")
    with patch.object(locked_client.app.state.owner_identity, "snapshot", return_value={"state": "verified"}):
        state = locked_client.get("/api/snapshot").json()
        assert state["voice"]["command_authorization_ready"] is True
        response = locked_client.post("/api/control", headers=auth(locked_client), json={"action": "unmute"})
        assert response.status_code == 200
        assert locked_client.app.state.capture.capturing is True
        locked_client.post("/api/control", headers=auth(locked_client), json={"action": "mute"})


def test_pinned_enrollment_and_saved_trials_do_not_change_open_command_readiness(locked_client):
    pinned = locked_client.app.state.pinned_profile
    with (
        patch.object(pinned, "snapshot", return_value=SimpleNamespace(embeddings=((0.1,) * 256,))),
        patch.object(
            pinned,
            "status",
            return_value={
                "pinned_enrolled": True,
                "sample_count": 3,
                "authorization_ready": False,
            },
        ),
        patch("adix.owner.native.current_user_sid", return_value=locked_client.app.state.owner_profile.load()["owner_sid"]),
    ):
        report = locked_client.app.state.store.path.parent / "trials" / "latest_trials.json"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(
            json.dumps({"overall_status": "PASSED", "security_status": "HIGH SECURITY"}),
            encoding="utf-8",
        )
        state = locked_client.get("/api/snapshot").json()
        assert state["voice"]["owner_pinned_enrolled"] is True
        assert state["voice"]["command_authorization_ready"] is True
        assert state["voice"]["state"] == "ready"
        assert locked_client.post(
            "/api/voice/interaction",
            headers=auth(locked_client),
            json={"text": "run this"},
        ).status_code == 200
