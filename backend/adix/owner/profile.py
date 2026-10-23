"""Encrypted local storage for owner voice profile metadata and future embeddings."""

import json
from datetime import datetime, timezone
from pathlib import Path

from ..ai.config import data_root
from . import crypto

SCHEMA_VERSION = 1
DEFAULT_LANGUAGES = ["bn", "en"]
PROFILE_ENTROPY = b"ADIX-OWNER-PROFILE-V1"


class OwnerProfileStore:
    def __init__(self, path: Path | None = None):
        self.path = path if path is not None else (data_root() / "owner_profile.enc")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._cached: dict | None = None
        self.load()

    def load(self) -> dict | None:
        """Read and decrypt profile from disk. Fails closed on corruption."""
        if not self.path.is_file():
            self._cached = None
            return None
        try:
            raw = self.path.read_bytes()
            decrypted = crypto.unprotect(raw, entropy=PROFILE_ENTROPY)
            payload = json.loads(decrypted.decode("utf-8"))
            if not isinstance(payload, dict) or not payload.get("enrolled"):
                self._cached = None
                return None
            self._cached = payload
            return payload
        except Exception:
            # Any decryption failure, corrupt file, or bad JSON fails safe.
            self._cached = None
            return None

    def is_enrolled(self) -> bool:
        """Return True if a valid encrypted owner profile exists on disk."""
        if self._cached is None:
            self.load()
        return bool(self._cached and self._cached.get("enrolled"))

    def status(self) -> dict:
        """Return sanitized public profile status without leaking raw SID or embeddings."""
        profile = self._cached if self._cached is not None else self.load()
        if not profile:
            return {
                "enrolled": False,
                "enrolled_at": None,
                "sample_count": 0,
                "languages": list(DEFAULT_LANGUAGES),
                "version": SCHEMA_VERSION,
            }
        return {
            "enrolled": bool(profile.get("enrolled")),
            "enrolled_at": profile.get("enrolled_at"),
            "sample_count": profile.get("sample_count", 0),
            "languages": profile.get("languages", list(DEFAULT_LANGUAGES)),
            "version": profile.get("version", SCHEMA_VERSION),
        }

    def get_embeddings(self) -> list[list[float]]:
        """Return the decrypted list of enrolled embedding vectors, or [] if not enrolled."""
        profile = self._cached if self._cached is not None else self.load()
        if not profile or not profile.get("enrolled"):
            return []
        embs = profile.get("embeddings", [])
        return embs if isinstance(embs, list) else []

    def enroll(
        self,
        owner_sid: str,
        *,
        languages: list[str] | None = None,
        sample_count: int = 0,
        embeddings: list[list[float]] | None = None,
        model: str = "ecapa-tdnn",
    ) -> dict:
        """Encrypt and atomically save a new enrolled owner profile."""
        if not owner_sid or not isinstance(owner_sid, str):
            raise ValueError("Valid owner SID is required for enrollment.")

        cleaned_embeddings = [
            [float(val) for val in emb]
            for emb in (embeddings or [])
            if isinstance(emb, (list, tuple))
        ]

        payload = {
            "version": SCHEMA_VERSION,
            "enrolled": True,
            "owner_sid": owner_sid,
            "enrolled_at": datetime.now(timezone.utc).isoformat(),
            "sample_count": int(sample_count or len(cleaned_embeddings)),
            "languages": languages if languages is not None else list(DEFAULT_LANGUAGES),
            "model": str(model),
            "embeddings": cleaned_embeddings,
        }
        serialized = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        ciphertext = crypto.protect(serialized, entropy=PROFILE_ENTROPY)

        temporary = self.path.with_suffix(".tmp")
        temporary.write_bytes(ciphertext)
        temporary.replace(self.path)

        self._cached = payload
        return self.status()

    def reset(self) -> bool:
        """Securely wipe the encrypted profile and reset in-memory state."""
        self._cached = None
        if self.path.is_file():
            self.path.unlink()
            return True
        return False
