"""AI Provider Settings Manager for ADIX.

Manages persistent configuration for AI operation modes (Local Only, Cloud Only, Hybrid),
task-specific model routing, enabled providers, and cloud access safeguards.
"""

from __future__ import annotations

import json
import logging
import math
import threading
from copy import deepcopy
from pathlib import Path
from typing import Any

from .config import MODEL as DEFAULT_LOCAL_MODEL, data_root
from .provider_interface import OperationMode
from .secure_credentials import CREDENTIALS_FILE, SecureCredentialStore, get_credential_store
from .persistence import atomic_write

logger = logging.getLogger("adix.ai.provider_settings")

SETTINGS_FILE = "ai_provider_settings.json"

DEFAULT_TASK_ROUTING = {
    "general_chat": {"provider": "ollama", "model": DEFAULT_LOCAL_MODEL},
    "coding": {"provider": "ollama", "model": DEFAULT_LOCAL_MODEL},
    "vision": {"provider": "ollama", "model": DEFAULT_LOCAL_MODEL},
    "reasoning": {"provider": "ollama", "model": DEFAULT_LOCAL_MODEL},
    "skills": {"provider": "ollama", "model": DEFAULT_LOCAL_MODEL},
    "speech_recognition": {"provider": "gemini", "model": "gemini-3.5-flash-lite"},
    "speech_synthesis": {"provider": "gemini", "model": "gemini-3.8-flash-lite-tts"},
}

DEFAULT_PROVIDERS: list[dict[str, Any]] = [
    {
        "id": "ollama",
        "name": "Local Ollama (RTX 4060)",
        "provider_type": "ollama",
        "enabled": True,
        "endpoint_url": "http://127.0.0.1:11434",
        "default_model": DEFAULT_LOCAL_MODEL,
        "supported_capabilities": ["text", "vision", "streaming"],
        "timeout_seconds": 60.0,
    },
    {
        "id": "openai",
        "name": "OpenAI",
        "provider_type": "openai",
        "enabled": False,
        "endpoint_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "supported_capabilities": ["text", "vision", "streaming", "tool_calling", "reasoning"],
        "timeout_seconds": 30.0,
    },
    {
        "id": "gemini",
        "name": "Google Gemini",
        "provider_type": "gemini",
        "enabled": False,
        "endpoint_url": "https://generativelanguage.googleapis.com/v1beta",
        "default_model": "gemini-flash-lite-latest",
        "supported_capabilities": ["text", "vision", "streaming", "tool_calling", "audio"],
        "timeout_seconds": 30.0,
    },
    {
        "id": "claude",
        "name": "Anthropic Claude",
        "provider_type": "claude",
        "enabled": False,
        "endpoint_url": "https://api.anthropic.com/v1",
        "default_model": "claude-3-5-haiku-20241022",
        "supported_capabilities": ["text", "vision", "streaming", "tool_calling"],
        "timeout_seconds": 30.0,
    },
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "provider_type": "deepseek",
        "enabled": False,
        "endpoint_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "supported_capabilities": ["text", "streaming", "reasoning"],
        "timeout_seconds": 30.0,
    },
]


class ProviderSettingsManager:
    """Manages AI provider configuration and task routing persistence."""

    def __init__(self, storage_path: Path | None = None, *, credential_store: SecureCredentialStore | None = None):
        self.storage_path = storage_path or (data_root() / SETTINGS_FILE)
        self.credential_store = credential_store or (SecureCredentialStore(self.storage_path.parent / CREDENTIALS_FILE) if storage_path is not None else None)
        self._lock = threading.RLock()
        self._data = self._load()

    def _default_settings(self) -> dict[str, Any]:
        return {
            "mode": OperationMode.LOCAL_ONLY.value,
            "default_provider": "ollama",
            "default_model": DEFAULT_LOCAL_MODEL,
            "cloud_enabled": False,  # Strict default: cloud is disabled
            "allow_cloud_fallback": False,  # Strict default: explicit permission required
            "routing": {},
            "providers": deepcopy(DEFAULT_PROVIDERS),
            "daily_budget_usd": 5.0,
            "daily_token_limit": 500000,
        }

    def _load(self) -> dict[str, Any]:
        if not self.storage_path.exists():
            return self._default_settings()
        try:
            raw = self.storage_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            base = self._default_settings()
            # Deep merge
            base.update(data)
            # Ensure default providers are present
            known_ids = {p["id"] for p in base["providers"]}
            for def_p in DEFAULT_PROVIDERS:
                if def_p["id"] not in known_ids:
                    base["providers"].append(deepcopy(def_p))
            normalized = self._normalize_local_mode(base)
            if normalized != base:
                try:
                    atomic_write(self.storage_path, json.dumps(normalized, indent=2).encode("utf-8"))
                except Exception as exc:
                    logger.warning("Failed to persist normalized local AI settings: %s", exc)
            base = normalized
            return base
        except Exception as e:
            logger.warning("Failed to load provider settings: %s", e)
            return self._default_settings()

    @staticmethod
    def _normalize_local_mode(data: dict[str, Any]) -> dict[str, Any]:
        """Keep Local Only settings on an actually usable, cloud-free route."""
        if data.get("mode") != OperationMode.LOCAL_ONLY.value:
            return data

        normalized = deepcopy(data)
        if "_pre_local_routing" not in normalized:
            normalized["_pre_local_routing"] = deepcopy(normalized.get("routing") or {})
        providers = normalized.setdefault("providers", [])
        ollama = next((provider for provider in providers if provider.get("id") == "ollama"), None)
        if ollama is None:
            ollama = deepcopy(next(provider for provider in DEFAULT_PROVIDERS if provider["id"] == "ollama"))
            providers.append(ollama)

        local_model = ollama.get("default_model") or DEFAULT_LOCAL_MODEL
        if data.get("default_provider") == "ollama" and data.get("default_model"):
            local_model = data["default_model"]

        ollama["enabled"] = True
        normalized["default_provider"] = "ollama"
        normalized["default_model"] = local_model
        normalized["cloud_enabled"] = False
        normalized["allow_cloud_fallback"] = False

        routing = dict(normalized.get("routing") or {})
        for task in DEFAULT_TASK_ROUTING:
            if task not in ("speech_recognition", "speech_synthesis"):
                routing[task] = {"provider": "ollama", "model": local_model}
        normalized["routing"] = routing
        return normalized

    def _save(self) -> None:
        try:
            atomic_write(self.storage_path, json.dumps(self._data, indent=2).encode("utf-8"))
        except Exception as e:
            logger.error("Failed to save provider settings: %s", e)
            raise

    @property
    def mode(self) -> OperationMode:
        val = self._data.get("mode", OperationMode.LOCAL_ONLY.value)
        try:
            return OperationMode(val)
        except ValueError:
            return OperationMode.LOCAL_ONLY

    @mode.setter
    def mode(self, new_mode: OperationMode | str) -> None:
        val = new_mode.value if isinstance(new_mode, OperationMode) else str(new_mode)
        if val in [m.value for m in OperationMode]:
            self.update_general_settings({"mode": val})

    @property
    def cloud_enabled(self) -> bool:
        return self._data.get("cloud_enabled", False) is True

    @cloud_enabled.setter
    def cloud_enabled(self, val: bool) -> None:
        if not isinstance(val, bool):
            raise ValueError("Cloud enabled must be a boolean.")
        self._data["cloud_enabled"] = val
        self._save()

    @property
    def allow_cloud_fallback(self) -> bool:
        return self._data.get("allow_cloud_fallback", False) is True

    @allow_cloud_fallback.setter
    def allow_cloud_fallback(self, val: bool) -> None:
        if not isinstance(val, bool):
            raise ValueError("Cloud fallback permission must be a boolean.")
        self._data["allow_cloud_fallback"] = val
        self._save()

    @property
    def default_provider(self) -> str:
        return self._data.get("default_provider", "ollama")

    @property
    def default_model(self) -> str:
        return self._data.get("default_model", DEFAULT_LOCAL_MODEL)

    def get_routing(self) -> dict[str, dict[str, str]]:
        routing = self._data.get("routing", {})
        merged = {
            task: {"provider": self.default_provider, "model": self.default_model}
            for task in DEFAULT_TASK_ROUTING
            if task not in ("speech_recognition", "speech_synthesis")
        }
        merged.update(deepcopy(routing))
        return merged

    def set_task_routing(self, task: str, provider: str, model: str) -> None:
        routing = dict(self._data.get("routing", {}))
        routing[task] = {"provider": provider, "model": model}
        self._data["routing"] = routing
        self._save()

    def get_providers_config(self) -> list[dict[str, Any]]:
        return deepcopy(self._data.get("providers", []))

    def get_provider_config(self, provider_id: str) -> dict[str, Any] | None:
        for p in self.get_providers_config():
            if p.get("id") == provider_id:
                return dict(p)
        return None

    def update_provider_config(self, provider_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        providers = self._data.setdefault("providers", [])
        for idx, p in enumerate(providers):
            if p.get("id") == provider_id:
                providers[idx] = {**p, **deepcopy(patch), "id": provider_id}
                self._save()
                return deepcopy(providers[idx])
        # Not found, if custom, append
        new_p = {**deepcopy(patch), "id": provider_id}
        providers.append(new_p)
        self._save()
        return deepcopy(new_p)

    def delete_custom_provider(self, provider_id: str) -> bool:
        """Delete custom provider. Built-in providers cannot be removed (only disabled)."""
        builtin_ids = {"ollama", "openai", "gemini", "claude", "deepseek"}
        if provider_id in builtin_ids:
            return False
        providers = self._data.get("providers", [])
        initial_len = len(providers)
        self._data["providers"] = [p for p in providers if p.get("id") != provider_id]
        if len(self._data["providers"]) != initial_len:
            self._save()
            return True
        return False

    def update_general_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        # Validate the complete patch before changing either memory or disk.
        validated = deepcopy(patch)
        allowed = {"mode", "default_provider", "default_model", "cloud_enabled", "allow_cloud_fallback", "routing", "daily_budget_usd", "daily_token_limit"}
        if set(validated) - allowed:
            raise ValueError("Unknown AI setting.")
        if "mode" in validated:
            validated["mode"] = OperationMode(validated["mode"]).value
        for key in ("cloud_enabled", "allow_cloud_fallback"):
            if key in validated and not isinstance(validated[key], bool):
                raise ValueError(f"{key} must be a boolean.")
        for key in ("default_provider", "default_model"):
            if key in validated and (not isinstance(validated[key], str) or not validated[key].strip()):
                raise ValueError(f"{key} must be a non-empty string.")
        if "daily_budget_usd" in validated:
            value = validated["daily_budget_usd"]
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
                raise ValueError("Daily budget must be a finite nonnegative number.")
        if "daily_token_limit" in validated:
            value = validated["daily_token_limit"]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError("Daily token limit must be a nonnegative integer.")
        if "routing" in validated:
            routing = validated["routing"]
            if not isinstance(routing, dict) or any(
                not isinstance(task, str) or not isinstance(route, dict)
                or set(route) - {"provider", "model"}
                or any(not isinstance(value, str) for value in route.values())
                for task, route in routing.items()
            ):
                raise ValueError("Task routing must map task names to provider/model strings.")
        with self._lock:
            previous = self._data
            candidate = {**deepcopy(previous), **validated}
            if "routing" in validated:
                candidate["routing"] = {**previous.get("routing", {}), **validated["routing"]}
            if candidate.get("mode") == OperationMode.LOCAL_ONLY.value:
                candidate["cloud_enabled"] = False
                candidate["allow_cloud_fallback"] = False
                if "mode" in validated:
                    candidate = self._normalize_local_mode(candidate)
            elif (
                previous.get("mode") == OperationMode.LOCAL_ONLY.value
                and previous.get("_pre_local_routing") is not None
            ):
                restored_routing = deepcopy(previous["_pre_local_routing"])
                if "routing" in validated:
                    restored_routing.update(validated["routing"])
                candidate["routing"] = restored_routing
                candidate.pop("_pre_local_routing", None)
            self._data = candidate
            try:
                self._save()
            except Exception:
                self._data = previous
                raise
        return self.get_all_settings()

    def get_all_settings(self) -> dict[str, Any]:
        creds = (self.credential_store or get_credential_store()).get_masked_map()

        providers_with_creds = []
        for p in self.get_providers_config():
            p_copy = dict(p)
            p_copy["api_key_masked"] = creds.get(p["id"], "")
            p_copy["has_key"] = bool(creds.get(p["id"])) or (p["provider_type"] == "ollama")
            providers_with_creds.append(p_copy)

        return {
            "mode": self.mode.value,
            "default_provider": self.default_provider,
            "default_model": self.default_model,
            "cloud_enabled": self.cloud_enabled,
            "allow_cloud_fallback": self.allow_cloud_fallback,
            "routing": self.get_routing(),
            "providers": providers_with_creds,
            "daily_budget_usd": self._data.get("daily_budget_usd", 5.0),
            "daily_token_limit": self._data.get("daily_token_limit", 500000),
        }


_settings_instance: ProviderSettingsManager | None = None


def get_settings_manager() -> ProviderSettingsManager:
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = ProviderSettingsManager()
    return _settings_instance
