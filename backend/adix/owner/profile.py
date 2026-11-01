"""Encrypted local storage for owner voice profile metadata and future embeddings."""

import json
import hashlib
import math
import threading
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from ..ai.config import data_root
from . import crypto

SCHEMA_VERSION = 1
DEFAULT_LANGUAGES = ["bn", "en"]
PROFILE_ENTROPY = b"ADIX-OWNER-PROFILE-V1"
EMBEDDING_DIM = 192
DIAGNOSTIC_MODEL = "adix-pitch-mfcc-diagnostic-v1"


def clean_embeddings(embeddings: list) -> list[list[float]]:
    """Reject malformed biometric data before saving or scoring it."""
    if not isinstance(embeddings, list) or len(embeddings) > 10:
        raise ValueError("Owner embeddings must be a list of at most 10 vectors.")
    cleaned = []
    for embedding in embeddings:
        if not isinstance(embedding, (list, tuple)) or len(embedding) != EMBEDDING_DIM:
            raise ValueError("Each owner embedding must have 192 finite real values.")
        if any(isinstance(value, (bool, str, list, tuple, dict, complex)) for value in embedding):
            raise ValueError("Each owner embedding must have 192 finite real values.")
        try:
            vector = [float(value) for value in embedding]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Owner embedding contains invalid values.") from exc
        if any(not math.isfinite(value) or abs(value) > 3.4028235e38 for value in vector):
            raise ValueError("Owner embedding contains invalid values.")
        if math.hypot(*vector) < 1e-12:
            raise ValueError("Owner embedding must not be a zero vector.")
        cleaned.append(vector)
    return cleaned


class OwnerProfileStore:
    def __init__(self, path: Path | None = None):
        self.path = path if path is not None else (data_root() / "owner_profile.enc")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._cached: dict | None = None
        self._lock = threading.RLock()
        self._file_digest: str | None = None
        self.load()

    def load(self) -> dict | None:
        """Read and decrypt profile from disk. Fails closed on corruption."""
        with self._lock:
            try:
                raw = self.path.read_bytes()
                decrypted = crypto.unprotect(raw, entropy=PROFILE_ENTROPY)
                payload = json.loads(decrypted.decode("utf-8"))
                if (
                    not isinstance(payload, dict)
                    or payload.get("enrolled") is not True
                    or payload.get("version") != SCHEMA_VERSION
                    or not isinstance(payload.get("owner_sid"), str)
                    or not payload["owner_sid"].strip()
                ):
                    raise ValueError("Invalid owner profile metadata.")
                payload["embeddings"] = clean_embeddings(payload.get("embeddings", []))
                self._file_digest = hashlib.sha256(raw).hexdigest()
                self._cached = payload
                return deepcopy(payload)
            except Exception:
                # Preserve corrupt/legacy files for recovery, but never use their evidence.
                self._cached = None
                self._file_digest = None
                return None

    def evidence_revision(self) -> str | None:
        """Identify the currently stored encrypted profile; detect external reset/replacement.

        This opaque digest stays in memory and is never returned by public status.
        No raw voice or embeddings are copied into receipts.
        """
        with self._lock:
            try:
                digest = hashlib.sha256(self.path.read_bytes()).hexdigest()
            except OSError:
                self._cached = None
                self._file_digest = None
                return None
            if digest != self._file_digest:
                self.load()
            return self._file_digest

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
        return deepcopy(embs) if isinstance(embs, list) else []

    def enroll(
        self,
        owner_sid: str,
        *,
        languages: list[str] | None = None,
        sample_count: int = 0,
        embeddings: list[list[float]] | None = None,
        model: str = DIAGNOSTIC_MODEL,
    ) -> dict:
        """Encrypt and atomically save a new enrolled owner profile."""
        if not owner_sid or not isinstance(owner_sid, str):
            raise ValueError("Valid owner SID is required for enrollment.")

        cleaned_embeddings = clean_embeddings(embeddings if embeddings is not None else [])

        payload = {
            "version": SCHEMA_VERSION,
            "enrolled": True,
            "owner_sid": owner_sid,
            "enrolled_at": datetime.now(timezone.utc).isoformat(),
            "sample_count": int(sample_count or len(cleaned_embeddings)),
            "languages": languages if languages is not None else list(DEFAULT_LANGUAGES),
            "model": str(model),
            "embeddings": cleaned_embeddings,
            "profile_id": str(uuid.uuid4()),
        }
        serialized = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        ciphertext = crypto.protect(serialized, entropy=PROFILE_ENTROPY)

        with self._lock:
            temporary = self.path.with_name(self.path.name + "." + uuid.uuid4().hex + ".tmp")
            try:
                temporary.write_bytes(ciphertext)
                temporary.replace(self.path)
            finally:
                temporary.unlink(missing_ok=True)
            self._cached = payload
            self._file_digest = hashlib.sha256(ciphertext).hexdigest()
            return self.status()

    def reset(self) -> bool:
        """Securely wipe the encrypted profile and reset in-memory state."""
        with self._lock:
            self._cached = None
            self._file_digest = None
            try:
                self.path.unlink()
                return True
            except FileNotFoundError:
                return False
