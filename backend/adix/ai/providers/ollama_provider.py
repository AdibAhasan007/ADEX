"""Local Ollama Provider for ADIX.

Preserves the existing rock-solid local model execution on RTX 4060.
Zero external API key requirement, offline-safe, and local-first.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, AsyncIterator

import httpx

from ..config import MODEL as DEFAULT_MODEL, OLLAMA_URL
from ..endpoints import is_loopback_url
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

logger = logging.getLogger("adix.ai.providers.ollama")


class OllamaProvider(AIProvider):
    """Local Ollama implementation."""

    def __init__(self, config: ProviderConfig, transport: httpx.AsyncBaseTransport | None = None):
        super().__init__(config)
        self.endpoint_url = config.endpoint_url or OLLAMA_URL
        if not is_loopback_url(self.endpoint_url):
            raise ValueError("Local Ollama requires a loopback HTTP(S) endpoint.")
        self.transport = transport
        self._generation_lock = asyncio.Lock()

    def _client(self, timeout: float = 10.0) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.endpoint_url,
            transport=self.transport,
            timeout=timeout,
            trust_env=False,
            follow_redirects=False,
        )

    async def list_models(self) -> list[ModelInfo]:
        """Fetch models installed locally in Ollama."""
        models: list[ModelInfo] = []
        try:
            async with self._client(timeout=4.0) as client:
                res = await client.get("/api/tags")
                if res.status_code == 200:
                    raw_models = res.json().get("models", [])
                    for m in raw_models:
                        name = m.get("name", "")
                        caps = [ModelCapability.TEXT, ModelCapability.STREAMING]
                        # Models known to support vision
                        if any(v in name.lower() for v in ["vision", "llava", "moondream", "qwen2-vl", "qwen2.5-vl", "llama3.2-vision"]):
                            caps.append(ModelCapability.VISION)
                        models.append(
                            ModelInfo(
                                id=name,
                                name=name,
                                provider_type=ProviderType.OLLAMA,
                                capabilities=caps,
                                context_window=4096,
                                is_local=True,
                                description=f"Local weights ({m.get('size', 0) // (1024*1024)} MB)",
                            )
                        )
        except Exception as e:
            logger.debug("Failed to list Ollama models: %s", e)

        if not models:
            # Fallback default model info
            models.append(
                ModelInfo(
                    id=DEFAULT_MODEL,
                    name=DEFAULT_MODEL,
                    provider_type=ProviderType.OLLAMA,
                    capabilities=[ModelCapability.TEXT, ModelCapability.STREAMING],
                    context_window=4096,
                    is_local=True,
                    description="Default local model",
                )
            )
        return models

    async def test_connection(self) -> ConnectionResult:
        """Validate local Ollama availability."""
        started = time.monotonic()
        try:
            async with self._client(timeout=3.0) as client:
                v_res = await client.get("/api/version")
                if v_res.status_code != 200:
                    return ConnectionResult(
                        success=False,
                        status="network_error",
                        message=f"Local Ollama responded with HTTP {v_res.status_code}",
                        latency_ms=(time.monotonic() - started) * 1000,
                    )
                version_data = v_res.json()
                tags_res = await client.get("/api/tags")
                models = tags_res.json().get("models", []) if tags_res.status_code == 200 else []

                return ConnectionResult(
                    success=True,
                    status="connected",
                    message=f"Connected to local Ollama v{version_data.get('version', 'unknown')} ({len(models)} models available)",
                    latency_ms=(time.monotonic() - started) * 1000,
                    details={"version": version_data.get("version"), "models_count": len(models)},
                )
        except httpx.ConnectError:
            return ConnectionResult(
                success=False,
                status="network_error",
                message="Local Ollama service is not running or unreachable at " + self.endpoint_url,
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except httpx.TimeoutException:
            return ConnectionResult(
                success=False,
                status="timeout",
                message="Local Ollama request timed out.",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except Exception as e:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"Ollama connection check failed: {e}",
                latency_ms=(time.monotonic() - started) * 1000,
            )

    def report_capabilities(self, model: str | None = None) -> list[ModelCapability]:
        caps = [ModelCapability.TEXT, ModelCapability.STREAMING]
        m = (model or self.config.default_model or DEFAULT_MODEL).lower()
        if any(v in m for v in ["vision", "llava", "moondream", "vl"]):
            caps.append(ModelCapability.VISION)
        return caps

    async def generate(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        target_model = model or self.config.default_model or DEFAULT_MODEL
        started = time.monotonic()

        # Format messages, attaching images if present
        formatted_messages = []
        for m in messages:
            msg_copy = dict(m)
            if images and msg_copy.get("role") == "user" and "images" not in msg_copy:
                msg_copy["images"] = images
            formatted_messages.append(msg_copy)

        async with self._generation_lock:
            try:
                timeout = httpx.Timeout(self.config.timeout_seconds, connect=4.0)
                async with self._client(timeout=timeout) as client:
                    payload: dict[str, Any] = {
                        "model": target_model,
                        "messages": formatted_messages,
                        "stream": False,
                        "think": False,
                        "keep_alive": "2m",
                        "options": {
                            "num_ctx": kwargs.get("num_ctx", 4096),
                            "num_predict": kwargs.get("max_tokens", 512),
                            "temperature": kwargs.get("temperature", 0.2),
                        },
                    }
                    if tools:
                        payload["tools"] = tools

                    resp = await client.post("/api/chat", json=payload)
                    resp.raise_for_status()
                    data = resp.json()

                text = data.get("message", {}).get("content", "").strip()
                eval_count = data.get("eval_count", 0) or 0
                prompt_eval_count = data.get("prompt_eval_count", 0) or 0

                latency = time.monotonic() - started
                return ProviderResponse(
                    text=text,
                    model=target_model,
                    provider="ollama",
                    source="local",
                    usage=TokenUsage(
                        input_tokens=prompt_eval_count,
                        output_tokens=eval_count,
                        total_tokens=prompt_eval_count + eval_count,
                    ),
                    latency_seconds=round(latency, 3),
                    cost_estimate_usd=0.0,  # 100% free local inference
                    finish_reason=data.get("done_reason", "stop"),
                    raw_data=data,
                )
            except httpx.TimeoutException as e:
                raise RuntimeError(f"Local Ollama generation timed out after {self.config.timeout_seconds}s.") from e
            except httpx.HTTPStatusError as e:
                raise RuntimeError(f"Local Ollama returned HTTP error {e.response.status_code}") from e
            except Exception as e:
                raise RuntimeError(f"Local Ollama inference failed: {e}") from e

    async def stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        target_model = model or self.config.default_model or DEFAULT_MODEL
        timeout = httpx.Timeout(self.config.timeout_seconds, connect=4.0)
        async with self._client(timeout=timeout) as client:
            async with client.stream(
                "POST",
                "/api/chat",
                json={
                    "model": target_model,
                    "messages": messages,
                    "stream": True,
                    "think": False,
                    "options": {
                        "num_ctx": kwargs.get("num_ctx", 4096),
                        "num_predict": kwargs.get("max_tokens", 512),
                        "temperature": kwargs.get("temperature", 0.2),
                    },
                },
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError as err:
                        raise RuntimeError("Local Ollama returned malformed streaming data.") from err
                    if chunk.get("error"):
                        raise RuntimeError(f"Local Ollama stream failed: {chunk['error']}")
                    content = chunk.get("message", {}).get("content", "")
                    if content:
                        yield content
