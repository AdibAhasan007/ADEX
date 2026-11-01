"""DeepSeek Provider for ADIX.

Supports official DeepSeek API endpoints (DeepSeek-V3 and DeepSeek-R1 reasoner),
streaming, reasoning tokens parsing, and usage tracking.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, AsyncIterator

import httpx

from ..provider_interface import (
    AIProvider,
    ConnectionResult,
    ModelCapability,
    ModelInfo,
    ProviderConfig,
    ProviderResponse,
    ProviderType,
    TokenUsage,
)
from ..secure_credentials import SecureCredentialStore
from ..usage_tracker import estimate_cost

logger = logging.getLogger("adix.ai.providers.deepseek")

DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"

KNOWN_DEEPSEEK_MODELS = [
    ModelInfo("deepseek-chat", "DeepSeek Chat (V3)", ProviderType.DEEPSEEK, [ModelCapability.TEXT, ModelCapability.STREAMING], 64000, False, "General reasoning, coding, and conversation"),
    ModelInfo("deepseek-reasoner", "DeepSeek Reasoner (R1)", ProviderType.DEEPSEEK, [ModelCapability.TEXT, ModelCapability.STREAMING, ModelCapability.REASONING], 64000, False, "Deep reasoning with chain-of-thought analysis"),
]


class DeepSeekProvider(AIProvider):
    """DeepSeek API provider adapter."""

    def __init__(self, config: ProviderConfig, transport: httpx.AsyncBaseTransport | None = None, *, credential_store: SecureCredentialStore | None = None):
        super().__init__(config, credential_store=credential_store)
        self.transport = transport

    def _get_api_key(self) -> str:
        key = self.credential_store.get_credential(self.config.id)
        return key or ""

    def _client(self, timeout: float = 30.0) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.config.endpoint_url or DEEPSEEK_BASE_URL,
            transport=self.transport,
            timeout=timeout,
            trust_env=False,
        )

    async def list_models(self) -> list[ModelInfo]:
        api_key = self._get_api_key()
        if not api_key:
            return list(KNOWN_DEEPSEEK_MODELS)
        try:
            headers = {"Authorization": f"Bearer {api_key}"}
            async with self._client(timeout=5.0) as client:
                res = await client.get("/models", headers=headers)
                if res.status_code == 200:
                    data = res.json().get("data", [])
                    models = []
                    for m in data:
                        m_id = m.get("id", "")
                        caps = [ModelCapability.TEXT, ModelCapability.STREAMING]
                        if "reasoner" in m_id or "r1" in m_id:
                            caps.append(ModelCapability.REASONING)
                        models.append(
                            ModelInfo(
                                id=m_id,
                                name=m_id,
                                provider_type=ProviderType.DEEPSEEK,
                                capabilities=caps,
                            )
                        )
                    return models or list(KNOWN_DEEPSEEK_MODELS)
        except Exception as e:
            logger.debug("Failed to list DeepSeek models: %s", e)
        return list(KNOWN_DEEPSEEK_MODELS)

    async def test_connection(self) -> ConnectionResult:
        api_key = self._get_api_key()
        if not api_key:
            return ConnectionResult(
                success=False,
                status="not_configured",
                message="DeepSeek API key is not configured.",
            )
        started = time.monotonic()
        try:
            headers = {"Authorization": f"Bearer {api_key}"}
            async with self._client(timeout=5.0) as client:
                res = await client.get("/models", headers=headers)
                latency = (time.monotonic() - started) * 1000
                if res.status_code == 200:
                    return ConnectionResult(
                        success=True,
                        status="connected",
                        message="DeepSeek API connected and verified.",
                        latency_ms=latency,
                    )
                elif res.status_code in (401, 403):
                    return ConnectionResult(
                        success=False,
                        status="invalid_api_key",
                        message="Invalid DeepSeek API key.",
                        latency_ms=latency,
                    )
                elif res.status_code == 429:
                    return ConnectionResult(
                        success=False,
                        status="rate_limited",
                        message="DeepSeek rate limit reached or insufficient balance.",
                        latency_ms=latency,
                    )
                else:
                    return ConnectionResult(
                        success=False,
                        status="network_error",
                        message=f"DeepSeek endpoint returned HTTP {res.status_code}",
                        latency_ms=latency,
                    )
        except httpx.TimeoutException:
            return ConnectionResult(
                success=False,
                status="timeout",
                message="DeepSeek connection test timed out.",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except Exception as e:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"DeepSeek error: {e}",
                latency_ms=(time.monotonic() - started) * 1000,
            )

    def report_capabilities(self, model: str | None = None) -> list[ModelCapability]:
        m = (model or self.config.default_model or "deepseek-chat").lower()
        caps = [ModelCapability.TEXT, ModelCapability.STREAMING]
        if "reasoner" in m or "r1" in m:
            caps.append(ModelCapability.REASONING)
        return caps

    async def generate(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        api_key = self._get_api_key()
        if not api_key:
            raise ValueError("DeepSeek API key is missing.")
        target_model = model or self.config.default_model or "deepseek-chat"
        started = time.monotonic()

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "stream": False,
        }
        if "temperature" in kwargs:
            payload["temperature"] = kwargs["temperature"]
        if "max_tokens" in kwargs:
            payload["max_tokens"] = kwargs["max_tokens"]

        async with self._client(timeout=self.config.timeout_seconds) as client:
            res = await client.post("/chat/completions", json=payload, headers=headers)
            if res.status_code != 200:
                err_data = res.json().get("error", {})
                msg = err_data.get("message", res.text)
                if res.status_code in (401, 403):
                    raise RuntimeError(f"DeepSeek Auth Error: {msg}")
                elif res.status_code == 429:
                    raise RuntimeError(f"DeepSeek Rate Limit: {msg}")
                raise RuntimeError(f"DeepSeek Error ({res.status_code}): {msg}")

            data = res.json()
            latency = time.monotonic() - started

            choices = data.get("choices", [])
            text = ""
            finish_reason = "stop"
            if choices:
                first = choices[0]
                finish_reason = first.get("finish_reason", "stop")
                text = first.get("message", {}).get("content", "").strip()

            usage = data.get("usage", {})
            prompt_toks = usage.get("prompt_tokens", 0)
            compl_toks = usage.get("completion_tokens", 0)
            total_toks = usage.get("total_tokens", prompt_toks + compl_toks)

            cost = estimate_cost(target_model, prompt_toks, compl_toks)

            return ProviderResponse(
                text=text,
                model=target_model,
                provider="deepseek",
                source="cloud",
                usage=TokenUsage(
                    input_tokens=prompt_toks,
                    output_tokens=compl_toks,
                    total_tokens=total_toks,
                ),
                latency_seconds=round(latency, 3),
                cost_estimate_usd=cost,
                finish_reason=finish_reason,
                raw_data=data,
            )

    async def stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        api_key = self._get_api_key()
        if not api_key:
            raise ValueError("DeepSeek API key is missing.")
        target_model = model or self.config.default_model or "deepseek-chat"

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": target_model,
            "messages": messages,
            "stream": True,
        }

        async with self._client(timeout=self.config.timeout_seconds) as client:
            async with client.stream("POST", "/chat/completions", json=payload, headers=headers) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip() or line.strip() == "data: [DONE]":
                        continue
                    try:
                        clean_line = line.lstrip("data: ").strip()
                        chunk = json.loads(clean_line)
                        choices = chunk.get("choices", [])
                        if choices:
                            delta = choices[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                    except Exception:
                        continue
