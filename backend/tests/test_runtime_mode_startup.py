"""Cloud mode must not warm/start local inference during application startup."""

from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from adix.ai.provider_settings import ProviderSettingsManager
from adix.app import create_app


def test_cloud_only_startup_skips_all_local_runtime_and_speech_probes(tmp_path, monkeypatch):
    settings = ProviderSettingsManager(tmp_path / "ai_provider_settings.json")
    settings.update_general_settings({"mode": "cloud_only", "cloud_enabled": True})
    start, ai_refresh, speech_refresh, close = AsyncMock(return_value="managed"), AsyncMock(), AsyncMock(), AsyncMock()
    monkeypatch.setattr("adix.app.ManagedRuntime.start", start)
    monkeypatch.setattr("adix.app.ManagedRuntime.close", close)
    monkeypatch.setattr("adix.app.AiChecks.refresh", ai_refresh)
    monkeypatch.setattr("adix.app.SpeechChecks.refresh", speech_refresh)
    app = create_app(tmp_path / "state.db", manage_runtime=True)
    with TestClient(app) as client:
        assert client.get("/api/snapshot").json()["engine_mode"] == "cloud_only"
    start.assert_not_awaited()
    ai_refresh.assert_not_awaited()
    speech_refresh.assert_not_awaited()
