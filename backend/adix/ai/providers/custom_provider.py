"""Custom API Provider for ADIX (OpenAI-Compatible & Custom Endpoints).

Features:
- Configurable base URL, authentication headers, custom model identifiers, and capabilities
- Strict SSRF protection: remote endpoints REQUIRE HTTPS; loopback HTTP permitted for local development
- Blocks private IPv4/IPv6 ranges (10.x, 172.16.x, 192.168.x, 169.254.x cloud metadata)
- Streaming and non-billable connection validation
"""

from __future__ import annotations

import ipaddress
import json
import logging
import socket
import time
from typing import Any, AsyncIterator
from urllib.parse import urlparse

import httpx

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
from ..secure_credentials import SecureCredentialStore
from ..usage_tracker import estimate_cost

logger = logging.getLogger("adix.ai.providers.custom")


def validate_url_security(url_str: str) -> tuple[bool, str]:
    """Validate endpoint URL against SSRF and private network attacks."""
    if not url_str or not isinstance(url_str, str):
        return False, "Endpoint URL cannot be empty."

    try:
        parsed = urlparse(url_str)
        scheme = parsed.scheme.lower()
        hostname = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError:
        return False, "Endpoint URL is malformed."

    if not hostname or parsed.username or parsed.password or parsed.fragment:
        return False, "Endpoint requires a hostname without embedded credentials or fragments."

    if scheme not in ("http", "https"):
        return False, f"Invalid URL scheme '{scheme}'. Only HTTP and HTTPS are supported."

    # Loopback checks
    try:
        is_loopback = hostname == "localhost" or ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        is_loopback = hostname == "localhost"

    if scheme == "http" and not is_loopback:
        return False, "Remote custom endpoints must use HTTPS. Insecure HTTP is only permitted on local loopback (127.0.0.1/localhost)."

    # Resolve hostname to check for private network ranges
    try:
        addr_info = socket.getaddrinfo(hostname, port or (443 if scheme == "https" else 80), proto=socket.IPPROTO_TCP)
        for _, _, _, _, sockaddr in addr_info:
            ip_str = sockaddr[0]
            ip_obj = ipaddress.ip_address(ip_str)

            if is_loopback:
                if not ip_obj.is_loopback:
                    return False, "Loopback hostname resolved to a non-loopback address."
                continue

            if ip_obj.is_private:
                return False, f"Access to private network address ({ip_str}) is prohibited for remote custom endpoints."
            if ip_obj.is_link_local:
                return False, f"Access to link-local address ({ip_str}) is prohibited."
            if ip_obj.is_reserved:
                return False, f"Access to reserved address ({ip_str}) is prohibited."
            if not ip_obj.is_global or ip_obj.is_multicast or ip_obj.is_unspecified:
                return False, "Remote endpoints must resolve to a public unicast address."
            if str(ip_obj).startswith("169.254."):
                return False, "Access to cloud instance metadata service (169.254.x.x) is prohibited."
    except socket.gaierror:
        return False, "Endpoint hostname could not be resolved."

    return True, "URL is safe."


class CustomProvider(AIProvider):
    """Custom OpenAI-compatible provider with SSRF protection."""

    def __init__(self, config: ProviderConfig, transport: httpx.AsyncBaseTransport | None = None, *, credential_store: SecureCredentialStore | None = None):
        super().__init__(config, credential_store=credential_store)
        self.transport = transport

    @property
    def is_local(self) -> bool:
        return is_loopback_url(self.config.endpoint_url)

    def _get_api_key(self) -> str:
        key = self.credential_store.get_credential(self.config.id)
        return key or ""

    def validate_configuration(self) -> tuple[bool, str]:
        valid_parent, msg = super().validate_configuration()
        if not valid_parent:
            return False, msg

        is_safe, ssrf_msg = validate_url_security(self.config.endpoint_url)
        if not is_safe:
            return False, ssrf_msg

        return True, "Configuration valid."

    def _get_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        api_key = self._get_api_key()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        # Non-sensitive custom headers
        for k, v in self.config.custom_headers.items():
            if not k.lower().endswith(("key", "token", "secret", "auth")):
                headers[k] = v
        return headers

    def _client(self, timeout: float = 30.0) -> httpx.AsyncClient:
        is_safe, msg = validate_url_security(self.config.endpoint_url)
        if not is_safe:
            raise PermissionError(f"Security policy blocked request: {msg}")

        return httpx.AsyncClient(
            base_url=self.config.endpoint_url.rstrip("/"),
            transport=self.transport,
            timeout=timeout,
            trust_env=False,
            follow_redirects=False,
        )

    async def list_models(self) -> list[ModelInfo]:
        headers = self._get_headers()
        try:
            async with self._client(timeout=5.0) as client:
                res = await client.get("/models", headers=headers)
                if res.status_code == 200:
                    data = res.json().get("data", [])
                    models = []
                    for m in data:
                        m_id = m.get("id", "")
                        caps = [ModelCapability(c) for c in self.config.supported_capabilities if c in [x.value for x in ModelCapability]] or [ModelCapability.TEXT]
                        models.append(
                            ModelInfo(
                                id=m_id,
                                name=m_id,
                                provider_type=ProviderType.CUSTOM,
                                capabilities=caps,
                            )
                        )
                    if models:
                        return models
        except Exception as e:
            logger.debug("Custom provider dynamic model listing failed: %s", e)

        default_mod = self.config.default_model or "custom-model"
        caps = [ModelCapability(c) for c in self.config.supported_capabilities if c in [x.value for x in ModelCapability]] or [ModelCapability.TEXT]
        return [
            ModelInfo(
                id=default_mod,
                name=f"{self.config.name} ({default_mod})",
                provider_type=ProviderType.CUSTOM,
                capabilities=caps,
                is_local=self.is_local,
            )
        ]

    async def test_connection(self) -> ConnectionResult:
        is_safe, msg = validate_url_security(self.config.endpoint_url)
        if not is_safe:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"SSRF / Security check failed: {msg}",
            )

        started = time.monotonic()
        try:
            headers = self._get_headers()
            async with self._client(timeout=5.0) as client:
                res = await client.get("/models", headers=headers)
                latency = (time.monotonic() - started) * 1000
                if res.status_code == 200:
                    return ConnectionResult(
                        success=True,
                        status="connected",
                        message=f"Custom endpoint '{self.config.name}' verified successfully.",
                        latency_ms=latency,
                    )
                elif res.status_code in (401, 403):
                    return ConnectionResult(
                        success=False,
                        status="invalid_api_key",
                        message="Invalid credentials on custom endpoint.",
                        latency_ms=latency,
                    )
                elif res.status_code == 429:
                    return ConnectionResult(
                        success=False,
                        status="rate_limited",
                        message="Custom endpoint rate limit reached.",
                        latency_ms=latency,
                    )
                else:
                    return ConnectionResult(
                        success=False,
                        status="network_error",
                        message=f"Custom endpoint returned HTTP {res.status_code}",
                        latency_ms=latency,
                    )
        except httpx.ConnectError:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"Could not connect to {self.config.endpoint_url}",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except httpx.TimeoutException:
            return ConnectionResult(
                success=False,
                status="timeout",
                message="Custom endpoint connection timed out.",
                latency_ms=(time.monotonic() - started) * 1000,
            )
        except Exception as e:
            return ConnectionResult(
                success=False,
                status="network_error",
                message=f"Custom endpoint error: {e}",
                latency_ms=(time.monotonic() - started) * 1000,
            )

    def report_capabilities(self, model: str | None = None) -> list[ModelCapability]:
        caps = [ModelCapability(c) for c in self.config.supported_capabilities if c in [x.value for x in ModelCapability]]
        return caps or [ModelCapability.TEXT, ModelCapability.STREAMING]

    async def generate(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        target_model = model or self.config.default_model or "default"
        started = time.monotonic()
        headers = self._get_headers()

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
                raise RuntimeError(f"Custom Provider error ({res.status_code}): {res.text}")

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
            in_toks = usage.get("prompt_tokens", 0)
            out_toks = usage.get("completion_tokens", 0)
            cost = estimate_cost(target_model, in_toks, out_toks)

            return ProviderResponse(
                text=text,
                model=target_model,
                provider=self.config.id,
                source="local" if self.is_local else "cloud",
                usage=TokenUsage(
                    input_tokens=in_toks,
                    output_tokens=out_toks,
                    total_tokens=in_toks + out_toks,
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
        target_model = model or self.config.default_model or "default"
        headers = self._get_headers()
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
