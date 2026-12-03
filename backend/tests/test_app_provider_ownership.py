from fastapi.testclient import TestClient

from adix.app import create_app


def test_saved_provider_is_live_and_credentials_belong_to_app(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        response = client.post("/api/ai/providers", headers=headers, json={
            "id": "isolated-local", "name": "Local test endpoint", "provider_type": "ollama",
            "endpoint_url": "http://127.0.0.1:11434", "default_model": "qwen3.5:4b", "enabled": True,
        })
        assert response.status_code == 200
        registry = app.state.ai_registry
        assert registry.get_provider("isolated-local") is not None
        assert registry.settings is app.state.ai_settings
        assert registry.credential_store is app.state.ai_creds


def test_budget_update_changes_enforcement_and_survives_restart(tmp_path):
    database = tmp_path / "state.sqlite3"
    app = create_app(database, manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        response = client.post("/api/ai/settings", headers=headers, json={"daily_token_limit": 1234})
        assert response.status_code == 200
        assert app.state.ai_usage.get_summary()["daily_token_limit"] == 1234
    with TestClient(create_app(database, manage_runtime=False, allow_test_bypass=True)) as client:
        assert client.app.state.ai_usage.get_summary()["daily_token_limit"] == 1234
