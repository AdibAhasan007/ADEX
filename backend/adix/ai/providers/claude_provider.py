"""Anthropic Claude Provider for ADIX.

Supports official Anthropic Messages API, native AsyncAnthropic client,
multimodal image input, streaming, and token usage tracking.
"""

from __future__ import annotations

import logging
import time
from typing import Any, AsyncIterator

import anthropic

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

logger = logging.getLogger("adix.ai.providers.claude")

KNOWN_CLAUDE_MODELS = [
    ModelInfo("claude-3-5-sonnet-20241022", "Claude 3.5 Sonnet", ProviderType.CLAUDE, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING, ModelCapability.REASONING], 200000, False, "State-of-the-art coding and complex reasoning"),
    ModelInfo("claude-3-5-haiku-20241022", "Claude 3.5 Haiku", ProviderType.CLAUDE, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING], 200000, False, "Fast, lightweight intelligence for quick interactions"),
    ModelInfo("claude-3-opus-20240229", "Claude 3 Opus", ProviderType.CLAUDE, [ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING, ModelCapability.TOOL_CALLING], 200000, False, "Deep analysis and extensive research"),
]


class ClaudeProvider(AIProvider):
    """Native Anthropic Claude provider adapter."""

    def __init__(self, config: ProviderConfig, client: anthropic.AsyncAnthropic | None = None, *, credential_store: SecureCredentialStore | None = None):
        super().__init__(config, credential_store=credential_store)
        self._custom_client = client

    def _get_api_key(self) -> str:
        key = self.credential_store.get_credential(self.config.id)
        return key or ""

    def _client(self) -> anthropic.AsyncAnthropic:
        if self._custom_client is not None:
            return self._custom_client
        api_key = self._get_api_key()
        if not api_key:
            raise ValueError("Anthropic API key is missing. Configure in AI Providers settings.")
        base_url = self.config.endpoint_url or "https://api.anthropic.com"
        return anthropic.AsyncAnthropic(
            api_key=api_key,
            base_url=base_url,
            timeout=self.config.timeout_seconds,
            max_retries=0,
        )

    async def list_models(self) -> list[ModelInfo]:
        api_key = self._get_api_key()
        if not api_key:
            return list(KNOWN_CLAUDE_MODELS)
        try:
            client = self._client()
            resp = await client.models.list()
            fetched_ids = {m.id for m in resp.data}
            results = []
            for known in KNOWN_CLAUDE_MODELS:
                if known.id in fetched_ids:
                    results.append(known)
            if not results:
                for m in resp.data:
                    results.append(
                        ModelInfo(
                            id=m.id,
                            name=getattr(m, "display_name", m.id),
                            provider_type=ProviderType.CLAUDE,
                            capabilities=[ModelCapability.TEXT, ModelCapability.VISION, ModelCapability.STREAMING],
                        )
                    )
            return results or list(KNOWN_CLAUDE_MODELS)
        except Exception as e:
            logger.debug("Could not query dynamic Claude models: %s", e)
            return list(KNOWN_CLAUDE_MODELS)

    async def test_connection(self) -> ConnectionResult:
        api_key = self._get_api_key()
        if not api_key:
            return ConnectionResult(
                success=False,
                status="not_configured",
                message="Anthropic API key is not configured.",
            )
        started = time.monotonic()
        try:
            client = self._client()
            # Non-billable models listing test
            await client.models.list(limit=5)
            latency = (time.monotonic() - started) * 1000
            return ConnectionResult(
                success=True,
                status="connected",
                message="Anthropic Claude API connected and verified.",
                latency_ms=latency,
            )
        except anthropic.AuthenticationError as e:
            return ConnectionResult(
                success=False,
                status="invalid_api_key",
                message=f"Invalid Anthropic API key: {e.message}",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except anthropic.RateLimitError as e:
            return ConnectionResult(
                success=False,
                status="rate_limited",
                message=f"Anthropic rate limit or credit exhaustion: {e.message}",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except anthropic.APIConnectionError as e:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"Network error connecting to Anthropic: {e}",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except anthropic.APITimeoutError:
            return ConnectionResult(
                success=False,
                status="timeout",
                message="Anthropic connection test timed out.",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except Exception as e:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"Anthropic error: {e}",
                latency_ms=(time.monotonic() - started) * 1000,
            )

    def report_capabilities(self, model: str | None = None) -> list[ModelCapability]:
        return [
            ModelCapability.TEXT,
            ModelCapability.VISION,
            ModelCapability.STREAMING,
            ModelCapability.TOOL_CALLING,
            ModelCapability.REASONING,
        ]

    async def generate(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        client = self._client()
        target_model = model or self.config.default_model or "claude-3-5-haiku-20241022"
        started = time.monotonic()

        system_prompt = ""
        claude_messages = []

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                system_prompt = content
                continue

            if role == "user" and images:
                content_blocks: list[dict[str, Any]] = [{"type": "text", "text": content}]
                for img_b64 in images:
                    content_blocks.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": img_b64,
                        },
                    })
                claude_messages.append({"role": "user", "content": content_blocks})
            else:
                claude_messages.append({"role": role, "content": content})

        create_kwargs: dict[str, Any] = {
            "model": target_model,
            "messages": claude_messages,
            "max_tokens": kwargs.get("max_tokens", 1024),
        }
        if system_prompt:
            create_kwargs["system"] = system_prompt
        if "temperature" in kwargs:
            create_kwargs["temperature"] = kwargs["temperature"]
        if tools:
            create_kwargs["tools"] = tools

        try:
            resp = await client.messages.create(**create_kwargs)
            latency = time.monotonic() - started

            text = ""
            for block in resp.content:
                if block.type == "text":
                    text += block.text

            in_toks = resp.usage.input_tokens
            out_toks = resp.usage.output_tokens
            cost = estimate_cost(target_model, in_toks, out_toks)

            return ProviderResponse(
                text=text.strip(),
                model=target_model,
                provider="claude",
                source="cloud",
                usage=TokenUsage(
                    input_tokens=in_toks,
                    output_tokens=out_toks,
                    total_tokens=in_toks + out_toks,
                ),
                latency_seconds=round(latency, 3),
                cost_estimate_usd=cost,
                finish_reason=resp.stop_reason or "stop",
                raw_data=resp.model_dump() if hasattr(resp, "model_dump") else {},
            )
        except anthropic.AuthenticationError as e:
            raise RuntimeError(f"Anthropic Authentication Failed: {e.message}") from e
        except anthropic.RateLimitError as e:
            raise RuntimeError(f"Anthropic Rate Limit / Balance Error: {e.message}") from e
        except Exception as e:
            raise RuntimeError(f"Anthropic generation failed: {e}") from e

    async def stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        client = self._client()
        target_model = model or self.config.default_model or "claude-3-5-haiku-20241022"

        system_prompt = ""
        claude_messages = []
        for msg in messages:
            if msg.get("role") == "system":
                system_prompt = msg.get("content", "")
            else:
                claude_messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})

        stream_kwargs: dict[str, Any] = {
            "model": target_model,
            "messages": claude_messages,
            "max_tokens": kwargs.get("max_tokens", 1024),
        }
        if system_prompt:
            stream_kwargs["system"] = system_prompt

        async with client.messages.stream(**stream_kwargs) as stream:
            async for text in stream.text_stream:
                yield text
