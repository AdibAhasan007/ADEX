import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.profile import OwnerProfileStore


class FakeIdentity:
    def __init__(self, state="not_checked"):
        self.state = state

    def snapshot(self):
        return {"state": self.state, "available": True, "message": "Status"}

    async def cancel(self):
        return False

    async def close(self):
        pass


@pytest.fixture
def app_with_store(tmp_path):
    def factory(identity_state="not_checked"):
        profile_store = OwnerProfileStore(tmp_path / "owner_test.enc")
        identity = FakeIdentity(identity_state)
        app = create_app(
            tmp_path / "state.sqlite3",
            manage_runtime=False,
            owner_identity=identity,
            owner_profile=profile_store,
        )
        return app, profile_store, identity

    return factory


def test_enroll_endpoint_fails_closed_and_protects_audio_invariants(app_with_store):
    app, _, _ = app_with_store("verified")
    with TestClient(app) as client:
        # Without CSRF token: 403
        assert client.post("/api/owner/enroll", json={}).status_code == 403

        # With token: 501 (never claims enrolled without real audio recording)
        token = client.get("/api/session").json()["token"]
        res = client.post("/api/owner/enroll", headers={"X-Adix-Token": token}, json={})
        assert res.status_code == 501
        assert "not implemented" in res.json()["detail"].lower()


def test_profile_status_and_snapshot_reflect_encrypted_store(app_with_store):
    app, profile_store, _ = app_with_store("verified")
    with TestClient(app) as client:
        # Initially not enrolled
        assert client.get("/api/owner/profile/status").json()["enrolled"] is False
        assert client.get("/api/snapshot").json()["voice"]["owner_enrolled"] is False

        # Simulate verified enrollment stored in DPAPI encrypted store
        profile_store.enroll(owner_sid="S-1-5-21-verified-owner")

        # Now status and snapshot reflect enrolled
        status = client.get("/api/owner/profile/status").json()
        assert status["enrolled"] is True
        assert status["languages"] == ["bn", "en"]
        assert client.get("/api/snapshot").json()["voice"]["owner_enrolled"] is True


def test_reset_profile_requires_verified_windows_identity(app_with_store):
    # Setup enrolled store
    app_verified, profile_store, _ = app_with_store("verified")
    profile_store.enroll(owner_sid="S-1-5-21-test-owner")

    # Try reset when identity is not verified -> 409
    app_unverified, profile_store2, _ = app_with_store("not_checked")
    profile_store2.load()
    with TestClient(app_unverified) as client:
        token = client.get("/api/session").json()["token"]
        res = client.delete("/api/owner/profile", headers={"X-Adix-Token": token})
        assert res.status_code == 409
        assert "Windows identity" in res.json()["detail"]

    # Reset with verified identity -> 200 and wipes store
    with TestClient(app_verified) as client:
        token = client.get("/api/session").json()["token"]
        res = client.delete("/api/owner/profile", headers={"X-Adix-Token": token})
        assert res.status_code == 200
        assert client.get("/api/owner/profile/status").json()["enrolled"] is False
        assert client.get("/api/snapshot").json()["voice"]["owner_enrolled"] is False


def test_voice_gates_stay_strictly_locked_when_enrolled(app_with_store):
    app, profile_store, _ = app_with_store("verified")
    profile_store.enroll(owner_sid="S-1-5-21-test-owner")

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        # Requests endpoint must STILL return 403
        req_res = client.post("/api/requests", headers=headers, json={"verified": True})
        assert req_res.status_code == 403

        # Unmute must STILL return 409
        unmute_res = client.post("/api/control", headers=headers, json={"action": "unmute"})
        assert unmute_res.status_code == 409

        # Mic capturing stays False in snapshot
        assert client.get("/api/snapshot").json()["voice"]["capturing"] is False
