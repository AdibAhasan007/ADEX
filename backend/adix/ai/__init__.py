"""Local-first AI API with lazy exports for isolated speech/config workers.

Importing adix.ai.config must remain standard-library-only. Cloud SDKs are loaded
only when a caller requests router/registry/provider functionality.
"""

from importlib import import_module

_EXPORTS = {
    name: module
    for module, names in {
        "model_router": ("ModelRouter", "get_model_router"),
        "provider_interface": (
            "AIProvider", "ConnectionResult", "ModelCapability", "ModelInfo",
            "OperationMode", "ProviderConfig", "ProviderResponse", "ProviderType", "TokenUsage",
        ),
        "provider_registry": ("ProviderRegistry", "get_provider_registry"),
        "provider_settings": ("ProviderSettingsManager", "get_settings_manager"),
        "secure_credentials": ("SecureCredentialStore", "get_credential_store", "mask_api_key"),
        "usage_tracker": ("UsageTracker", "estimate_cost", "get_usage_tracker"),
    }.items()
    for name in names
}
__all__ = sorted(_EXPORTS)


def __getattr__(name):
    module = _EXPORTS.get(name)
    if module is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{module}", __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(_EXPORTS))
