"""AI Provider Registry for ADIX.

Instantiates, caches, registers, and discovers all local and cloud AI providers.
"""

from __future__ import annotations

import logging
import threading
from typing import Any

from .provider_interface import AIProvider, ProviderConfig, ProviderType
from .provider_settings import ProviderSettingsManager, get_settings_manager
from .secure_credentials import SecureCredentialStore
from .providers import (
    ClaudeProvider,
    CustomProvider,
    DeepSeekProvider,
    GeminiProvider,
    OllamaProvider,
    OpenAIProvider,
)

logger = logging.getLogger("adix.ai.provider_registry")


def create_provider_instance(config_dict: dict[str, Any], credential_store: SecureCredentialStore | None = None) -> AIProvider:
    """Instantiate appropriate provider based on provider_type."""
    cfg = ProviderConfig(
        id=config_dict.get("id", "custom"),
        name=config_dict.get("name", "Custom Provider"),
        provider_type=ProviderType(config_dict.get("provider_type", "custom")),
        enabled=bool(config_dict.get("enabled", True)),
        endpoint_url=config_dict.get("endpoint_url", ""),
        api_key_masked=config_dict.get("api_key_masked", ""),
        default_model=config_dict.get("default_model", ""),
        supported_capabilities=config_dict.get("supported_capabilities", ["text"]),
        custom_headers=config_dict.get("custom_headers", {}),
        timeout_seconds=float(config_dict.get("timeout_seconds", 30.0)),
    )

    p_type = cfg.provider_type
    if p_type == ProviderType.OLLAMA:
        return OllamaProvider(cfg)
    elif p_type == ProviderType.OPENAI:
        return OpenAIProvider(cfg, credential_store=credential_store)
    elif p_type == ProviderType.GEMINI:
        return GeminiProvider(cfg, credential_store=credential_store)
    elif p_type == ProviderType.CLAUDE:
        return ClaudeProvider(cfg, credential_store=credential_store)
    elif p_type == ProviderType.DEEPSEEK:
        return DeepSeekProvider(cfg, credential_store=credential_store)
    else:
        return CustomProvider(cfg, credential_store=credential_store)


class ProviderRegistry:
    """Central registry maintaining active AI provider instances with thread safety."""

    def __init__(self, *, settings: ProviderSettingsManager | None = None, credential_store: SecureCredentialStore | None = None):
        self._lock = threading.RLock()
        self.settings = settings or get_settings_manager()
        self.credential_store = credential_store or self.settings.credential_store
        self._providers: dict[str, AIProvider] = {}
        self.reload()

    def reload(self) -> None:
        """Reload all providers from current settings atomically."""
        configs = self.settings.get_providers_config()
        new_registry: dict[str, AIProvider] = {}
        for c in configs:
            try:
                pid = c.get("id")
                if pid:
                    new_registry[pid] = create_provider_instance(c, self.credential_store)
            except Exception as e:
                logger.error("Failed to initialize provider %s: %s", c.get("id"), e)
        with self._lock:
            self._providers = new_registry
        logger.info("Provider registry reloaded: %d providers loaded.", len(self._providers))

    def get_provider(self, provider_id: str) -> AIProvider | None:
        """Get provider by identifier."""
        with self._lock:
            return self._providers.get(provider_id)

    def list_providers(self) -> list[AIProvider]:
        """List all registered providers."""
        with self._lock:
            return list(self._providers.values())

    def register_provider(self, provider: AIProvider) -> None:
        """Register a custom or test provider instance."""
        with self._lock:
            self._providers[provider.provider_id] = provider


_registry_instance: ProviderRegistry | None = None


def get_provider_registry() -> ProviderRegistry:
    global _registry_instance
    if _registry_instance is None:
        _registry_instance = ProviderRegistry()
    return _registry_instance
