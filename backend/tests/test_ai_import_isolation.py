"""A speech-only worker must not import cloud SDKs through ai.config."""

import subprocess
import sys
from pathlib import Path


def test_config_import_works_without_any_third_party_site_packages():
    backend = Path(__file__).resolve().parents[1]
    code = f"""
import sys
sys.path.insert(0, {str(backend)!r})
from adix.ai.config import MODEL, data_root
assert MODEL and callable(data_root)
assert not any(name in sys.modules for name in ('anthropic','openai','httpx','numpy'))
print('isolated config import passed')
"""
    result = subprocess.run([sys.executable, "-I", "-S", "-c", code], capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "isolated config import passed"


def test_public_ai_exports_still_resolve_to_original_classes():
    from adix.ai import ModelRouter, ProviderRegistry, ProviderSettingsManager, UsageTracker
    from adix.ai.model_router import ModelRouter as OriginalRouter
    from adix.ai.provider_registry import ProviderRegistry as OriginalRegistry
    from adix.ai.provider_settings import ProviderSettingsManager as OriginalSettings
    from adix.ai.usage_tracker import UsageTracker as OriginalUsage
    assert (ModelRouter, ProviderRegistry, ProviderSettingsManager, UsageTracker) == (OriginalRouter, OriginalRegistry, OriginalSettings, OriginalUsage)
