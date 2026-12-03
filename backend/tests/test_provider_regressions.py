"""Provider isolation, local boundary, routing and accounting regressions.

All transports and credentials are temporary or injected; no live requests occur.
"""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from adix.ai.config import MODEL
from adix.ai.model_router import ModelRouter
from adix.ai.provider_interface import ProviderConfig, ProviderResponse, ProviderType, TokenUsage
from adix.ai.provider_registry import ProviderRegistry
from adix.ai.provider_settings import ProviderSettingsManager
from adix.ai.providers.custom_provider import validate_url_security
from adix.ai.providers.ollama_provider import OllamaProvider
from adix.ai.providers.gemini_provider import GeminiProvider
from adix.ai.providers.custom_provider import CustomProvider
from adix.ai.secure_credentials import SecureCredentialStore
from adix.ai.usage_tracker import UsageTracker, estimate_cost


def test_settings_defaults_and_return_values_are_owned(tmp_path):
    first = ProviderSettingsManager(tmp_path / "first.json")
    second = ProviderSettingsManager(tmp_path / "second.json")
    exported = first.get_providers_config()
    exported[0]["enabled"] = False
    exported[0]["custom_headers"] = {"X-Test": "changed"}
    assert first.get_provider_config("ollama")["enabled"] is True
    assert second.get_provider_config("ollama")["enabled"] is True


def test_local_mode_repairs_stale_cloud_route_and_enables_ollama(tmp_path):
    path = tmp_path / "settings.json"
    initial = ProviderSettingsManager(path)
    providers = initial.get_providers_config()
    for provider in providers:
        provider["enabled"] = provider["id"] == "gemini"
    path.write_text(json.dumps({
        "mode": "local_only",
        "default_provider": "gemini",
        "default_model": "gemini-flash-lite-latest",
        "cloud_enabled": True,
        "allow_cloud_fallback": True,
        "routing": {
            "general_chat": {"provider": "gemini", "model": "gemini-flash-lite-latest"},
            "coding": {"provider": "gemini", "model": "gemini-flash-lite-latest"},
        },
        "providers": providers,
    }), encoding="utf-8")

    settings = ProviderSettingsManager(path)
    registry = ProviderRegistry(settings=settings)
    router = ModelRouter(settings=settings, registry=registry)

    assert settings.mode.value == "local_only"
    assert settings.default_provider == "ollama"
    assert settings.default_model == MODEL
    assert settings.cloud_enabled is False
    assert settings.allow_cloud_fallback is False
    assert settings.get_provider_config("ollama")["enabled"] is True
    assert settings.get_routing()["general_chat"] == {"provider": "ollama", "model": MODEL}
    assert router.select_route() == ("ollama", MODEL, "local")

    settings.update_provider_config("ollama", {"enabled": False})
    settings.update_general_settings({"mode": "hybrid", "cloud_enabled": True})
    settings.update_general_settings({"mode": "local_only"})
    registry.reload()
    assert settings.get_provider_config("ollama")["enabled"] is True
    assert router.select_route() == ("ollama", MODEL, "local")


def test_registry_reload_uses_own_settings_and_credentials(tmp_path):
    creds = SecureCredentialStore(tmp_path / "creds.bin")
    creds.store_credential("custom-one", "test-owned-key")
    settings = ProviderSettingsManager(tmp_path / "settings.json", credential_store=creds)
    registry = ProviderRegistry(settings=settings, credential_store=creds)
    settings.update_provider_config("custom-one", {
        "provider_type": "custom", "name": "Owned", "enabled": True,
        "endpoint_url": "https://api.example.com/v1",
    })
    registry.reload()
    provider = registry.get_provider("custom-one")
    assert provider is not None
    assert provider._get_api_key() == "test-owned-key"
    assert settings.get_all_settings()["providers"][-1]["has_key"] is True
    settings.delete_custom_provider("custom-one")
    registry.reload()
    assert registry.get_provider("custom-one") is None


@pytest.mark.parametrize("endpoint", ["https://example.com", "http://127.0.0.1.evil.example", "http://0.0.0.0:11434"])
def test_local_ollama_rejects_non_loopback_endpoint(endpoint):
    config = ProviderConfig("ollama", "Ollama", ProviderType.OLLAMA, endpoint_url=endpoint)
    with pytest.raises(ValueError, match="loopback"):
        OllamaProvider(config, transport=httpx.MockTransport(lambda _: httpx.Response(200)))


@pytest.mark.parametrize("endpoint", ["https://example.com:bad", "https://", "https://user:pass@example.com", "http://0.0.0.0:8080", "https://224.0.0.1"])
def test_invalid_custom_endpoint_returns_safe_rejection(endpoint):
    with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("224.0.0.1", 443))]):
        safe, _ = validate_url_security(endpoint)
    assert safe is False


def make_router(tmp_path):
    settings = ProviderSettingsManager(tmp_path / "settings.json")
    usage = UsageTracker(tmp_path / "usage.json")
    registry = ProviderRegistry(settings=settings)
    local = MagicMock()
    local.provider_id = "ollama"
    local.is_local = True
    local.config = ProviderConfig("ollama", "Local", ProviderType.OLLAMA, default_model=MODEL)
    local.generate = AsyncMock(return_value=ProviderResponse("local", MODEL, "ollama", usage=TokenUsage(10, 5)))
    cloud = MagicMock()
    cloud.provider_id = "openai"
    cloud.is_local = False
    cloud.config = ProviderConfig("openai", "Cloud", ProviderType.OPENAI, default_model="gpt-4o-mini")
    cloud.generate = AsyncMock(side_effect=RuntimeError("controlled failure"))
    registry.register_provider(local)
    registry.register_provider(cloud)
    router = ModelRouter(settings=settings, registry=registry, usage_tracker=usage)
    return router, settings, usage, local, cloud


def test_local_route_uses_local_model_after_cloud_default(tmp_path):
    router, settings, _, _, _ = make_router(tmp_path)
    settings.update_general_settings({"default_provider": "openai", "default_model": "gpt-4o-mini"})
    assert router.select_route() == ("ollama", MODEL, "local")


def test_preferred_provider_uses_its_own_model(tmp_path):
    router, settings, _, _, _ = make_router(tmp_path)
    settings.update_general_settings({"mode": "hybrid", "cloud_enabled": True})
    assert router.select_route(preferred_provider="openai") == ("openai", "gpt-4o-mini", "cloud")


def test_disabled_cloud_provider_is_never_called(tmp_path):
    router, settings, _, _, cloud = make_router(tmp_path)
    settings.update_general_settings({"mode": "cloud_only", "cloud_enabled": True, "default_provider": "openai"})
    cloud.config.enabled = False
    with pytest.raises(ValueError, match="active cloud"):
        asyncio.run(router.generate([{"role": "user", "content": "hello"}]))
    cloud.generate.assert_not_awaited()


def test_cloud_failure_records_local_fallback_usage(tmp_path):
    router, settings, usage, local, _ = make_router(tmp_path)
    settings.update_general_settings({
        "mode": "hybrid", "cloud_enabled": True, "allow_cloud_fallback": True,
        "default_provider": "openai", "default_model": "gpt-4o-mini",
    })
    response = asyncio.run(router.generate([{"role": "user", "content": "hello"}]))
    assert response.source == "local"
    assert local.generate.await_args.kwargs["model"] == MODEL
    summary = usage.get_summary()
    assert summary["total_requests"] == 2
    assert summary["providers"]["ollama"]["cost_usd"] == 0


def test_cancelled_stream_closes_provider_and_accounts_partial_work(tmp_path):
    router, settings, usage, _, cloud = make_router(tmp_path)
    settings.update_general_settings({"mode": "hybrid", "cloud_enabled": True, "default_provider": "openai", "default_model": "gpt-4o"})
    closed = []

    async def chunks(**_kwargs):
        try:
            yield "A long partially delivered response " * 100
            yield "never consumed"
        finally:
            closed.append(True)

    cloud.stream = chunks

    async def scenario():
        stream = router.stream([{"role": "user", "content": "hello"}])
        await anext(stream)
        await stream.aclose()
        assert closed == [True]

    asyncio.run(scenario())
    summary = usage.get_summary()
    assert summary["total_errors"] == 1
    assert summary["total_cost_usd"] > 0


def test_stream_failure_before_output_can_fallback_and_account(tmp_path):
    router, settings, usage, local, cloud = make_router(tmp_path)
    settings.update_general_settings({"mode": "hybrid", "cloud_enabled": True, "allow_cloud_fallback": True, "default_provider": "openai"})

    async def failing(**_kwargs):
        raise RuntimeError("controlled stream failure")
        yield "unreachable"

    async def fallback(**_kwargs):
        yield "local stream"

    cloud.stream = failing
    local.stream = fallback

    async def scenario():
        return "".join([chunk async for chunk in router.stream([{"role": "user", "content": "hello"}])])

    assert asyncio.run(scenario()) == "local stream"
    assert usage.get_summary()["total_requests"] == 2


def test_usage_reset_keeps_limits_and_price_prefix_is_specific(tmp_path):
    usage = UsageTracker(tmp_path / "usage.json")
    usage.set_budget_limits(daily_budget_usd=0.25, daily_token_limit=10)
    usage.reset()
    assert usage.get_summary()["daily_budget_usd"] == 0.25
    assert usage.get_summary()["daily_token_limit"] == 10
    assert estimate_cost("gpt-4o-mini-2024-07-18", 1_000_000, 0) == 0.15


def test_empty_routing_patch_does_not_freeze_default(tmp_path):
    settings = ProviderSettingsManager(tmp_path / "settings.json")
    settings.update_general_settings({"routing": {}})
    settings.update_general_settings({"default_provider": "openai", "default_model": "gpt-4o-mini"})
    assert settings.get_routing()["general_chat"]["provider"] == "openai"


def test_custom_provider_hostname_substrings_do_not_report_local():
    config = ProviderConfig("custom", "Remote", ProviderType.CUSTOM, endpoint_url="https://localhost.evil.example/v1")
    assert CustomProvider(config).is_local is False
    local = ProviderConfig("custom", "Local", ProviderType.CUSTOM, endpoint_url="http://[::1]:8080/v1")
    assert CustomProvider(local).is_local is True


def test_ollama_stream_errors_are_not_success_and_token_cap_is_sent():
    payloads = []

    def handler(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(200, content=b'{"error":"model unavailable"}\n')

    provider = OllamaProvider(ProviderConfig("ollama", "Local", ProviderType.OLLAMA), transport=httpx.MockTransport(handler))

    async def scenario():
        return [chunk async for chunk in provider.stream([{"role": "user", "content": "hi"}], max_tokens=17)]

    with pytest.raises(RuntimeError, match="model unavailable"):
        asyncio.run(scenario())
    assert payloads[0]["options"]["num_predict"] == 17


def test_gemini_default_settings_use_versioned_api_and_sse(tmp_path):
    settings = ProviderSettingsManager(tmp_path / "settings.json")
    provider_config = settings.get_provider_config("gemini")
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, text='data: {"candidates":[{"content":{"parts":[{"text":"ok"}]}}]}\n\n')

    provider = GeminiProvider(ProviderConfig("gemini", "Gemini", ProviderType.GEMINI, endpoint_url=provider_config["endpoint_url"]), transport=httpx.MockTransport(handler))

    async def scenario():
        with patch.object(provider, "_get_api_key", return_value="fake-key"):
            return "".join([chunk async for chunk in provider.stream([{"role": "user", "content": "hi"}])])

    assert asyncio.run(scenario()) == "ok"
    assert requests[0].url.path.startswith("/v1beta/models/")
    assert requests[0].url.params["alt"] == "sse"


def test_corrupt_credentials_cannot_be_silently_overwritten(tmp_path):
    path = tmp_path / "creds.bin"
    path.write_bytes(b"invalid-encrypted-content")
    store = SecureCredentialStore(path)
    with pytest.raises(ValueError, match="credentials"):
        store.store_credential("openai", "temporary-test-key")
    assert path.read_bytes() == b"invalid-encrypted-content"


@pytest.mark.parametrize("invalid", [
    {"daily_budget_usd": float("nan")}, {"daily_budget_usd": -1},
    {"daily_token_limit": -1}, {"daily_token_limit": 1.5},
    {"routing": {"coding": None}}, {"cloud_enabled": "false"},
    {"mode": "invalid"},
])
def test_settings_reject_invalid_patch_without_partial_change(tmp_path, invalid):
    settings = ProviderSettingsManager(tmp_path / "settings.json")
    settings.update_general_settings({"cloud_enabled": False})
    original_file = settings.storage_path.read_bytes()
    with pytest.raises((ValueError, TypeError)):
        settings.update_general_settings({"cloud_enabled": True, **invalid})
    assert settings.cloud_enabled is False
    assert settings.storage_path.read_bytes() == original_file
