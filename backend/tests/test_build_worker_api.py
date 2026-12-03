"""Setup metadata never authorizes build execution or consumes private client data."""

import asyncio
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
import pytest

from adix.app import create_app
from adix.build_worker.readiness import WorkerReadiness
from test_pinned_enrollment_service import Identity


@pytest.fixture
def setup(tmp_path):
    identity = Identity()
    identity.cancel, identity.close = AsyncMock(return_value=False), AsyncMock()
    app = create_app(tmp_path / "state.db", manage_runtime=False, owner_identity=identity)
    with TestClient(app) as client:
        # Installing Docker must not turn synthetic API tests into host probes.
        app.state.build_worker = WorkerReadiness(runtime_path=tmp_path / "missing-docker.exe")
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        yield app, client, identity, headers


def test_metadata_routes_require_native_identity_and_existing_csrf(setup):
    _, client, identity, headers = setup
    identity.state = "expired"
    assert client.get("/api/builders/worker/status").status_code == 403
    assert client.post("/api/builders/worker/check", headers=headers, json={}).status_code == 403
    identity.state = "verified"
    response = client.get("/api/builders/worker/status")
    assert response.status_code == 200
    assert response.json()["execution_allowed"] is False
    assert client.post("/api/builders/worker/check", json={}).status_code == 403
    assert client.post("/api/builders/worker/check", headers={**headers, "Origin": "https://untrusted.invalid"}, json={}).status_code == 403


def test_passive_status_and_explicit_check_cannot_create_work(setup):
    app, client, _, headers = setup
    passive = client.get("/api/builders/worker/status")
    assert passive.status_code == 200
    body = passive.json()
    assert body["acceptance"] == "not_run" and body["inspection"] == "not_run"
    assert body["checked_at"] is None
    response = client.post("/api/builders/worker/check", headers=headers, json={})
    assert response.status_code == 200 and response.json()["execution_allowed"] is False
    assert response.json()["acceptance"] == "not_run"
    assert app.state.store.tasks() == []
    snapshot = client.get("/api/snapshot").json()
    assert not snapshot["voice"]["capturing"] and snapshot["voice"]["command_authorization_ready"]
    for suffix in ("run", "execute", "config", "acceptance"):
        assert client.post("/api/builders/worker/" + suffix, headers=headers, json={}).status_code == 403


@pytest.mark.parametrize("payload", [{"command": "PRIVATE"}, {"image": "PRIVATE"}, {"acceptance": True}, []])
def test_check_accepts_no_user_configuration_or_private_input(setup, payload):
    _, client, _, headers = setup
    response = client.post("/api/builders/worker/check", headers=headers, json=payload)
    assert response.status_code == 422 and "PRIVATE" not in response.text


def test_physical_stop_fans_out_to_metadata_inspection_without_unlocking_intake(setup):
    app, client, _, headers = setup
    worker = getattr(app.state, "build_worker", None)
    assert worker is not None
    worker.cancel = AsyncMock(return_value=True)
    response = client.post("/api/control", headers=headers, json={"action": "stop"})
    assert response.status_code == 200
    worker.cancel.assert_awaited_once()
    assert client.post("/api/control", headers=headers, json={"action": "unmute"}).status_code == 409


def test_isolated_metadata_fixture_never_inspects_the_installed_host_daemon(setup, monkeypatch):
    _, client, _, headers = setup
    spawn = AsyncMock(side_effect=AssertionError("Isolated tests cannot probe the real Docker runtime"))
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    response = client.post("/api/builders/worker/check", headers=headers, json={})
    assert response.status_code == 200 and response.json()["state"] == "runtime_missing"
    spawn.assert_not_awaited()
