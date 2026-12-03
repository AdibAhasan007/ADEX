"""Secure API Key Management using Windows DPAPI.

Encrypts provider API credentials at rest using Windows Data Protection API (DPAPI).
Never logs, displays, or exposes plaintext keys in database records, responses, or client code.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import threading

from .config import data_root
from .persistence import atomic_write

logger = logging.getLogger("adix.ai.secure_credentials")

CREDENTIALS_FILE = "ai_credentials.bin"
FALLBACK_ENV_VARS = {
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
}


def mask_api_key(api_key: str | None) -> str:
    """Mask API key for safe frontend display and logging (e.g. sk-...a1b2 or ••••••••)."""
    if not api_key or not isinstance(api_key, str) or not api_key.strip():
        return ""
    stripped = api_key.strip()
    if len(stripped) <= 8:
        return "••••••••"
    prefix = stripped[:3]
    suffix = stripped[-4:]
    return f"{prefix}...{suffix}"


class SecureCredentialStore:
    """Manages encrypted credential storage using Windows DPAPI."""

    def __init__(self, storage_path: Path | None = None):
        self.storage_path = storage_path or (data_root() / CREDENTIALS_FILE)
        self._lock = threading.RLock()

    def _encrypt(self, raw_bytes: bytes) -> bytes:
        if os.name == "nt":
            from ..owner.crypto import protect
            return protect(raw_bytes, description="ADIX AI Credentials")
        # Test fallback for non-Windows environments
        import base64
        return b"DEV_ENV:" + base64.b64encode(raw_bytes)

    def _decrypt(self, cipher_bytes: bytes) -> bytes:
        if os.name == "nt":
            from ..owner.crypto import unprotect
            return unprotect(cipher_bytes)
        # Test fallback for non-Windows environments
        if cipher_bytes.startswith(b"DEV_ENV:"):
            import base64
            return base64.b64decode(cipher_bytes[8:])
        raise ValueError("Invalid credentials payload for current platform.")

    def _load_all(self) -> dict[str, str]:
        if not self.storage_path.exists():
            return {}
        try:
            cipher_bytes = self.storage_path.read_bytes()
            if not cipher_bytes:
                return {}
            raw_bytes = self._decrypt(cipher_bytes)
            creds = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(creds, dict) or any(not isinstance(key, str) or not isinstance(value, str) for key, value in creds.items()):
                raise ValueError("Malformed credential map.")
            return creds
        except Exception as e:
            logger.warning("Failed to load encrypted credentials; existing file preserved.")
            raise ValueError("Encrypted credentials could not be read; restore or explicitly repair the credential file.") from e

    def _save_all(self, creds: dict[str, str]) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        raw_bytes = json.dumps(creds).encode("utf-8")
        cipher_bytes = self._encrypt(raw_bytes)
        atomic_write(self.storage_path, cipher_bytes)

    def store_credential(self, provider_id: str, api_key: str) -> None:
        """Store an API key encrypted at rest."""
        if not provider_id:
            raise ValueError("Provider ID cannot be empty.")
        with self._lock:
            creds = self._load_all()
            clean_key = api_key.strip() if api_key else ""
            if clean_key:
                creds[provider_id] = clean_key
            else:
                creds.pop(provider_id, None)
            self._save_all(creds)
        logger.info("Encrypted credential stored for provider: %s", provider_id)

    def get_credential(self, provider_id: str) -> str | None:
        """Retrieve the plaintext API key strictly within backend inference context."""
        creds = self._load_all()
        if provider_id in creds and creds[provider_id]:
            return creds[provider_id]

        # Check environment variable fallback
        env_var = FALLBACK_ENV_VARS.get(provider_id.lower())
        if env_var and os.environ.get(env_var):
            return os.environ[env_var].strip()

        return None

    def delete_credential(self, provider_id: str) -> None:
        """Delete credential from store."""
        with self._lock:
            creds = self._load_all()
            if provider_id in creds:
                del creds[provider_id]
                self._save_all(creds)
                logger.info("Credential deleted for provider: %s", provider_id)

    def get_masked_map(self) -> dict[str, str]:
        """Return provider IDs mapped to masked keys (safe for UI transmission)."""
        creds = self._load_all()
        result: dict[str, str] = {}
        for pid, key in creds.items():
            result[pid] = mask_api_key(key)

        for pid, env_var in FALLBACK_ENV_VARS.items():
            if pid not in result and os.environ.get(env_var):
                result[pid] = mask_api_key(os.environ[env_var])
        return result


_store_instance: SecureCredentialStore | None = None


def get_credential_store() -> SecureCredentialStore:
    global _store_instance
    if _store_instance is None:
        _store_instance = SecureCredentialStore()
    return _store_instance
