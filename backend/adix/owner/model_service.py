"""Owned pinned speaker evidence. This is not calibrated owner authorization."""

import asyncio
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import numpy as np

from ..owned_worker import OwnedWorkerError, run_owned_worker
from ..speech.audio import decode_pcm
from . import model_assets as assets


@dataclass(frozen=True)
class SpeakerEvidence:
    embedding: tuple[float, ...]
    audio_sha256: str
    provenance_json: str


def canonical_provenance() -> str:
    return json.dumps(assets.provenance(), sort_keys=True, separators=(",", ":"))


def validate_evidence(payload, audio_sha256: str) -> SpeakerEvidence:
    if not isinstance(payload, dict) or set(payload) != {"embedding", "audio_sha256", "provenance"}:
        raise OwnedWorkerError("Speaker worker returned invalid evidence.")
    if payload["audio_sha256"] != audio_sha256 or payload["provenance"] != assets.provenance():
        raise OwnedWorkerError("Speaker evidence provenance/audio does not match this utterance.")
    vector = payload["embedding"]
    if not isinstance(vector, list) or len(vector) != assets.EMBEDDING_DIM or any(type(value) not in (int, float) for value in vector):
        raise OwnedWorkerError("Speaker embedding has an invalid shape/type.")
    if any(not math.isfinite(value) for value in vector) or not 0.999 <= np.linalg.norm(vector) <= 1.001:
        raise OwnedWorkerError("Speaker embedding is not finite and normalized.")
    return SpeakerEvidence(tuple(vector), audio_sha256, canonical_provenance())


class SpeakerModelService:
    def __init__(self, *, assets_path: Path | None = None, timeout_s: float = 45):
        if type(timeout_s) not in (int, float) or not math.isfinite(timeout_s) or not 0 < timeout_s <= 90:
            raise ValueError("Speaker deadline must be between zero and 90 seconds.")
        self.path = Path(assets_path) if assets_path is not None else assets.model_path()
        self.timeout_s = timeout_s
        self._active: asyncio.Task | None = None

    async def extract(self, data: bytes) -> SpeakerEvidence:
        if type(data) is not bytes:
            raise ValueError("Speaker input must be PCM WAV bytes.")
        decode_pcm(data)
        digest = hashlib.sha256(data).hexdigest()
        if self._active is not None and not self._active.done():
            raise OwnedWorkerError("Speaker verification is already running.")
        active = self._active = asyncio.create_task(run_owned_worker(
            [sys.executable, "-I", str(Path(__file__).with_name("model_worker.py")), str(self.path)],
            data, timeout_s=self.timeout_s, output_limit=32768,
            environment={**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"},
        ))
        try:
            output = await asyncio.shield(active)
            try:
                payload = json.loads(output)
            except (ValueError, UnicodeError) as exc:
                raise OwnedWorkerError("Speaker worker returned invalid JSON.") from exc
            return validate_evidence(payload, digest)
        except asyncio.CancelledError:
            await self.cancel()
            raise
        finally:
            if self._active is active and active.done():
                self._active = None

    async def cancel(self) -> bool:
        active = self._active
        if active is None or active.done():
            return False
        if not active.cancelling():
            active.cancel()
        try:
            await asyncio.shield(active)
        except asyncio.CancelledError:
            if not active.done():
                raise
        return True

    async def close(self):
        await self.cancel()
