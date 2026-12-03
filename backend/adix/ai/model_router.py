"""Smart Model Router for ADIX.

Central engine for AI model routing, mode enforcement (Local Only, Cloud Only, Hybrid),
task-specific capability checks, bounded fallbacks, and usage tracking.
"""

from __future__ import annotations

import logging
import time
from contextlib import aclosing
from typing import Any, AsyncIterator

from .provider_interface import (
    ModelCapability,
    OperationMode,
    ProviderResponse,
)
from .provider_registry import ProviderRegistry, get_provider_registry
from .provider_settings import ProviderSettingsManager, get_settings_manager
from .usage_tracker import UsageTracker, get_usage_tracker

logger = logging.getLogger("adix.ai.model_router")


class ModelRouter:
    """Smart router orchestrating AI inference across local and cloud providers."""

    def __init__(self, *, settings: ProviderSettingsManager | None = None, registry: ProviderRegistry | None = None, usage_tracker: UsageTracker | None = None):
        self.settings = settings or get_settings_manager()
        self.registry = registry or (ProviderRegistry(settings=self.settings) if settings else get_provider_registry())
        self.usage_tracker = usage_tracker or get_usage_tracker()

    def _local_route(self, preferred_model: str | None = None) -> tuple[str, str, str]:
        provider = self.registry.get_provider("ollama")
        if not provider or not provider.config.enabled or not provider.is_local:
            raise ValueError("Local Ollama provider is not configured or enabled.")
        model = provider.config.default_model
        if self.settings.default_provider == "ollama":
            model = self.settings.default_model or model
        return "ollama", preferred_model or model, "local"

    def _can_fallback(self, source: str, request_mode: OperationMode, allowed: bool) -> bool:
        # A stale hybrid preference never overrides a strict request mode. Check
        # again after awaits so revoking permission also prevents a new fallback.
        return (source == "cloud" and request_mode == OperationMode.HYBRID
                and self.settings.mode == OperationMode.HYBRID and allowed
                and self.settings.allow_cloud_fallback)

    def select_route(
        self,
        task: str = "general_chat",
        preferred_provider: str | None = None,
        preferred_model: str | None = None,
        has_images: bool = False,
        has_tools: bool = False,
    ) -> tuple[str, str, str]:
        """Determine (provider_id, model_name, source) based on mode, task, and capabilities.

        Returns:
            tuple[provider_id, model_name, source ("local" | "cloud")]
        """
        mode = self.settings.mode

        # 1. Mode 1: Local Only (Strict Default)
        if mode == OperationMode.LOCAL_ONLY:
            return self._local_route(preferred_model if preferred_provider in (None, "ollama") else None)

        # 2. Mode 2: Cloud Only
        if mode == OperationMode.CLOUD_ONLY:
            if not self.settings.cloud_enabled:
                raise PermissionError("Cloud Only mode is active, but cloud access is disabled in settings.")
            provider_id = preferred_provider or self.settings.default_provider
            provider = self.registry.get_provider(provider_id)
            if not provider or provider.is_local or not provider.config.enabled:
                raise ValueError(f"No active cloud provider configured for Cloud Only mode (target: {provider_id}).")
            model_name = preferred_model or (
                self.settings.default_model if preferred_provider is None
                and provider_id == self.settings.default_provider else provider.config.default_model
            )
            return provider_id, model_name, "cloud"

        # 3. Mode 3: Hybrid
        # If cloud access is turned off globally, force local ollama
        if not self.settings.cloud_enabled:
            logger.info("Cloud access disabled; routing hybrid task '%s' to local Ollama.", task)
            return self._local_route()

        custom_routing = getattr(self.settings, "_data", {}).get("routing", {})
        if preferred_provider:
            provider_id = preferred_provider
            selected = self.registry.get_provider(provider_id)
            model_name = preferred_model or (selected.config.default_model if selected else "")
        elif task in custom_routing and custom_routing[task].get("provider") not in ("default", ""):
            task_pref = custom_routing[task]
            provider_id = task_pref.get("provider", self.settings.default_provider)
            model_name = preferred_model or task_pref.get("model", self.settings.default_model)
        elif self.settings.default_provider != "ollama":
            # If user explicitly configured a default cloud/custom provider, use it for unmapped tasks
            provider_id = self.settings.default_provider
            model_name = preferred_model or self.settings.default_model
        else:
            routing = self.settings.get_routing()
            task_pref = routing.get(task, {"provider": "ollama", "model": self.settings.default_model})
            provider_id = task_pref.get("provider", "ollama")
            model_name = preferred_model or task_pref.get("model", self.settings.default_model)

        provider = self.registry.get_provider(provider_id)
        if not provider or not provider.config.enabled:
            if self.settings.allow_cloud_fallback:
                return self._local_route()
            raise ValueError("Selected hybrid provider is not configured or enabled.")

        is_cloud = not provider.is_local
        return provider_id, model_name, "cloud" if is_cloud else "local"

    async def generate(
        self,
        messages: list[dict[str, Any]],
        task: str = "general_chat",
        preferred_provider: str | None = None,
        preferred_model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
        allow_fallback: bool | None = None,
        expected_route: tuple[str, str, str] | None = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        """Execute generation across selected route with security boundaries, fallbacks, and metrics."""
        has_images = bool(images)
        has_tools = bool(tools)
        request_mode = self.settings.mode
        fallback_allowed = self.settings.allow_cloud_fallback and allow_fallback is not False

        provider_id, model_name, source = self.select_route(
            task=task,
            preferred_provider=preferred_provider,
            preferred_model=preferred_model,
            has_images=has_images,
            has_tools=has_tools,
        )
        if expected_route is not None and (provider_id, model_name, source) != expected_route:
            raise PermissionError("The saved provider route is no longer selected.")

        provider = self.registry.get_provider(provider_id)
        if not provider:
            raise ValueError(f"Selected AI Provider '{provider_id}' is not registered.")

        # Capability check
        caps = provider.report_capabilities(model_name)
        if has_images and ModelCapability.VISION not in caps:
            # Check if another provider has vision or warn
            logger.warning("Selected model %s (%s) does not advertise VISION capability.", model_name, provider_id)

        # Budget limit check and atomic reservation for cloud providers
        reservation_id: str | None = None
        if source == "cloud":
            within_budget, budget_msg = self.usage_tracker.check_budget_limits()
            if not within_budget:
                if self._can_fallback(source, request_mode, fallback_allowed):
                    logger.warning("%s. Falling back to local Ollama.", budget_msg)
                    provider_id, model_name, source = self._local_route()
                    provider = self.registry.get_provider("ollama")
                else:
                    raise PermissionError(budget_msg)
            elif hasattr(self.usage_tracker, "reserve_spend"):
                ok, res_id, res_err = self.usage_tracker.reserve_spend(0.01)
                if not ok:
                    if self._can_fallback(source, request_mode, fallback_allowed):
                        logger.warning("%s. Falling back to local Ollama.", res_err)
                        provider_id, model_name, source = self._local_route()
                        provider = self.registry.get_provider("ollama")
                    else:
                        raise PermissionError(res_err)
                else:
                    reservation_id = res_id

        try:
            resp = await self._generate_once(provider, model_name, messages, tools, images, reservation_id=reservation_id, **kwargs)
            return resp

        except Exception as err:
            logger.error("AI Generation failed on provider %s: %s", provider_id, type(err).__name__)
            if self._can_fallback(source, request_mode, fallback_allowed):
                local_id, local_model, _ = self._local_route()
                fallback_resp = await self._generate_once(
                    self.registry.get_provider(local_id), local_model, messages, tools, images, **kwargs,
                )
                fallback_resp.text = f"[Cloud Fallback] {fallback_resp.text}"
                return fallback_resp
            raise

    async def _generate_once(self, provider, model_name, messages, tools, images, reservation_id: str | None = None, **kwargs):
        started = time.monotonic()
        try:
            resp = await provider.generate(
                messages=messages,
                model=model_name,
                tools=tools,
                images=images,
                **kwargs,
            )
            # Record usage
            in_toks = resp.usage.input_tokens if resp.usage else 0
            out_toks = resp.usage.output_tokens if resp.usage else 0
            latency = time.monotonic() - started
            if reservation_id and hasattr(self.usage_tracker, "commit_spend"):
                cost = self.usage_tracker.commit_spend(
                    reservation_id,
                    provider=provider.provider_id,
                    model=resp.model or model_name,
                    input_tokens=in_toks,
                    output_tokens=out_toks,
                    latency_seconds=latency,
                    is_error=False,
                    is_local=provider.is_local,
                )
            else:
                cost = self.usage_tracker.record_usage(
                    provider=provider.provider_id,
                    model=resp.model or model_name,
                    input_tokens=in_toks,
                    output_tokens=out_toks,
                    latency_seconds=latency,
                    is_error=False,
                    is_local=provider.is_local,
                )
            resp.cost_estimate_usd = cost
            resp.provider = provider.provider_id
            resp.source = "local" if provider.is_local else "cloud"
            return resp

        except BaseException:
            if reservation_id and hasattr(self.usage_tracker, "release_spend"):
                self.usage_tracker.release_spend(reservation_id)
            self.usage_tracker.record_usage(
                provider=provider.provider_id,
                model=model_name,
                input_tokens=0,
                output_tokens=0,
                latency_seconds=time.monotonic() - started,
                is_error=True,
                is_local=provider.is_local,
            )
            raise

    async def stream(
        self,
        messages: list[dict[str, Any]],
        task: str = "general_chat",
        preferred_provider: str | None = None,
        preferred_model: str | None = None,
        allow_fallback: bool | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """Stream chunks from selected route with budget enforcement and usage accounting."""
        request_mode = self.settings.mode
        fallback_allowed = self.settings.allow_cloud_fallback and allow_fallback is not False
        provider_id, model_name, source = self.select_route(
            task=task,
            preferred_provider=preferred_provider,
            preferred_model=preferred_model,
        )
        provider = self.registry.get_provider(provider_id)
        if not provider:
            raise ValueError(f"Provider '{provider_id}' is not registered.")

        # Budget limit check for cloud providers
        if source == "cloud":
            within_budget, budget_msg = self.usage_tracker.check_budget_limits()
            if not within_budget:
                if self._can_fallback(source, request_mode, fallback_allowed):
                    logger.warning("%s. Falling back to local Ollama for streaming.", budget_msg)
                    provider_id, model_name, source = self._local_route()
                    provider = self.registry.get_provider("ollama")
                    if not provider:
                        raise PermissionError(budget_msg)
                else:
                    raise PermissionError(budget_msg)

        emitted = False
        try:
            async with aclosing(self._stream_once(provider, model_name, messages, **kwargs)) as chunks:
                async for chunk in chunks:
                    emitted = True
                    yield chunk
        except Exception:
            # Switching after partial output would splice unrelated answers together.
            if not self._can_fallback(source, request_mode, fallback_allowed) or emitted:
                raise
            local_id, local_model, _ = self._local_route()
            local = self.registry.get_provider(local_id)
            async with aclosing(self._stream_once(local, local_model, messages, **kwargs)) as chunks:
                async for chunk in chunks:
                    yield chunk

    async def _stream_once(self, provider, model_name, messages, **kwargs):
        started = time.monotonic()
        total_chars = 0
        is_error = False
        approx_in_tokens = max(1, sum(len(str(m.get("content", ""))) // 4 for m in messages))

        try:
            async with aclosing(provider.stream(messages=messages, model=model_name, **kwargs)) as chunks:
                async for chunk in chunks:
                    total_chars += len(chunk)
                    yield chunk
        except BaseException:
            is_error = True
            raise
        finally:
            latency = time.monotonic() - started
            approx_out_tokens = max(1 if total_chars > 0 else 0, total_chars // 4)
            try:
                self.usage_tracker.record_usage(
                    provider=provider.provider_id,
                    model=model_name,
                    input_tokens=approx_in_tokens,
                    output_tokens=approx_out_tokens,
                    latency_seconds=latency,
                    is_error=is_error,
                    is_local=provider.is_local,
                )
            except Exception as e:
                logger.warning("Failed to record streaming usage: %s", e)


_router_instance: ModelRouter | None = None


def get_model_router() -> ModelRouter:
    global _router_instance
    if _router_instance is None:
        _router_instance = ModelRouter()
    return _router_instance
