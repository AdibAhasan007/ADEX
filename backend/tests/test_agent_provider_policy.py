"""Pinned planner routes and strict mode failure paths use controlled providers."""

import asyncio
from dataclasses import asdict
import importlib
from types import SimpleNamespace

import pytest

from adix.ai.model_router import ModelRouter
from adix.ai.provider_interface import ModelCapability, OperationMode, ProviderConfig, ProviderResponse, ProviderType, TokenUsage
from adix.ai.provider_registry import ProviderRegistry
from adix.ai.provider_settings import ProviderSettingsManager
from adix.ai.usage_tracker import UsageTracker


class RecordingProvider:
    def __init__(self, provider_id, model, local):
        self.provider_id, self.is_local = provider_id, local
        self.config = ProviderConfig(provider_id, "Fixture", ProviderType.OLLAMA if local else ProviderType.OPENAI,
                                     default_model=model)
        self.calls = []
        self.failure = None
        self.response = None
        self.closed = False
        self.hold = False

    def report_capabilities(self, _model):
        return [ModelCapability.TEXT]

    async def generate(self, **kwargs):
        self.calls.append(kwargs)
        if self.hold:
            try:
                await asyncio.Event().wait()
            finally:
                self.closed = True
        if self.failure:
            raise self.failure
        if self.response is not None:
            return self.response
        return ProviderResponse('{"action":"block","verdict":"Fixture only"}', kwargs["model"], self.provider_id,
                                "local" if self.is_local else "cloud", TokenUsage(10, 8))

    async def stream(self, **kwargs):
        response = await self.generate(**kwargs)
        yield response.text


@pytest.fixture
def routed(tmp_path):
    settings = ProviderSettingsManager(tmp_path / "providers.json")
    registry = ProviderRegistry(settings=settings)
    local = RecordingProvider("ollama", "local-fixture", True)
    cloud = RecordingProvider("openai", "cloud-fixture", False)
    registry.register_provider(local)
    registry.register_provider(cloud)
    usage = UsageTracker(tmp_path / "usage.json")
    settings.update_general_settings({"mode": "cloud_only", "cloud_enabled": True,
                                     "default_provider": "openai", "default_model": "cloud-fixture"})
    return ModelRouter(settings=settings, registry=registry, usage_tracker=usage), local, cloud


def planner(router, **kwargs):
    from adix.agent.model_adapter import RoutedPlannerModel
    provider, model, _ = router.select_route(task="reasoning")
    policy = {"policy_version": 1, "mode": router.settings.mode.value,
              "provider_id": provider, "model_id": model,
              "cloud_enabled": router.settings.cloud_enabled and router.settings.mode != OperationMode.LOCAL_ONLY,
              "allow_fallback": False, "max_output_tokens": 512}
    return RoutedPlannerModel(router, policy, **kwargs)


@pytest.mark.anyio
@pytest.mark.parametrize("streaming", [False, True])
@pytest.mark.parametrize("blocked_by", ["provider", "budget"])
async def test_cloud_only_never_falls_back_even_with_old_hybrid_permission(routed, streaming, blocked_by):
    router, local, cloud = routed
    router.settings.allow_cloud_fallback = True
    cloud.failure = RuntimeError("PRIVATE fixture provider failure")
    if blocked_by == "budget":
        router.usage_tracker.check_budget_limits = lambda: (False, "Fixture quota reached")
    with pytest.raises((RuntimeError, PermissionError)):
        if streaming:
            _ = [chunk async for chunk in router.stream([{"role": "user", "content": "Public fixture"}])]
        else:
            await router.generate([{"role": "user", "content": "Public fixture"}])
    assert local.calls == []
    assert len(cloud.calls) == (0 if blocked_by == "budget" else 1)


def test_cloud_mode_does_not_choose_a_provider_from_enabled_inventory(routed):
    router, _, _ = routed
    router.settings.update_general_settings({"default_provider": "ollama"})
    with pytest.raises(ValueError):
        router.select_route()


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["local_only", "cloud_only"])
async def test_saved_mode_calls_only_its_selected_provider_once(routed, mode):
    router, local, cloud = routed
    router.settings.update_general_settings({"mode": mode, "cloud_enabled": mode != "local_only",
                                            "default_provider": "ollama" if mode == "local_only" else "openai",
                                            "default_model": "local-fixture" if mode == "local_only" else "cloud-fixture"})
    adapter = planner(router)
    result = await adapter.generate([{"role": "user", "content": "Public fixture"}])
    selected, other = (local, cloud) if mode == "local_only" else (cloud, local)
    assert result["text"].startswith('{"action"')
    assert result["provider"] == selected.provider_id and result["model"] == selected.config.default_model
    assert len(selected.calls) == 1 and other.calls == []
    assert selected.calls[0]["max_tokens"] == 512


@pytest.mark.anyio
@pytest.mark.parametrize("change", ["mode", "consent", "provider", "model", "disabled", "missing", "budget"])
async def test_changed_or_unavailable_policy_denies_before_provider_call(routed, change):
    from adix.agent.model_adapter import PlannerProviderError
    router, local, cloud = routed
    adapter = planner(router)
    if change == "mode":
        router.settings.mode = OperationMode.LOCAL_ONLY
    elif change == "consent":
        router.settings.cloud_enabled = False
    elif change == "provider":
        router.settings.update_general_settings({"default_provider": "ollama"})
    elif change == "model":
        router.settings.update_general_settings({"default_model": "changed-model"})
    elif change == "disabled":
        cloud.config.enabled = False
    elif change == "missing":
        router.registry._providers.pop("openai")
    else:
        router.usage_tracker.check_budget_limits = lambda: (False, "PRIVATE quota body")
    with pytest.raises(PlannerProviderError) as error:
        await adapter.generate([{"role": "user", "content": "Public fixture"}])
    assert error.value.stage == "planner" and error.value.code
    assert "PRIVATE" not in str(error.value)
    assert local.calls == [] and cloud.calls == []


@pytest.mark.anyio
async def test_failure_is_safe_and_has_no_router_or_sdk_retry(routed):
    from adix.agent.model_adapter import PlannerProviderError
    router, local, cloud = routed
    router.settings.update_general_settings({"mode": "hybrid", "allow_cloud_fallback": True})
    adapter = planner(router)
    cloud.failure = RuntimeError("PRIVATE key and provider response")
    with pytest.raises(PlannerProviderError) as error:
        await adapter.generate([{"role": "user", "content": "Public fixture"}])
    assert error.value.code == "provider_failed" and "PRIVATE" not in str(error.value)
    assert len(cloud.calls) == 1 and local.calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["empty", "not_text", "truncated", "wrong_model"])
async def test_incomplete_or_mismatched_response_is_not_a_planner_result(routed, defect):
    from adix.agent.model_adapter import PlannerProviderError
    router, _, cloud = routed
    cloud.response = ProviderResponse("", "cloud-fixture", "openai", "cloud")
    if defect == "not_text":
        cloud.response.text = {"PRIVATE": "invalid response"}
    elif defect == "truncated":
        cloud.response.text, cloud.response.finish_reason = '{"tool":"write_', "length"
    elif defect == "wrong_model":
        cloud.response.text, cloud.response.model = "{}", "wrong-model"
    with pytest.raises(PlannerProviderError) as error:
        await planner(router).generate([{"role": "user", "content": "Public fixture"}])
    assert error.value.code == "invalid_response" and "PRIVATE" not in str(error.value)
    assert len(cloud.calls) == 1


@pytest.mark.anyio
async def test_policy_revocation_during_provider_await_discards_late_result(routed):
    from adix.agent.model_adapter import PlannerProviderError
    router, _, cloud = routed
    adapter = planner(router)
    original = cloud.generate
    async def changed(**kwargs):
        response = await original(**kwargs)
        router.settings.cloud_enabled = False
        await asyncio.sleep(0)
        return response
    cloud.generate = changed
    with pytest.raises(PlannerProviderError) as error:
        await adapter.generate([{"role": "user", "content": "Public fixture"}])
    assert error.value.code == "policy_changed"


@pytest.mark.anyio
@pytest.mark.parametrize("cancel", [False, True])
async def test_timeout_and_stop_retire_the_owned_request(routed, cancel):
    from adix.agent.model_adapter import PlannerProviderError
    router, _, cloud = routed
    cloud.hold = True
    adapter = planner(router, timeout_seconds=0.05)
    task = asyncio.create_task(adapter.generate([{"role": "user", "content": "Public fixture"}]))
    if cancel:
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        with pytest.raises(PlannerProviderError) as error:
            await task
        assert error.value.code == "provider_timeout"
    assert cloud.closed and len(cloud.calls) == 1


@pytest.mark.anyio
async def test_task_request_and_token_limits_cannot_expand_between_planner_steps(routed):
    from adix.agent.model_adapter import PlannerProviderError
    router, _, cloud = routed
    adapter = planner(router, max_requests=2, max_total_output_tokens=700)
    await adapter.generate([{"role": "user", "content": "First fixture"}])
    await adapter.generate([{"role": "user", "content": "Second fixture"}])
    with pytest.raises(PlannerProviderError) as error:
        await adapter.generate([{"role": "user", "content": "Third fixture"}])
    assert error.value.code == "request_budget_exhausted"
    assert [call["max_tokens"] for call in cloud.calls] == [512, 188]


@pytest.mark.anyio
async def test_one_absolute_deadline_is_shared_across_steps(routed):
    from adix.agent.model_adapter import PlannerProviderError
    router, _, cloud = routed
    now = [10.0]
    adapter = planner(router, timeout_seconds=2, clock=lambda: now[0])
    await adapter.generate([{"role": "user", "content": "First fixture"}])
    now[0] = 12.0
    with pytest.raises(PlannerProviderError) as error:
        await adapter.generate([{"role": "user", "content": "Too late"}])
    assert error.value.code == "provider_timeout" and len(cloud.calls) == 1


@pytest.mark.parametrize("kind", ["openai", "claude"])
def test_sdk_clients_disable_hidden_http_retries(monkeypatch, kind):
    from adix.ai.providers.openai_provider import OpenAIProvider
    from adix.ai.providers.claude_provider import ClaudeProvider
    module = f"adix.ai.providers.{kind}_provider"
    observed = []
    def constructor(**kwargs):
        observed.append(kwargs)
        return SimpleNamespace()
    monkeypatch.setattr(f"{module}.{'openai.AsyncOpenAI' if kind == 'openai' else 'anthropic.AsyncAnthropic'}", constructor)
    cls = OpenAIProvider if kind == "openai" else ClaudeProvider
    provider = cls(ProviderConfig(kind, "Fixture", ProviderType.OPENAI if kind == "openai" else ProviderType.CLAUDE))
    monkeypatch.setattr(provider, "_get_api_key", lambda: "SYNTHETIC-ONLY")
    provider._client()
    assert observed[0]["max_retries"] == 0


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["openai", "claude"])
async def test_sdk_server_error_reaches_only_one_mock_http_attempt(monkeypatch, kind):
    from adix.ai.providers.openai_provider import OpenAIProvider
    from adix.ai.providers.claude_provider import ClaudeProvider
    http = importlib.import_module("httpx" if kind == "openai" else "httpx2")
    sdk = importlib.import_module("openai" if kind == "openai" else "anthropic")
    factory_name = "AsyncOpenAI" if kind == "openai" else "AsyncAnthropic"
    original_factory = getattr(sdk, factory_name)
    calls, clients = [], []
    def server_error(request):
        calls.append(request.method)
        return http.Response(500, json={"error": {"message": "Fixture unavailable", "type": "server_error"}})
    def constructor(**kwargs):
        client = original_factory(**kwargs, http_client=http.AsyncClient(transport=http.MockTransport(server_error), trust_env=False))
        clients.append(client)
        return client
    monkeypatch.setattr(sdk, factory_name, constructor)
    cls = OpenAIProvider if kind == "openai" else ClaudeProvider
    provider = cls(ProviderConfig(kind, "Fixture", ProviderType.OPENAI if kind == "openai" else ProviderType.CLAUDE))
    monkeypatch.setattr(provider, "_get_api_key", lambda: "SYNTHETIC-ONLY")
    try:
        with pytest.raises(RuntimeError):
            await provider.generate([{"role": "user", "content": "Public fixture"}], model="fixture-model")
        assert calls == ["POST"]
    finally:
        for client in clients:
            await client.close()


def test_policy_snapshot_does_not_retain_mutable_caller_dictionary(routed):
    from adix.agent.model_adapter import RoutedPlannerModel
    router, _, _ = routed
    initial = {"policy_version": 1, "mode": "cloud_only", "provider_id": "openai", "model_id": "cloud-fixture",
               "cloud_enabled": True, "allow_fallback": False, "max_output_tokens": 512}
    adapter = RoutedPlannerModel(router, initial)
    initial["provider_id"] = "ollama"
    assert asdict(adapter.policy)["provider_id"] == "openai"
