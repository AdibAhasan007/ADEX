"""Separate encrypted enrollment for pinned model evidence; no automatic migration."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import threading
import uuid

from . import crypto
from .model_service import SpeakerEvidence, canonical_provenance, validate_evidence
from .model_assets import provenance
from ..owned_worker import OwnedWorkerError

ENTROPY = b"ADIX-PINNED-OWNER-PROFILE-V1"


@dataclass(frozen=True)
class PinnedProfileSnapshot:
    revision: str
    profile_id: str
    embeddings: tuple[tuple[float, ...], ...]
    enrollment_audio_sha256: frozenset[str]


def _templates(samples):
    if not isinstance(samples, list) or not 3 <= len(samples) <= 10:
        raise ValueError("Pinned enrollment requires 3–10 distinct Bengali/English samples.")
    languages, digests, templates = set(), set(), []
    for item in samples:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError("Each enrollment sample requires a language and backend speaker evidence.")
        language, evidence = item
        if language not in ("bn", "en") or not isinstance(evidence, SpeakerEvidence):
            raise ValueError("Enrollment requires backend speaker evidence with a supported language.")
        if evidence.provenance_json != canonical_provenance() or not isinstance(evidence.audio_sha256, str) or not re.fullmatch("[0-9a-f]{64}", evidence.audio_sha256):
            raise ValueError("Enrollment model provenance/audio digest is invalid.")
        if evidence.audio_sha256 in digests:
            raise ValueError("Enrollment recordings must be distinct.")
        try:
            validate_evidence({"embedding": list(evidence.embedding), "audio_sha256": evidence.audio_sha256, "provenance": provenance()}, evidence.audio_sha256)
        except OwnedWorkerError as exc:
            raise ValueError("Enrollment speaker embedding is invalid.") from exc
        languages.add(language)
        digests.add(evidence.audio_sha256)
        templates.append({"language": language, "audio_sha256": evidence.audio_sha256, "embedding": list(evidence.embedding)})
    if languages != {"bn", "en"}:
        raise ValueError("Enrollment requires both Bengali and English.")
    return templates


class PinnedOwnerProfile:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()

    def _load(self):
        try:
            with self.path.open("rb") as reader:
                raw = reader.read(200_001)
            if len(raw) > 200_000:
                return None
            payload = json.loads(crypto.unprotect(raw, entropy=ENTROPY))
            if (
                not isinstance(payload, dict) or payload.get("schema") != 1
                or payload.get("provenance") != provenance()
                or not isinstance(payload.get("owner_sid"), str) or not payload["owner_sid"].strip()
            ):
                return None
            uuid.UUID(payload["profile_id"])
            templates = _templates([
                (template["language"], SpeakerEvidence(tuple(template["embedding"]), template["audio_sha256"], canonical_provenance()))
                for template in payload["templates"]
            ])
            return payload, templates, hashlib.sha256(raw).hexdigest()
        except Exception:
            return None

    def snapshot(self) -> PinnedProfileSnapshot | None:
        with self._lock:
            loaded = self._load()
            if loaded is None:
                return None
            payload, templates, revision = loaded
            return PinnedProfileSnapshot(revision, payload["profile_id"], tuple(tuple(item["embedding"]) for item in templates), frozenset(item["audio_sha256"] for item in templates))

    def status(self) -> dict:
        snapshot = self.snapshot()
        return {
            "pinned_enrolled": snapshot is not None,
            "sample_count": len(snapshot.embeddings) if snapshot else 0,
            "authorization_ready": False, "acceptance": "not_run",
        }

    def file_revision(self) -> str | None:
        """Detect replacement/reset, including malformed profiles, without exposing data."""
        with self._lock:
            try:
                with self.path.open("rb") as reader:
                    raw = reader.read(200_001)
                return hashlib.sha256(raw).hexdigest()
            except FileNotFoundError:
                return None

    def reset(self):
        with self._lock:
            self.path.unlink(missing_ok=True)

    def enroll(self, owner_sid: str, samples: list[tuple[str, SpeakerEvidence]]) -> dict:
        if not isinstance(owner_sid, str) or not 1 <= len(owner_sid.strip()) <= 500:
            raise ValueError("Verified Windows owner identity is required for enrollment.")
        templates = _templates(samples)
        payload = {
            "schema": 1, "profile_id": str(uuid.uuid4()), "owner_sid": owner_sid,
            "created_at": datetime.now(timezone.utc).isoformat(), "provenance": provenance(),
            "templates": templates,
        }
        ciphertext = crypto.protect(json.dumps(payload, allow_nan=False).encode("utf-8"), entropy=ENTROPY)
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_name(f".{self.path.name}.{uuid.uuid4().hex}.pending")
            try:
                temporary.write_bytes(ciphertext)
                temporary.replace(self.path)
            finally:
                temporary.unlink(missing_ok=True)
            return self.status()
