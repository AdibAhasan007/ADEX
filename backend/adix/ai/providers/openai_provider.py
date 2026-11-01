"""OpenAI Provider for ADIX.

Supports official OpenAI API using modern AsyncOpenAI client, Responses/Completions API,
capabilities validation, secure error handling, non-billable connection tests, and streaming.
"""

from __future__ import annotations

import logging
import time
from typing import Any, AsyncIterator

import openai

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

logger = logging.getLogger("adix.ai.providers.openai")

KNOWN_OPENAI_MODELS = [
    ModelInfo("gpt-4o", "GPT-4o (Omni)", ProviderType.OPENAI, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING], 128000, False, "Flagship multimodal intelligence"),
    ModelInfo("gpt-4o-mini", "GPT-4o Mini", ProviderType.OPENAI, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING], 128000, False, "Fast, lightweight multimodal model"),
    ModelInfo("o1", "o1 (Reasoning)", ProviderType.OPENAI, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.REASONING], 200000, False, "Advanced multi-step reasoning"),
    ModelInfo("o3-mini", "o3-mini", ProviderType.OPENAI, [ModelCapability.TEXT, ModelCapability.REASONING, ModelCapability.STREAMING], 200000, False, "Fast reasoning model for math and code"),
]


class OpenAIProvider(AIProvider):
    """Native OpenAI provider adapter."""

    def __init__(self, config: ProviderConfig, client: openai.AsyncOpenAI | None = None, *, credential_store: SecureCredentialStore | None = None):
        super().__init__(config, credential_store=credential_store)
        self._custom_client = client

    def _get_api_key(self) -> str:
        key = self.credential_store.get_credential(self.config.id)
        return key or ""

    def _client(self) -> openai.AsyncOpenAI:
        if self._custom_client is not None:
            return self._custom_client
        api_key = self._get_api_key()
        if not api_key:
            raise ValueError("OpenAI API key is missing. Configure in AI Providers settings.")
        base_url = self.config.endpoint_url or "https://api.openai.com/v1"
        return openai.AsyncOpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=self.config.timeout_seconds,
            max_retries=0,
        )

    async def list_models(self) -> list[ModelInfo]:
        """Query OpenAI models endpoint if authenticated, or return verified model catalog."""
        api_key = self._get_api_key()
        if not api_key:
            return list(KNOWN_OPENAI_MODELS)
        try:
            client = self._client()
            resp = await client.models.list()
            fetched_ids = {m.id for m in resp.data}
            results = []
            for known in KNOWN_OPENAI_MODELS:
                if known.id in fetched_ids:
                    results.append(known)
            if not results:
                for m in resp.data:
                    if "gpt" in m.id or "o1" in m.id or "o3" in m.id:
                        results.append(
                            ModelInfo(
                                id=m.id,
                                name=m.id,
                                provider_type=ProviderType.OPENAI,
                                capabilities=[ModelCapability.TEXT, ModelCapability.STREAMING],
                            )
                        )
            return results or list(KNOWN_OPENAI_MODELS)
        except Exception as e:
            logger.debug("Could not query dynamic OpenAI models: %s", e)
            return list(KNOWN_OPENAI_MODELS)

    async def test_connection(self) -> ConnectionResult:
        """Validate credentials non-billably via models listing."""
        api_key = self._get_api_key()
        if not api_key:
            return ConnectionResult(
                success=False,
                status="not_configured",
                message="OpenAI API key is not configured.",
            )
        started = time.monotonic()
        try:
            client = self._client()
            await client.models.list()
            latency = (time.monotonic() - started) * 1000
            return ConnectionResult(
                success=True,
                status="connected",
                message="OpenAI API authenticated and endpoint reachable.",
                latency_ms=latency,
            )
        except openai.AuthenticationError as e:
            return ConnectionResult(
                success=False,
                status="invalid_api_key",
                message=f"Invalid OpenAI API key: {e.message}",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except openai.RateLimitError as e:
            return ConnectionResult(
                success=False,
                status="rate_limited",
                message=f"OpenAI rate limit or insufficient balance: {e.message}",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except openai.APIConnectionError as e:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"Network error connecting to OpenAI: {e}",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except openai.APITimeoutError:
            return ConnectionResult(
                success=False,
                status="timeout",
                message="OpenAI connection test timed out.",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except Exception as e:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"OpenAI connection error: {e}",
                latency_ms=(time.monotonic() - started) * 1000,
            )

    def report_capabilities(self, model: str | None = None) -> list[ModelCapability]:
        m = (model or self.config.default_model or "gpt-4o-mini").lower()
        caps = [ModelCapability.TEXT, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING]
        if any(v in m for v in ["4o", "vision", "o1"]):
            caps.append(ModelCapability.VISION)
        if any(v in m for v in ["o1", "o3"]):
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
        client = self._client()
        target_model = model or self.config.default_model or "gpt-4o-mini"
        started = time.monotonic()

        formatted_messages = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "user" and images:
                content_blocks: list[dict[str, Any]] = [{"type": "text", "text": content}]
                for img_b64 in images:
                    content_blocks.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"},
                    })
                formatted_messages.append({"role": role, "content": content_blocks})
            else:
                formatted_messages.append({"role": role, "content": content})

        create_kwargs: dict[str, Any] = {
            "model": target_model,
            "messages": formatted_messages,
        }
        # o1 / o3 reasoning models do not accept standard temperature
        if not any(v in target_model.lower() for v in ["o1", "o3"]):
            create_kwargs["temperature"] = kwargs.get("temperature", 0.7)

        if kwargs.get("max_tokens"):
            if any(v in target_model.lower() for v in ["o1", "o3"]):
                create_kwargs["max_completion_tokens"] = kwargs["max_tokens"]
            else:
                create_kwargs["max_tokens"] = kwargs["max_tokens"]

        if tools:
            create_kwargs["tools"] = tools

        try:
            resp = await client.chat.completions.create(**create_kwargs)
            latency = time.monotonic() - started
            text = resp.choices[0].message.content or ""
            prompt_toks = resp.usage.prompt_tokens if resp.usage else 0
            compl_toks = resp.usage.completion_tokens if resp.usage else 0
            total_toks = resp.usage.total_tokens if resp.usage else (prompt_toks + compl_toks)

            cost = estimate_cost(target_model, prompt_toks, compl_toks)

            return ProviderResponse(
                text=text.strip(),
                model=target_model,
                provider="openai",
                source="cloud",
                usage=TokenUsage(
                    input_tokens=prompt_toks,
                    output_tokens=compl_toks,
                    total_tokens=total_toks,
                ),
                latency_seconds=round(latency, 3),
                cost_estimate_usd=cost,
                finish_reason=resp.choices[0].finish_reason or "stop",
                raw_data=resp.model_dump() if hasattr(resp, "model_dump") else {},
            )
        except openai.AuthenticationError as e:
            raise RuntimeError(f"OpenAI Authentication Failed: {e.message}") from e
        except openai.RateLimitError as e:
            raise RuntimeError(f"OpenAI Rate Limit / Balance Error: {e.message}") from e
        except Exception as e:
            raise RuntimeError(f"OpenAI generation failed: {e}") from e

    async def stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        client = self._client()
        target_model = model or self.config.default_model or "gpt-4o-mini"
        stream_kwargs: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "stream": True,
        }
        if not any(v in target_model.lower() for v in ["o1", "o3"]):
            stream_kwargs["temperature"] = kwargs.get("temperature", 0.7)

        stream_resp = await client.chat.completions.create(**stream_kwargs)
        async for chunk in stream_resp:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
