"""ADIX Hybrid AI Engine (Inspired by FreeLLMAPI)

Allows optional routing to high-speed free-tier cloud endpoints (FreeLLMAPI proxy,
Groq, Cerebras, or Google Gemini Free Tier) when online, with transparent,
rock-solid fallback to local Ollama on the RTX 4060 when offline.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class HybridAIProvider:
    """Manages optional free-tier cloud LLM routing with deterministic local fallback."""

    def __init__(
        self,
        enabled: bool = False,
        endpoint_url: str = "http://127.0.0.1:3001/v1",
        api_key: str = "",
        model_name: str = "llama-3.3-70b-versatile",
        timeout_seconds: float = 8.0,
    ):
        self.enabled = enabled
        self.endpoint_url = endpoint_url.rstrip("/")
        self.api_key = api_key
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds

    def to_dict(self) -> dict[str, Any]:
        """Return safe configuration dict with masked key."""
        return {
            "enabled": self.enabled,
            "endpoint_url": self.endpoint_url,
            "model_name": self.model_name,
            "has_key": bool(self.api_key.strip()),
            "timeout_seconds": self.timeout_seconds,
        }

    async def check_connectivity(self) -> dict[str, Any]:
        """Check if endpoint is reachable and responsive."""
        if not self.enabled:
            return {
                "active": False,
                "reachable": False,
                "message": "Hybrid mode is disabled. Running on 100% local Ollama inference.",
            }

        try:
            headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
            async with httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
                resp = await client.get(f"{self.endpoint_url}/models", headers=headers)
                if resp.status_code in (200, 401, 403):
                    return {
                        "active": True,
                        "reachable": True,
                        "status_code": resp.status_code,
                        "message": "Hybrid endpoint reachable.",
                    }
        except Exception as e:
            logger.debug("Hybrid endpoint unreachable: %s", e)

        return {
            "active": True,
            "reachable": False,
            "message": "Hybrid online endpoint unreachable. Local Ollama will handle all requests.",
        }

    async def generate(
        self,
        messages: list[dict[str, str]],
        local_fallback_handler: Any,
    ) -> dict[str, Any]:
        """Attempt cloud free-tier generation if online; seamlessly fall back to local Ollama on error."""
        if self.enabled:
            try:
                headers = {"Content-Type": "application/json"}
                if self.api_key:
                    headers["Authorization"] = f"Bearer {self.api_key}"

                payload = {
                    "model": self.model_name,
                    "messages": messages,
                    "temperature": 0.7,
                    "max_tokens": 1024,
                }

                async with httpx.AsyncClient(timeout=self.timeout_seconds, trust_env=False) as client:
                    resp = await client.post(
                        f"{self.endpoint_url}/chat/completions",
                        json=payload,
                        headers=headers,
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        choices = data.get("choices", [])
                        if choices and "message" in choices[0]:
                            content = choices[0]["message"].get("content", "").strip()
                            if content:
                                return {
                                    "response": content,
                                    "source": "hybrid_cloud",
                                    "model": self.model_name,
                                    "provider": "freellmapi_compatible",
                                }
            except (httpx.RequestError, httpx.HTTPStatusError, asyncio.TimeoutError) as err:
                logger.info("Hybrid request failed or timed out (%s). Falling back to local Ollama.", err)
            except Exception as e:
                logger.warning("Unexpected hybrid error: %s. Using local fallback.", e)

        # Rock-solid local fallback
        local_result = await local_fallback_handler(messages)
        if isinstance(local_result, dict):
            local_result.setdefault("source", "local_ollama")
            return local_result
        return {"response": str(local_result), "source": "local_ollama"}
