"""Bounded planner inference through the exact saved provider policy."""

import asyncio
from dataclasses import asdict
import math
import time

from .task_spec import ProviderPolicy, parse_provider_policy
from ..ai.provider_interface import ModelCapability, ProviderResponse


class PlannerProviderError(RuntimeError):
    """Safe recovery code; never include credentials or raw provider responses."""

    stage = "planner"

    def __init__(self, code: str):
        self.code = code
        super().__init__(f"Planner request blocked ({code}).")


class RoutedPlannerModel:
    """One per task; attempts, output allowance and deadline are never renewed.

    A boolean fallback allowance does not name an alternate route, so this adapter
    intentionally stays pinned. A future fallback requires an explicit target in
    a versioned policy rather than selecting from enabled providers or key presence.
    """

    def __init__(self, router, policy: dict | ProviderPolicy, *, timeout_seconds: float = 60,
                 max_requests: int = 12, max_total_output_tokens: int = 8192,
                 deadline: float | None = None, clock=time.monotonic):
        self.router = router
        self.policy = parse_provider_policy(asdict(policy) if isinstance(policy, ProviderPolicy) else policy)
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 120
                or type(max_requests) is not int or not 1 <= max_requests <= 12
                or type(max_total_output_tokens) is not int or not 1 <= max_total_output_tokens <= 98_304):
            raise ValueError("Invalid bounded planner allowance.")
        self.clock = clock
        now = self.clock()
        if deadline is not None and (isinstance(deadline, bool) or not isinstance(deadline, (int, float))
                                     or not math.isfinite(deadline) or not now < deadline <= now + 600):
            raise ValueError("Invalid bounded planner deadline.")
        self.deadline = min(now + timeout_seconds, deadline) if deadline is not None else now + timeout_seconds
        self.max_requests, self.max_total_output_tokens = max_requests, max_total_output_tokens
        self._requests, self._reserved_tokens = 0, 0
        self._active = False

    def validate_policy(self) -> tuple[str, str, str]:
        """Recheck current consent/configuration without starting any engine or I/O."""
        settings = self.router.settings
        mode = getattr(settings.mode, "value", settings.mode)
        effective_cloud = settings.cloud_enabled and mode != "local_only"
        if mode != self.policy.mode or effective_cloud != self.policy.cloud_enabled:
            raise PlannerProviderError("policy_changed")
        provider = self.router.registry.get_provider(self.policy.provider_id)
        if not provider or not provider.config.enabled:
            raise PlannerProviderError("provider_unavailable")
        source = "local" if provider.is_local else "cloud"
        expected = (self.policy.provider_id, self.policy.model_id, source)
        try:
            selected = self.router.select_route(task="reasoning")
        except (ValueError, PermissionError):
            raise PlannerProviderError("policy_changed") from None
        if selected != expected:
            raise PlannerProviderError("policy_changed")
        try:
            if ModelCapability.TEXT not in provider.report_capabilities(self.policy.model_id):
                raise PlannerProviderError("provider_unavailable")
        except PlannerProviderError:
            raise
        except Exception:
            raise PlannerProviderError("provider_unavailable") from None
        return expected

    @staticmethod
    def _validate_messages(messages):
        if not isinstance(messages, list) or not 1 <= len(messages) <= 32:
            raise PlannerProviderError("invalid_request")
        size = 0
        for item in messages:
            if (not isinstance(item, dict) or item.keys() != {"role", "content"}
                    or item["role"] not in {"system", "user", "assistant"}
                    or not isinstance(item["content"], str)):
                raise PlannerProviderError("invalid_request")
            size += len(item["content"].encode("utf-8"))
        if not 1 <= size <= 128_000:
            raise PlannerProviderError("invalid_request")

    async def generate(self, messages: list[dict]) -> dict:
        self._validate_messages(messages)
        expected = self.validate_policy()
        remaining = self.deadline - self.clock()
        if remaining <= 0:
            raise PlannerProviderError("provider_timeout")
        if self._active:
            raise PlannerProviderError("provider_busy")
        if self._requests >= self.max_requests:
            raise PlannerProviderError("request_budget_exhausted")
        token_limit = min(self.policy.max_output_tokens, self.max_total_output_tokens - self._reserved_tokens)
        if token_limit <= 0:
            raise PlannerProviderError("token_budget_exhausted")
        self._requests += 1
        # Reserve the full allowed output, even when an attempt fails or usage is
        # unavailable. Error retries therefore cannot enlarge the task budget.
        self._reserved_tokens += token_limit
        self._active = True
        try:
            async with asyncio.timeout(remaining):
                response = await self.router.generate(
                    messages, task="reasoning", preferred_provider=self.policy.provider_id,
                    preferred_model=self.policy.model_id, expected_route=expected,
                    allow_fallback=False, max_tokens=token_limit,
                )
            if self.clock() >= self.deadline:
                raise PlannerProviderError("provider_timeout")
            self.validate_policy()
            if (not isinstance(response, ProviderResponse) or not isinstance(response.text, str)
                    or not response.text.strip() or len(response.text.encode("utf-8")) > 262_144
                    or response.model != self.policy.model_id or response.provider != self.policy.provider_id
                    or response.source != expected[2]
                    or not isinstance(response.finish_reason, str)
                    or response.finish_reason.lower() not in {"stop", "end_turn", "stop_sequence", "complete"}):
                raise PlannerProviderError("invalid_response")
            return {"text": response.text.strip(), "provider": response.provider, "model": response.model,
                    "source": response.source, "truncated": False}
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            raise PlannerProviderError("provider_timeout") from None
        except PlannerProviderError:
            raise
        except PermissionError:
            raise PlannerProviderError("provider_budget_exhausted") from None
        except Exception:
            raise PlannerProviderError("provider_failed") from None
        finally:
            self._active = False
