"""Google Gemini Provider for ADIX.

Supports official Google GenAI API, native multimodal vision, streaming,
non-billable connection testing via models listing, and accurate token tracking.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, AsyncIterator
from urllib.parse import urlparse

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

logger = logging.getLogger("adix.ai.providers.gemini")

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

KNOWN_GEMINI_MODELS = [
    ModelInfo("gemini-flash-lite-latest", "Gemini Flash-Lite Latest", ProviderType.GEMINI, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING], 1048576, False, "Active fast, quota-friendly multimodal model for Free and Pay tiers"),
    ModelInfo("gemini-3.5-flash-lite", "Gemini 3.5 Flash Lite", ProviderType.GEMINI, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING], 1048576, False, "Fast, lightweight multimodal model"),
    ModelInfo("gemini-flash-latest", "Gemini Flash Latest", ProviderType.GEMINI, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING], 1048576, False, "Standard Gemini Flash latest pointer"),
    ModelInfo("gemini-pro-latest", "Gemini Pro Latest", ProviderType.GEMINI, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING, ModelCapability.REASONING], 2097152, False, "Complex reasoning (Pay-as-you-go tier)"),
]


class GeminiProvider(AIProvider):
    """Native Google Gemini provider adapter."""

    def __init__(self, config: ProviderConfig, transport: httpx.AsyncBaseTransport | None = None, *, credential_store: SecureCredentialStore | None = None):
        super().__init__(config, credential_store=credential_store)
        self.transport = transport

    def _get_api_key(self) -> str:
        key = self.credential_store.get_credential(self.config.id)
        return key or ""

    def _client(self, timeout: float = 30.0) -> httpx.AsyncClient:
        base_url = self.config.endpoint_url or GEMINI_BASE_URL
        if not urlparse(base_url).path.strip("/"):
            base_url = base_url.rstrip("/") + "/v1beta"
        return httpx.AsyncClient(
            base_url=base_url,
            transport=self.transport,
            timeout=timeout,
            trust_env=False,
        )

    async def list_models(self) -> list[ModelInfo]:
        api_key = self._get_api_key()
        if not api_key:
            return list(KNOWN_GEMINI_MODELS)
        try:
            async with self._client(timeout=5.0) as client:
                res = await client.get(f"/models?key={api_key}")
                if res.status_code == 200:
                    data = res.json()
                    models = []
                    for m in data.get("models", []):
                        m_id = m.get("name", "").replace("models/", "")
                        if "gemini" in m_id:
                            caps = [ModelCapability.TEXT, ModelCapability.STREAMING, ModelCapability.VISION]
                            models.append(
                                ModelInfo(
                                    id=m_id,
                                    name=m.get("displayName", m_id),
                                    provider_type=ProviderType.GEMINI,
                                    capabilities=caps,
                                    context_window=m.get("inputTokenLimit", 1048576),
                                    description=m.get("description", ""),
                                )
                            )
                    return models or list(KNOWN_GEMINI_MODELS)
        except Exception as e:
            logger.debug("Failed to fetch dynamic Gemini models: %s", e)
        return list(KNOWN_GEMINI_MODELS)

    async def test_connection(self) -> ConnectionResult:
        api_key = self._get_api_key()
        if not api_key:
            return ConnectionResult(
                success=False,
                status="not_configured",
                message="Google Gemini API key is not configured.",
            )
        started = time.monotonic()
        try:
            async with self._client(timeout=5.0) as client:
                res = await client.get(f"/models?key={api_key}")
                latency = (time.monotonic() - started) * 1000
                if res.status_code == 200:
                    models_count = len(res.json().get("models", []))
                    return ConnectionResult(
                        success=True,
                        status="connected",
                        message=f"Google Gemini connected ({models_count} models accessible).",
                        latency_ms=latency,
                    )
                elif res.status_code in (400, 401, 403):
                    data = res.json().get("error", {})
                    return ConnectionResult(
                        success=False,
                        status="invalid_api_key",
                        message=f"Invalid Gemini API key: {data.get('message', res.text)}",
                        latency_ms=latency,
                    )
                elif res.status_code == 429:
                    return ConnectionResult(
                        success=False,
                        status="rate_limited",
                        message="Google Gemini API quota exceeded or rate limited.",
                        latency_ms=latency,
                    )
                else:
                    return ConnectionResult(
                        success=False,
                        status="network_error",
                        message=f"Gemini endpoint returned HTTP {res.status_code}",
                        latency_ms=latency,
                    )
        except httpx.TimeoutException:
            return ConnectionResult(
                success=False,
                status="timeout",
                message="Google Gemini connection test timed out.",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except Exception as e:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"Google Gemini error: {e}",
                latency_ms=(time.monotonic() - started) * 1000,
            )

    def report_capabilities(self, model: str | None = None) -> list[ModelCapability]:
        return [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING]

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
            raise ValueError("Google Gemini API key is missing.")
        target_model = model or self.config.default_model or "gemini-flash-lite-latest"
        started = time.monotonic()

        # Format Gemini contents
        contents = []
        system_instruction = None

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                system_instruction = {"parts": [{"text": content}]}
                continue

            parts: list[dict[str, Any]] = [{"text": content}]
            if role == "user" and images:
                for img_b64 in images:
                    parts.append({
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": img_b64,
                        }
                    })
            contents.append({
                "role": "model" if role == "assistant" else "user",
                "parts": parts,
            })

        payload: dict[str, Any] = {"contents": contents}
        if system_instruction:
            payload["system_instruction"] = system_instruction

        gen_config: dict[str, Any] = {}
        if "temperature" in kwargs:
            gen_config["temperature"] = kwargs["temperature"]
        if "max_tokens" in kwargs:
            gen_config["maxOutputTokens"] = kwargs["max_tokens"]
        if gen_config:
            payload["generationConfig"] = gen_config

        async with self._client(timeout=self.config.timeout_seconds) as client:
            res = await client.post(
                f"/models/{target_model}:generateContent?key={api_key}",
                json=payload,
            )
            if res.status_code != 200:
                err_data = res.json().get("error", {})
                msg = err_data.get("message", res.text)
                if res.status_code in (401, 403):
                    raise RuntimeError(f"Gemini Auth Error: {msg}")
                elif res.status_code == 429:
                    raise RuntimeError(f"Gemini Rate Limit Error: {msg}")
                raise RuntimeError(f"Gemini Generation Failed ({res.status_code}): {msg}")

            data = res.json()
            latency = time.monotonic() - started

            text = ""
            candidates = data.get("candidates", [])
            finish_reason = "stop"
            if candidates:
                cand = candidates[0]
                finish_reason = cand.get("finishReason", "stop")
                parts = cand.get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()

            usage_meta = data.get("usageMetadata", {})
            prompt_toks = usage_meta.get("promptTokenCount", 0)
            candidates_toks = usage_meta.get("candidatesTokenCount", 0)
            total_toks = usage_meta.get("totalTokenCount", prompt_toks + candidates_toks)

            cost = estimate_cost(target_model, prompt_toks, candidates_toks)

            return ProviderResponse(
                text=text,
                model=target_model,
                provider="gemini",
                source="cloud",
                usage=TokenUsage(
                    input_tokens=prompt_toks,
                    output_tokens=candidates_toks,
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
            raise ValueError("Google Gemini API key is missing.")
        target_model = model or self.config.default_model or "gemini-1.5-flash"

        contents = []
        for msg in messages:
            role = msg.get("role", "user")
            contents.append({
                "role": "model" if role == "assistant" else "user",
                "parts": [{"text": msg.get("content", "")}],
            })

        async with self._client(timeout=self.config.timeout_seconds) as client:
            async with client.stream(
                "POST",
                f"/models/{target_model}:streamGenerateContent?key={api_key}&alt=sse",
                json={"contents": contents},
            ) as response:
                response.raise_for_status()
                async for chunk in response.aiter_lines():
                    if not chunk.strip():
                        continue
                    try:
                        clean_chunk = chunk.lstrip("data: ").strip()
                        if not clean_chunk:
                            continue
                        data = json.loads(clean_chunk)
                        candidates = data.get("candidates", [])
                        if candidates:
                            parts = candidates[0].get("content", {}).get("parts", [])
                            for p in parts:
                                if "text" in p:
                                    yield p["text"]
                    except Exception:
                        continue
