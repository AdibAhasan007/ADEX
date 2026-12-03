from pathlib import Path

from fastapi.testclient import TestClient

from adix.app import create_app


def local_auth(client: TestClient) -> dict[str, str]:
    return {"X-Adix-Token": client.get("/api/session").json()["token"]}


def test_remote_pairing_is_one_time_and_status_is_token_protected(tmp_path: Path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)) as client:
        page = client.get("/remote")
        assert page.status_code == 200
        assert "ADEX phone companion" in page.text
        local_headers = local_auth(client)

        denied = client.post("/api/remote/pairing", headers={"Content-Type": "application/json"}, json={})
        assert denied.status_code == 403

        pairing = client.post("/api/remote/pairing", headers=local_headers, json={"device_name": "Test phone"})
        assert pairing.status_code == 200
        code = pairing.json()["code"]
        assert len(code) == 10

        exchange = client.post("/api/remote/exchange", json={"code": code, "device_name": "Test phone"})
        assert exchange.status_code == 200
        remote_headers = {"X-Adix-Remote-Token": exchange.json()["token"]}

        assert client.get("/api/remote/status", headers=remote_headers).status_code == 200
        assert client.get("/api/remote/status").status_code == 401

        reused = client.post("/api/remote/exchange", json={"code": code, "device_name": "Second phone"})
        assert reused.status_code == 403


def test_remote_exchange_rejects_invalid_pairing(tmp_path: Path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)) as client:
        response = client.post("/api/remote/exchange", json={"code": "AAAAAAAAAA", "device_name": "Test phone"})
        assert response.status_code == 403


def test_remote_sync_exposes_phone_origin_messages_and_requires_device_token(tmp_path: Path):
    application = create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)
    with TestClient(application) as client:
        assert client.get("/api/remote/sync").status_code == 401
        local_headers = local_auth(client)
        pairing = client.post("/api/remote/pairing", headers=local_headers, json={}).json()
        exchange = client.post("/api/remote/exchange", json={"code": pairing["code"]}).json()
        remote_headers = {"X-Adix-Remote-Token": exchange["token"]}

        application.state.store.add_message(
            role="owner",
            text="Phone-origin request",
            language="en",
            verified=True,
            source="phone",
        )
        response = client.get("/api/remote/sync", headers=remote_headers)
        assert response.status_code == 200
        assert response.json()["conversation"][-1]["source"] == "phone"
        assert "activity" in response.json()["status"]


def test_remote_pwa_assets_and_push_subscription_are_device_protected(tmp_path: Path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)) as client:
        manifest = client.get("/remote-manifest.json")
        worker = client.get("/remote/sw.js")
        assert manifest.status_code == 200
        assert manifest.json()["start_url"] == "/remote"
        assert worker.status_code == 200
        assert "notificationclick" in worker.text

        assert client.get("/api/remote/push/config").status_code == 401
        local_headers = local_auth(client)
        pairing = client.post("/api/remote/pairing", headers=local_headers, json={}).json()
        exchange = client.post("/api/remote/exchange", json={"code": pairing["code"]}).json()
        remote_headers = {"X-Adix-Remote-Token": exchange["token"]}

        config = client.get("/api/remote/push/config", headers=remote_headers)
        assert config.status_code == 200
        assert config.json()["enabled"] is False

        invalid = client.post(
            "/api/remote/push/subscribe",
            headers=remote_headers,
            json={"endpoint": "http://untrusted.example/push", "keys": {"p256dh": "p", "auth": "a"}},
        )
        assert invalid.status_code == 422

        subscribed = client.post(
            "/api/remote/push/subscribe",
            headers=remote_headers,
            json={"endpoint": "http://localhost/push", "keys": {"p256dh": "p", "auth": "a"}},
        )
        assert subscribed.status_code == 200
        assert subscribed.json() == {"subscribed": True}


def test_tailscale_origin_and_host_are_explicitly_allowlisted(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ADIX_TRUSTED_HOSTS", "adix.example.ts.net")
    monkeypatch.setenv("ADIX_REMOTE_ORIGINS", "https://adix.example.ts.net")
    with TestClient(
        create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True),
        base_url="https://adix.example.ts.net",
    ) as client:
        page = client.get("/remote")
        assert page.status_code == 200
        denied = client.get(
            "/api/remote/status",
            headers={"Origin": "https://adix.example.ts.net"},
        )
        assert denied.status_code == 401

        rejected_host = client.get(
            "/remote",
            headers={"Host": "untrusted.example"},
        )
        assert rejected_host.status_code == 400
