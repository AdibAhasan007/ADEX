import copy

import pytest
from fastapi.testclient import TestClient

from adix.app import create_app


class Identity:
    def __init__(self):
        self.value = {"available": True, "state": "not_checked", "message": "Not checked"}
        self.starts = 0
        self.closed = False

    def snapshot(self):
        return copy.deepcopy(self.value)

    def start(self):
        if self.value["state"] == "checking":
            raise ValueError("Identity check already running")
        self.starts += 1
        self.value.update(state="checking", message="Use the Windows dialog")
        return self.snapshot()

    async def cancel(self):
        active = self.value["state"] in ("checking", "verified")
        if active:
            self.value.update(state="cancelled", message="Stopped identity check")
        return active

    async def close(self):
        self.closed = True
        await self.cancel()


@pytest.fixture
def client(tmp_path):
    identity = Identity()
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False,
                               owner_identity=identity)) as client:
        client.identity = identity
        yield client
    assert identity.closed


def token(client):
    return {"X-Adix-Token": client.get("/api/session").json()["token"]}


def test_owner_status_reads_do_not_start_prompt_and_start_requires_fixed_authorized_request(client):
    assert client.get("/api/owner/identity/status").json()["state"] == "not_checked"
    assert client.get("/api/snapshot").json()["owner_identity"]["state"] == "not_checked"
    assert client.identity.starts == 0
    assert client.post("/api/owner/identity/check", json={}).status_code == 403
    headers = token(client)
    assert client.post("/api/owner/identity/check", headers=headers, json={}).status_code == 202
    assert client.identity.starts == 1
    assert client.post("/api/owner/identity/check", headers=headers, json={}).status_code == 409


@pytest.mark.parametrize("payload", [
    {"verified": True}, {"username": "owner"}, {"password": "never transmit"},
    {"proof": "client"}, {"hwnd": 123}, {"state": "verified"},
])
def test_browser_cannot_supply_identity_or_credentials(client, payload):
    assert client.post("/api/owner/identity/check", headers=token(client), json=payload).status_code == 422
    assert client.identity.starts == 0


@pytest.mark.parametrize("state", ["checking", "verified", "failed", "cancelled", "expired"])
def test_every_identity_result_keeps_voice_and_enrollment_gates_locked(client, state):
    client.identity.value["state"] = state
    headers = token(client)
    snapshot = client.get("/api/snapshot").json()
    assert not snapshot["voice"]["capturing"] and not snapshot["voice"]["owner_enrolled"]
    assert client.post("/api/requests", headers=headers, json={"verified": True}).status_code == 403
    assert client.post("/api/owner/enroll", headers=headers, json={}).status_code == 501
    assert client.post("/api/control", headers=headers, json={"action": "unmute"}).status_code == 409


@pytest.mark.parametrize("action", ["stop", "stop_all", "mute"])
def test_physical_controls_cancel_identity_check(client, action):
    client.identity.value["state"] = "checking"
    result = client.post("/api/control", headers=token(client), json={"action": action})
    assert result.status_code == 200
    assert client.identity.value["state"] == "cancelled"
    assert result.json()["capturing"] is False
