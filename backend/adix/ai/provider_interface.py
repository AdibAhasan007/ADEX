"""Universal AI Provider Interface for ADIX.

Defines the core abstractions, provider types, capabilities, data models,
and base provider contract for local and cloud models.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, AsyncIterator

from .secure_credentials import SecureCredentialStore, get_credential_store


class ProviderType(str, Enum):
    OLLAMA = "ollama"
    OPENAI = "openai"
    GEMINI = "gemini"
    CLAUDE = "claude"
    DEEPSEEK = "deepseek"
    CUSTOM = "custom"


class ModelCapability(str, Enum):
    TEXT = "text"
    VISION = "vision"
    TOOL_CALLING = "tool_calling"
    STREAMING = "streaming"
    REASONING = "reasoning"
    AUDIO = "audio"


class OperationMode(str, Enum):
    LOCAL_ONLY = "local_only"
    CLOUD_ONLY = "cloud_only"
    HYBRID = "hybrid"


@dataclass
class ModelInfo:
    id: str
    name: str
    provider_type: ProviderType
    capabilities: list[ModelCapability] = field(default_factory=lambda: [ModelCapability.TEXT])
    context_window: int = 4096
    is_local: bool = False
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "provider_type": self.provider_type.value if isinstance(self.provider_type, ProviderType) else self.provider_type,
            "capabilities": [c.value if isinstance(c, ModelCapability) else c for c in self.capabilities],
            "context_window": self.context_window,
            "is_local": self.is_local,
            "description": self.description,
        }


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0

    def to_dict(self) -> dict[str, int]:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens or (self.input_tokens + self.output_tokens),
        }


@dataclass
class ProviderResponse:
    text: str
    model: str
    provider: str
    source: str = "local"  # "local" or "cloud"
    usage: TokenUsage = field(default_factory=TokenUsage)
    latency_seconds: float = 0.0
    cost_estimate_usd: float = 0.0
    finish_reason: str = "stop"
    raw_data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "model": self.model,
            "provider": self.provider,
            "source": self.source,
            "usage": self.usage.to_dict() if self.usage else None,
            "latency_seconds": self.latency_seconds,
            "cost_estimate_usd": self.cost_estimate_usd,
            "finish_reason": self.finish_reason,
        }


@dataclass
class ConnectionResult:
    success: bool
    status: str  # "connected", "invalid_api_key", "insufficient_credits", "rate_limited", "model_unavailable", "network_error", "timeout", "unsupported_capability", "not_configured"
    message: str
    latency_ms: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "status": self.status,
            "message": self.message,
            "latency_ms": round(self.latency_ms, 2),
            "details": self.details,
        }


@dataclass
class ProviderConfig:
    id: str
    name: str
    provider_type: ProviderType
    enabled: bool = True
    endpoint_url: str = ""
    api_key_masked: str = ""
    default_model: str = ""
    supported_capabilities: list[str] = field(default_factory=lambda: ["text"])
    custom_headers: dict[str, str] = field(default_factory=dict)
    timeout_seconds: float = 30.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "provider_type": self.provider_type.value if isinstance(self.provider_type, ProviderType) else self.provider_type,
            "enabled": self.enabled,
            "endpoint_url": self.endpoint_url,
            "api_key_masked": self.api_key_masked,
            "has_key": bool(self.api_key_masked),
            "default_model": self.default_model,
            "supported_capabilities": self.supported_capabilities,
            "custom_headers": {k: v for k, v in self.custom_headers.items() if not k.lower().endswith(("key", "token", "secret", "auth"))},
            "timeout_seconds": self.timeout_seconds,
        }


class AIProvider(ABC):
    """Abstract Base Class for all ADIX AI Providers."""

    def __init__(self, config: ProviderConfig, *, credential_store: SecureCredentialStore | None = None):
        self.config = config
        self._credential_store = credential_store

    @property
    def credential_store(self) -> SecureCredentialStore:
        return self._credential_store or get_credential_store()

    @property
    def provider_id(self) -> str:
        return self.config.id

    @property
    def provider_type(self) -> ProviderType:
        return self.config.provider_type

    @property
    def is_local(self) -> bool:
        return self.config.provider_type == ProviderType.OLLAMA

    @abstractmethod
    async def generate(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
        **kwargs: Any,
    ) -> ProviderResponse:
        """Generate a response synchronously from the model."""
        pass

    @abstractmethod
    async def stream(
        self,
        messages: list[dict[str, Any]],
        model: str | None = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        """Stream response chunks asynchronously from the model."""
        pass

    @abstractmethod
    async def list_models(self) -> list[ModelInfo]:
        """List available models from the provider or its catalogue."""
        pass

    @abstractmethod
    async def test_connection(self) -> ConnectionResult:
        """Validate network connectivity, authentication, and endpoint availability."""
        pass

    @abstractmethod
    def report_capabilities(self, model: str | None = None) -> list[ModelCapability]:
        """Report capabilities supported by the specified model."""
        pass

    def validate_configuration(self) -> tuple[bool, str]:
        """Validate configuration settings without making network requests."""
        if not self.config.enabled:
            return False, "Provider is disabled."
        return True, "Configuration valid."
