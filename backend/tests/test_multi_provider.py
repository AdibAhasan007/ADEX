# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
"""Comprehensive Unit & Integration Tests for ADIX Multi-Provider AI Engine.

Tests:
- Universal provider interfaces, capabilities, and data models
- Windows DPAPI credential encryption, masking, and environment fallbacks
- Usage and token tracking, cost estimation, and daily budget limits
- Local Ollama provider behavior, model discovery, and offline safety
- Cloud provider adapters (OpenAI, Gemini, Claude, DeepSeek) with controlled mocks
- Custom provider with strict SSRF and private IP blocking
- Smart Model Router with 3 operation modes (Local Only, Cloud Only, Hybrid)
- Explicit cloud fallback permission boundaries
- FastAPI REST endpoints
"""

import asyncio
import socket
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from adix.ai.provider_interface import (
    ModelCapability,
    ModelInfo,
    OperationMode,
    ProviderConfig,
    ProviderResponse,
    ProviderType,
    TokenUsage,
)
from adix.ai.secure_credentials import (
    SecureCredentialStore,
    mask_api_key,
)
from adix.ai.usage_tracker import UsageTracker, estimate_cost
from adix.ai.provider_settings import ProviderSettingsManager
from adix.ai.providers.ollama_provider import OllamaProvider
from adix.ai.providers.openai_provider import OpenAIProvider
from adix.ai.providers.gemini_provider import GeminiProvider
from adix.ai.providers.claude_provider import ClaudeProvider
from adix.ai.providers.deepseek_provider import DeepSeekProvider
from adix.ai.providers.custom_provider import validate_url_security
from adix.ai.provider_registry import ProviderRegistry
from adix.ai.model_router import ModelRouter


# --- 1. Provider Interface & Data Models ---
def test_data_models_serialization():
    m = ModelInfo("gpt-4o", "GPT-4o", ProviderType.OPENAI, [ModelCapability.TEXT, ModelCapability.VISION])
    d = m.to_dict()
    assert d["id"] == "gpt-4o"
    assert "vision" in d["capabilities"]
    assert d["is_local"] is False

    usage = TokenUsage(100, 50, 150)
    u_dict = usage.to_dict()
    assert u_dict["total_tokens"] == 150

    resp = ProviderResponse("Hello Adib", "qwen3.5:4b", "ollama", "local", usage, 0.42, 0.0)
    r_dict = resp.to_dict()
    assert r_dict["source"] == "local"
    assert r_dict["cost_estimate_usd"] == 0.0


# --- 2. Secure DPAPI Credentials Management ---
def test_secure_credentials_storage_and_masking(tmp_path):
    store = SecureCredentialStore(tmp_path / "creds.bin")
    store.store_credential("openai", "sk-proj-1234567890abcdef")
    store.store_credential("gemini", "AIzaSyABCDEF123456789")

    # Plaintext retrieval in backend
    assert store.get_credential("openai") == "sk-proj-1234567890abcdef"
    assert store.get_credential("gemini") == "AIzaSyABCDEF123456789"

    # Masked representation for frontend
    masked = store.get_masked_map()
    assert masked["openai"].startswith("sk-")
    assert masked["openai"].endswith("cdef")
    assert "1234567890" not in masked["openai"]

    # Delete
    store.delete_credential("openai")
    assert store.get_credential("openai") is None

    # Mask utility
    assert mask_api_key("") == ""
    assert mask_api_key("short") == "••••••••"


# --- 3. Usage & Cost Tracking ---
def test_usage_tracking_and_budget_limits(tmp_path):
    tracker = UsageTracker(tmp_path / "usage.json")

    # Cost calculations
    gpt_cost = estimate_cost("gpt-4o", 1000, 500)
    assert gpt_cost > 0
    ollama_cost = estimate_cost("qwen3.5:4b", 5000, 1000)
    assert ollama_cost == 0.0

    # Record usage
    c1 = tracker.record_usage("openai", "gpt-4o", 2000, 1000, 1.2)
    assert c1 > 0
    tracker.record_usage("ollama", "qwen3.5:4b", 500, 200, 0.3)

    summary = tracker.get_summary()
    assert summary["total_requests"] == 2
    assert summary["total_input_tokens"] == 2500
    assert summary["providers"]["ollama"]["cost_usd"] == 0.0

    # Budget limit enforcement
    tracker.set_budget_limits(daily_budget_usd=0.000001)
    within, msg = tracker.check_budget_limits()
    assert within is False
    assert "budget limit reached" in msg.lower()


# --- 4. Provider Settings & Task Routing ---
def test_provider_settings_modes_and_routing(tmp_path):
    mgr = ProviderSettingsManager(tmp_path / "settings.json")
    # Default is Local Only
    assert mgr.mode == OperationMode.LOCAL_ONLY
    assert mgr.cloud_enabled is False
    assert mgr.allow_cloud_fallback is False

    # Switch mode
    mgr.mode = OperationMode.HYBRID
    assert mgr.mode == OperationMode.HYBRID

    # Task routing
    mgr.set_task_routing("coding", "claude", "claude-3-5-sonnet-20241022")
    routing = mgr.get_routing()
    assert routing["coding"]["provider"] == "claude"

    # Custom provider management
    mgr.update_provider_config("custom-groq", {
        "name": "Groq",
        "provider_type": "custom",
        "endpoint_url": "https://api.groq.com/openai/v1",
        "enabled": True,
    })
    custom_cfg = mgr.get_provider_config("custom-groq")
    assert custom_cfg is not None
    assert custom_cfg["name"] == "Groq"

    # Builtin provider cannot be deleted
    assert mgr.delete_custom_provider("ollama") is False
    # Custom provider can be deleted
    assert mgr.delete_custom_provider("custom-groq") is True


# --- 5. SSRF & Custom Provider Security ---
def test_custom_provider_ssrf_guards(monkeypatch):
    # Security assertions must not depend on a live third-party DNS service.
    def resolve(host, port, **_kwargs):
        address = "127.0.0.1" if host in ("localhost", "127.0.0.1") else "169.254.169.254" if host == "169.254.169.254" else "8.8.8.8"
        return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, port))]

    monkeypatch.setattr("adix.ai.providers.custom_provider.socket.getaddrinfo", resolve)
    # Loopback HTTP is allowed
    safe, _ = validate_url_security("http://127.0.0.1:11434/v1")
    assert safe is True
    safe, _ = validate_url_security("http://localhost:8000/v1")
    assert safe is True

    # Remote HTTPS is allowed
    safe, _ = validate_url_security("https://api.together.xyz/v1")
    assert safe is True

    # Insecure remote HTTP is blocked
    safe, msg = validate_url_security("http://api.together.xyz/v1")
    assert safe is False
    assert "must use https" in msg.lower()

    # Cloud instance metadata service (169.254.169.254) is blocked
    safe, msg = validate_url_security("http://169.254.169.254/latest/meta-data")
    assert safe is False


def test_custom_provider_unresolved_host_is_denied(monkeypatch):
    def unavailable(*_args, **_kwargs):
        raise socket.gaierror("fixture DNS unavailable")

    monkeypatch.setattr("adix.ai.providers.custom_provider.socket.getaddrinfo", unavailable)
    safe, _ = validate_url_security("https://provider.example/v1")
    assert safe is False


# --- 6. Local Ollama Provider Mock Test ---
def test_ollama_provider_mocked():
    async def scenario():
        def mock_handler(request: httpx.Request):
            if request.url.path == "/api/version":
                return httpx.Response(200, json={"version": "0.40.5"})
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "qwen3.5:4b", "size": 2500000000}]})
            if request.url.path == "/api/chat":
                return httpx.Response(200, json={
                    "message": {"content": "Hello Adib from Ollama"},
                    "eval_count": 15,
                    "prompt_eval_count": 8,
                    "done": True,
                })
            return httpx.Response(404)

        transport = httpx.MockTransport(mock_handler)
        cfg = ProviderConfig("ollama", "Local Ollama", ProviderType.OLLAMA, True, "http://127.0.0.1:11434", default_model="qwen3.5:4b")
        provider = OllamaProvider(cfg, transport=transport)

        # Test connection
        conn = await provider.test_connection()
        assert conn.success is True
        assert "0.40.5" in conn.message

        # List models
        models = await provider.list_models()
        assert any(m.id == "qwen3.5:4b" for m in models)

        # Generate
        resp = await provider.generate([{"role": "user", "content": "hi"}])
        assert resp.text == "Hello Adib from Ollama"
        assert resp.source == "local"
        assert resp.cost_estimate_usd == 0.0

    asyncio.run(scenario())


# --- 7. OpenAI Provider Mock Test ---
def test_openai_provider_mocked():
    async def scenario():
        mock_client = AsyncMock()
        mock_client.models.list = AsyncMock()
        mock_choice = MagicMock()
        mock_choice.message.content = "OpenAI response"
        mock_choice.finish_reason = "stop"
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]
        mock_resp.usage.prompt_tokens = 10
        mock_resp.usage.completion_tokens = 20
        mock_resp.usage.total_tokens = 30
        mock_client.chat.completions.create = AsyncMock(return_value=mock_resp)

        cfg = ProviderConfig("openai", "OpenAI", ProviderType.OPENAI, True, default_model="gpt-4o-mini")
        provider = OpenAIProvider(cfg, client=mock_client)

        # Before key: returns not_configured
        conn_pre = await provider.test_connection()
        assert conn_pre.status == "not_configured"

        with patch.object(provider, "_get_api_key", return_value="sk-test-key"):
            conn = await provider.test_connection()
            assert conn.success is True

            resp = await provider.generate([{"role": "user", "content": "hi"}])
            assert resp.text == "OpenAI response"
            assert resp.source == "cloud"
            assert resp.usage.total_tokens == 30

    asyncio.run(scenario())


# --- 8. Gemini Provider Mock Test ---
def test_gemini_provider_mocked():
    async def scenario():
        def mock_handler(request: httpx.Request):
            if "generateContent" in request.url.path:
                return httpx.Response(200, json={
                    "candidates": [{
                        "content": {"parts": [{"text": "Gemini response"}]},
                        "finishReason": "STOP",
                    }],
                    "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 18},
                })
            if "/models" in request.url.path:
                return httpx.Response(200, json={"models": [{"name": "models/gemini-1.5-flash", "displayName": "Flash"}]})
            return httpx.Response(404)

        transport = httpx.MockTransport(mock_handler)
        cfg = ProviderConfig("gemini", "Google Gemini", ProviderType.GEMINI, True, default_model="gemini-1.5-flash")
        provider = GeminiProvider(cfg, transport=transport)

        with patch.object(provider, "_get_api_key", return_value="AIzaSyTest"):
            conn = await provider.test_connection()
            assert conn.success is True

            resp = await provider.generate([{"role": "user", "content": "hello"}])
            assert resp.text == "Gemini response"
            assert resp.source == "cloud"

    asyncio.run(scenario())


# --- 9. Claude Provider Mock Test ---
def test_claude_provider_mocked():
    async def scenario():
        mock_client = AsyncMock()
        mock_client.models.list = AsyncMock()
        mock_block = MagicMock()
        mock_block.type = "text"
        mock_block.text = "Claude response"
        mock_msg = MagicMock()
        mock_msg.content = [mock_block]
        mock_msg.usage.input_tokens = 15
        mock_msg.usage.output_tokens = 25
        mock_msg.stop_reason = "end_turn"
        mock_client.messages.create = AsyncMock(return_value=mock_msg)

        cfg = ProviderConfig("claude", "Anthropic Claude", ProviderType.CLAUDE, True, default_model="claude-3-5-haiku-20241022")
        provider = ClaudeProvider(cfg, client=mock_client)

        with patch.object(provider, "_get_api_key", return_value="sk-ant-test"):
            conn = await provider.test_connection()
            assert conn.success is True

            resp = await provider.generate([{"role": "user", "content": "hi"}])
            assert resp.text == "Claude response"
            assert resp.source == "cloud"

    asyncio.run(scenario())


# --- 10. DeepSeek Provider Mock Test ---
def test_deepseek_provider_mocked():
    async def scenario():
        def mock_handler(request: httpx.Request):
            if "/chat/completions" in request.url.path:
                return httpx.Response(200, json={
                    "choices": [{"message": {"content": "DeepSeek R1 response"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 30, "total_tokens": 40},
                })
            if "/models" in request.url.path:
                return httpx.Response(200, json={"data": [{"id": "deepseek-reasoner"}]})
            return httpx.Response(404)

        transport = httpx.MockTransport(mock_handler)
        cfg = ProviderConfig("deepseek", "DeepSeek", ProviderType.DEEPSEEK, True, default_model="deepseek-reasoner")
        provider = DeepSeekProvider(cfg, transport=transport)

        with patch.object(provider, "_get_api_key", return_value="sk-deepseek-test"):
            conn = await provider.test_connection()
            assert conn.success is True

            resp = await provider.generate([{"role": "user", "content": "calculate"}])
            assert resp.text == "DeepSeek R1 response"

    asyncio.run(scenario())


# --- 11. Model Router Mode Enforcement ---
def test_model_router_modes_and_fallback(tmp_path):
    async def scenario():
        settings_mgr = ProviderSettingsManager(tmp_path / "settings.json")
        usage_trk = UsageTracker(tmp_path / "usage.json")
        registry = ProviderRegistry()

        # Mock Ollama provider
        mock_ollama = AsyncMock()
        mock_ollama.provider_id = "ollama"
        mock_ollama.is_local = True
        mock_ollama.config = ProviderConfig("ollama", "Ollama", ProviderType.OLLAMA, True)
        mock_ollama.report_capabilities = MagicMock(return_value=[ModelCapability.TEXT])
        mock_ollama.generate = AsyncMock(return_value=ProviderResponse("Local Ollama Answer", "qwen3.5:4b", "ollama", "local"))
        registry.register_provider(mock_ollama)

        # Mock Cloud Claude provider
        mock_claude = AsyncMock()
        mock_claude.provider_id = "claude"
        mock_claude.is_local = False
        mock_claude.config = ProviderConfig("claude", "Claude", ProviderType.CLAUDE, True)
        mock_claude.report_capabilities = MagicMock(return_value=[ModelCapability.TEXT])
        mock_claude.generate = AsyncMock(return_value=ProviderResponse("Claude Answer", "claude-3-5-sonnet", "claude", "cloud"))
        registry.register_provider(mock_claude)

        router = ModelRouter()
        router.settings = settings_mgr
        router.registry = registry
        router.usage_tracker = usage_trk

        # Test Mode 1: Local Only
        settings_mgr.mode = OperationMode.LOCAL_ONLY
        resp = await router.generate([{"role": "user", "content": "hi"}], task="coding", preferred_provider="claude")
        assert resp.text == "Local Ollama Answer"
        assert resp.source == "local"

        # Test Mode 2: Cloud Only with cloud_enabled=False -> raises PermissionError
        settings_mgr.mode = OperationMode.CLOUD_ONLY
        settings_mgr.cloud_enabled = False
        with pytest.raises(PermissionError):
            await router.generate([{"role": "user", "content": "hi"}], task="general_chat")

        # Test Mode 3: Hybrid mode routing
        settings_mgr.mode = OperationMode.HYBRID
        settings_mgr.cloud_enabled = True
        settings_mgr.set_task_routing("coding", "claude", "claude-3-5-sonnet")
        resp_hybrid = await router.generate([{"role": "user", "content": "write code"}], task="coding")
        assert resp_hybrid.text == "Claude Answer"
        assert resp_hybrid.source == "cloud"

        # Test Mode 3: Cloud Failure with allow_cloud_fallback=False -> raises Exception
        settings_mgr.allow_cloud_fallback = False
        mock_claude.generate = AsyncMock(side_effect=RuntimeError("API Gateway Timeout"))
        with pytest.raises(RuntimeError):
            await router.generate([{"role": "user", "content": "write code"}], task="coding")

        # Test Mode 3: Cloud Failure with allow_cloud_fallback=True -> fallback to local Ollama
        settings_mgr.allow_cloud_fallback = True
        fallback_resp = await router.generate([{"role": "user", "content": "write code"}], task="coding")
        assert "[Cloud Fallback]" in fallback_resp.text
        assert "Local Ollama Answer" in fallback_resp.text

    asyncio.run(scenario())


# --- 12. FastAPI Multi-Provider REST Endpoints ---
def test_ai_provider_rest_endpoints(tmp_path):
    from fastapi.testclient import TestClient
    from adix.app import create_app
    from adix.ai.adapter import LocalModel
    from adix.ai.checks import AiChecks

    def mock_ollama_handler(request):
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.40.5"})
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3.5:4b", "size": 1000}]})
        return httpx.Response(404)

    checks = AiChecks(LocalModel(transport=httpx.MockTransport(mock_ollama_handler)), tmp_path / "checks.json")
    app = create_app(tmp_path / "state.sqlite3", ai_checks=checks, manage_runtime=False, allow_test_bypass=True)

    with TestClient(app) as client:
        # Isolate settings, credentials, and usage for this test
        client.app.state.ai_settings = ProviderSettingsManager(tmp_path / "test_settings.json")
        client.app.state.ai_creds = SecureCredentialStore(tmp_path / "test_creds.bin")
        client.app.state.ai_usage = UsageTracker(tmp_path / "test_usage.json")
        # Auth token
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        # 1. GET /api/ai/settings
        res_settings = client.get("/api/ai/settings", headers=headers)
        assert res_settings.status_code == 200
        settings_data = res_settings.json()
        assert settings_data["mode"] == "local_only"
        assert settings_data["cloud_enabled"] is False

        # 2. POST /api/ai/settings (Switch to Hybrid)
        res_patch = client.post("/api/ai/settings", json={"mode": "hybrid", "cloud_enabled": True}, headers=headers)
        assert res_patch.status_code == 200
        assert res_patch.json()["settings"]["mode"] == "hybrid"
        assert res_patch.json()["settings"]["cloud_enabled"] is True

        # 3. GET /api/ai/providers
        res_provs = client.get("/api/ai/providers", headers=headers)
        assert res_provs.status_code == 200
        providers = res_provs.json()["providers"]
        assert any(p["id"] == "ollama" for p in providers)
        assert any(p["id"] == "openai" for p in providers)

        # 4. POST /api/ai/providers (Add custom provider with encrypted key)
        res_custom = client.post(
            "/api/ai/providers",
            json={
                "id": "custom-mock",
                "name": "Custom Mock API",
                "provider_type": "custom",
                "endpoint_url": "http://127.0.0.1:8000/v1",
                "api_key": "sk-secret-test-key-12345",
                "enabled": True,
                "default_model": "mock-model",
            },
            headers=headers,
        )
        assert res_custom.status_code == 200
        saved = res_custom.json()["provider"]
        assert saved["has_key"] is True
        assert "2345" in saved["api_key_masked"]
        assert "secret" not in saved["api_key_masked"]

        # 5. GET /api/ai/providers/{id}/models
        res_models = client.get("/api/ai/providers/ollama/models", headers=headers)
        assert res_models.status_code == 200
        assert "models" in res_models.json()

        # 6. GET /api/ai/usage
        res_usage = client.get("/api/ai/usage", headers=headers)
        assert res_usage.status_code == 200
        assert "total_requests" in res_usage.json()

        # 7. POST /api/ai/usage/reset
        res_reset = client.post("/api/ai/usage/reset", json={}, headers=headers)
        assert res_reset.status_code == 200

        # 8. DELETE /api/ai/providers/{id}
        # Built-in cannot be deleted
        res_del_builtin = client.delete("/api/ai/providers/ollama", headers=headers)
        assert res_del_builtin.status_code == 400

        # Custom can be deleted
        res_del_custom = client.delete("/api/ai/providers/custom-mock", headers=headers)
        assert res_del_custom.status_code == 200
        assert res_del_custom.json()["status"] == "deleted"

        # 9. POST /api/ai/stream
        # Mock provider in router for stream
        async def dummy_stream(messages, model=None, **kwargs):
            yield "Hello"
            yield " "
            yield "Adib"

        mock_prov = AsyncMock()
        mock_prov.provider_id = "ollama"
        mock_prov.is_local = True
        mock_prov.stream = dummy_stream
        client.app.state.ai_router.registry.register_provider(mock_prov)

        res_stream = client.post(
            "/api/ai/stream",
            json={"messages": [{"role": "user", "content": "hi"}], "task": "general_chat"},
            headers=headers,
        )
        assert res_stream.status_code == 200
        assert "Hello Adib" in res_stream.text


# --- 13. Provider Settings Persistence Across Reloads ---
def test_provider_settings_persistence_across_reloads(tmp_path):
    storage = tmp_path / "persistent_settings.json"
    mgr1 = ProviderSettingsManager(storage)
    mgr1.update_general_settings({
        "mode": "hybrid",
        "default_provider": "openai",
        "default_model": "gpt-4o",
        "cloud_enabled": True,
        "daily_budget_usd": 15.0,
        "daily_token_limit": 1000000,
        "routing": {"coding": {"provider": "claude", "model": "claude-3-5-sonnet"}},
    })
    mgr1.update_provider_config("custom-api", {
        "name": "Custom Endpoint",
        "provider_type": "custom",
        "endpoint_url": "https://api.custom.com/v1",
        "default_model": "custom-model",
        "enabled": True,
    })

    # Instantiate new manager from same file to simulate application restart
    mgr2 = ProviderSettingsManager(storage)
    assert mgr2.mode == OperationMode.HYBRID
    assert mgr2.default_provider == "openai"
    assert mgr2.default_model == "gpt-4o"
    assert mgr2.cloud_enabled is True
    assert mgr2.get_all_settings()["daily_budget_usd"] == 15.0
    assert mgr2.get_routing()["coding"]["provider"] == "claude"
    prov2 = mgr2.get_provider_config("custom-api")
    assert prov2 is not None
    assert prov2["endpoint_url"] == "https://api.custom.com/v1"


# --- 14. Live Provider Switching and Route Execution ---
def test_changing_active_provider_changes_routing(tmp_path):
    async def run_scenario():
        settings = ProviderSettingsManager(tmp_path / "settings.json")
        usage = UsageTracker(tmp_path / "usage.json")
        registry = ProviderRegistry()

        # Mock Ollama (local)
        mock_ollama = AsyncMock()
        mock_ollama.provider_id = "ollama"
        mock_ollama.is_local = True
        mock_ollama.config = ProviderConfig("ollama", "Ollama", ProviderType.OLLAMA, True)
        mock_ollama.report_capabilities = MagicMock(return_value=[ModelCapability.TEXT])
        mock_ollama.generate = AsyncMock(return_value=ProviderResponse("Ollama Output", "qwen3.5:4b", "ollama", "local"))
        registry.register_provider(mock_ollama)

        # Mock OpenAI (cloud)
        mock_openai = AsyncMock()
        mock_openai.provider_id = "openai"
        mock_openai.is_local = False
        mock_openai.config = ProviderConfig("openai", "OpenAI", ProviderType.OPENAI, True)
        mock_openai.report_capabilities = MagicMock(return_value=[ModelCapability.TEXT])
        mock_openai.generate = AsyncMock(return_value=ProviderResponse("OpenAI Output", "gpt-4o", "openai", "cloud"))
        registry.register_provider(mock_openai)

        # Mock Claude (cloud)
        mock_claude = AsyncMock()
        mock_claude.provider_id = "claude"
        mock_claude.is_local = False
        mock_claude.config = ProviderConfig("claude", "Claude", ProviderType.CLAUDE, True)
        mock_claude.report_capabilities = MagicMock(return_value=[ModelCapability.TEXT])
        mock_claude.generate = AsyncMock(return_value=ProviderResponse("Claude Output", "claude-3-5-sonnet", "claude", "cloud"))
        registry.register_provider(mock_claude)

        router = ModelRouter()
        router.settings = settings
        router.registry = registry
        router.usage_tracker = usage

        # Default state: Local Only -> strictly Ollama
        settings.mode = OperationMode.LOCAL_ONLY
        res1 = await router.generate([{"role": "user", "content": "hi"}], task="general_chat")
        assert res1.provider == "ollama"
        assert res1.source == "local"

        # Even with preferred_provider="openai", Local Only forces Ollama
        res1_force = await router.generate([{"role": "user", "content": "hi"}], task="general_chat", preferred_provider="openai")
        assert res1_force.provider == "ollama"
        assert res1_force.source == "local"

        # User enables Cloud and sets mode to Hybrid, default_provider to OpenAI
        settings.update_general_settings({
            "mode": "hybrid",
            "cloud_enabled": True,
            "default_provider": "openai",
            "default_model": "gpt-4o",
        })
        res2 = await router.generate([{"role": "user", "content": "hi"}], task="general_chat")
        assert res2.provider == "openai"
        assert res2.source == "cloud"
        assert res2.text == "OpenAI Output"

        # User configures task routing: coding -> claude
        settings.set_task_routing("coding", "claude", "claude-3-5-sonnet")
        res3 = await router.generate([{"role": "user", "content": "def func():"}], task="coding")
        assert res3.provider == "claude"
        assert res3.source == "cloud"
        assert res3.text == "Claude Output"

        # A disabled selected provider requires explicit fallback permission.
        mock_openai.config.enabled = False
        with pytest.raises(ValueError, match="not configured or enabled"):
            await router.generate([{"role": "user", "content": "hi"}], task="general_chat")
        settings.allow_cloud_fallback = True
        res4 = await router.generate([{"role": "user", "content": "hi"}], task="general_chat")
        assert res4.provider == "ollama"
        assert res4.source == "local"

    asyncio.run(run_scenario())


# --- 15. Streaming Accounting, Budget Enforcement & Cancellation Tracking ---
def test_streaming_accounting_and_budget_guards(tmp_path):
    async def run_scenario():
        settings = ProviderSettingsManager(tmp_path / "stream_settings.json")
        usage = UsageTracker(tmp_path / "stream_usage.json")
        registry = ProviderRegistry()

        # Mock cloud provider with streaming generator
        async def mock_stream_chunks(messages, model=None, **kwargs):
            yield "Alpha "
            yield "Beta "
            yield "Gamma."

        mock_prov = AsyncMock()
        mock_prov.provider_id = "openai"
        mock_prov.is_local = False
        mock_prov.config = ProviderConfig("openai", "OpenAI", ProviderType.OPENAI, True)
        mock_prov.stream = mock_stream_chunks
        registry.register_provider(mock_prov)

        # Mock Ollama for streaming fallback
        async def mock_ollama_stream(messages, model=None, **kwargs):
            yield "Ollama fallback stream"

        mock_ollama = AsyncMock()
        mock_ollama.provider_id = "ollama"
        mock_ollama.is_local = True
        mock_ollama.config = ProviderConfig("ollama", "Ollama", ProviderType.OLLAMA, True)
        mock_ollama.stream = mock_ollama_stream
        registry.register_provider(mock_ollama)

        router = ModelRouter()
        router.settings = settings
        router.registry = registry
        router.usage_tracker = usage

        settings.mode = OperationMode.HYBRID
        settings.cloud_enabled = True
        settings.update_general_settings({"default_provider": "openai", "default_model": "gpt-4o-mini"})

        # 1. Normal streaming records usage
        collected = []
        async for chunk in router.stream([{"role": "user", "content": "hello stream"}], task="general_chat"):
            collected.append(chunk)

        assert "".join(collected) == "Alpha Beta Gamma."
        summary = usage.get_summary()
        assert summary["total_requests"] == 1
        assert summary["total_tokens"] > 0
        assert summary["providers"]["openai"]["requests"] == 1

        # 2. Daily budget limit reached
        usage.set_budget_limits(daily_budget_usd=0.000001)
        settings.allow_cloud_fallback = False
        with pytest.raises(PermissionError) as exc_info:
            async for _ in router.stream([{"role": "user", "content": "test"}], task="general_chat"):
                pass
        assert "budget limit reached" in str(exc_info.value).lower()

        # 3. Allow cloud fallback when budget exceeded -> routes to local Ollama
        settings.allow_cloud_fallback = True
        fallback_chunks = []
        async for chunk in router.stream([{"role": "user", "content": "test"}], task="general_chat"):
            fallback_chunks.append(chunk)
        assert "".join(fallback_chunks) == "Ollama fallback stream"

        # 4. Stream error or cancellation records is_error in usage
        async def failing_stream(messages, model=None, **kwargs):
            yield "First chunk"
            raise RuntimeError("Network disconnected abruptly")

        mock_prov.stream = failing_stream
        usage.set_budget_limits(daily_budget_usd=100.0)  # reset budget
        with pytest.raises(RuntimeError):
            async for _ in router.stream([{"role": "user", "content": "fail"}], task="general_chat"):
                pass

        summary_after_err = usage.get_summary()
        assert summary_after_err["total_errors"] >= 1

    asyncio.run(run_scenario())


# --- 16. Concurrent Thread Safety during Registry Reload ---
def test_concurrent_registry_reload(tmp_path):
    import concurrent.futures

    _ = ProviderSettingsManager(tmp_path / "concurrent_settings.json")
    registry = ProviderRegistry()

    def do_reload():
        for _ in range(20):
            registry.reload()

    def do_reads():
        for _ in range(50):
            provs = registry.list_providers()
            assert len(provs) > 0
            p = registry.get_provider("ollama")
            assert p is not None

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        futures = [
            executor.submit(do_reload),
            executor.submit(do_reads),
            executor.submit(do_reload),
            executor.submit(do_reads),
        ]
        for f in concurrent.futures.as_completed(futures):
            f.result()
