"""Explicit, cancellable pinned enrollment; templates never grant command authority."""

import asyncio
import base64
from collections import OrderedDict
import hashlib
import time
import uuid

from . import native
from .model_assets import inspect_model, provenance
from .model_service import canonical_provenance, validate_evidence
from .verifier import AudioQualityGate
from ..owned_worker import OwnedWorkerError
from ..speech.audio import decode_pcm


def decode_enrollment_audio(encoded: str) -> bytes:
    if not isinstance(encoded, str) or not 1 <= len(encoded) <= 2_666_668:
        raise ValueError("Enrollment requires bounded Base64 PCM WAV recordings.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, UnicodeError) as exc:
        raise ValueError("Enrollment recording contains invalid Base64 data.") from exc
    if not 44 <= len(data) <= 2_000_000:
        raise ValueError("Enrollment recording must be a bounded PCM WAV.")
    return data


def _request_id(value):
    try:
        if not isinstance(value, str) or str(uuid.UUID(value)) != value:
            raise ValueError
    except (ValueError, AttributeError) as exc:
        raise ValueError("Enrollment requires a unique canonical UUID request_id.") from exc
    return value


class PinnedEnrollmentService:
    def __init__(self, profile, speaker, identity, *, account_sid=None, readiness=None):
        self.profile, self.speaker, self.identity = profile, speaker, identity
        self.account_sid = account_sid or native.current_user_sid
        self.readiness = readiness or inspect_model
        self.timeout_s = 150
        self._active = None
        self._request_id = None
        self._closed = False
        # Bounded, session-local ten-minute deduplication/cancel-before-start window.
        self._attempts = OrderedDict()

    @property
    def running(self):
        return self._active is not None and not self._active.done()

    def _remember(self, request_id):
        now = time.monotonic()
        while self._attempts and next(iter(self._attempts.values())) <= now:
            self._attempts.popitem(last=False)
        if request_id in self._attempts:
            raise ValueError("Enrollment attempt was already used or cancelled. Start a new attempt.")
        if len(self._attempts) >= 256:
            raise ValueError("Too many enrollment attempts. Wait before trying again.")
        self._attempts[request_id] = now + 600

    def _identity_stamp(self):
        status = self.identity.snapshot()
        stamp = (status.get("checked_at"), status.get("expires_at"))
        if status.get("state") != "verified" or any(not isinstance(value, str) or not value for value in stamp):
            raise ValueError("Verify Windows identity before enrolling owner voice profile.")
        return stamp

    def _check_current(self, stamp, sid, revision):
        if self._identity_stamp() != stamp or self.account_sid() != sid:
            raise ValueError("Windows identity changed during enrollment. Verify again.")
        if self.profile.file_revision() != revision:
            raise ValueError("Owner profile changed during enrollment. Start again.")

    async def enroll(self, request_id, samples):
        request_id = _request_id(request_id)
        if self._closed or self.running:
            raise ValueError("Pinned enrollment is closed or already running.")
        self._remember(request_id)
        stamp = self._identity_stamp()
        sid = self.account_sid()
        if not isinstance(sid, str) or not sid:
            raise ValueError("Current Windows account identity is unavailable.")
        ready = self.readiness()
        if not ready.get("model_valid") or not ready.get("runtime_pinned"):
            raise ValueError("Pinned speaker model/runtime setup is required before enrollment.")
        if not isinstance(samples, list) or not 3 <= len(samples) <= 10:
            raise ValueError("Enrollment requires 3–10 Bengali/English recordings.")
        prepared, digests, pcm_digests = [], set(), set()
        for language, data in samples:
            if language not in ("bn", "en") or type(data) is not bytes:
                raise ValueError("Enrollment requires Bengali/English PCM WAV recordings.")
            pcm = decode_pcm(data)
            valid, _ = AudioQualityGate.validate(pcm)
            if not valid:
                raise ValueError("Enrollment recording failed the audio quality gate. Record again.")
            digest = hashlib.sha256(data).hexdigest()
            pcm_digest = hashlib.sha256(pcm.astype("<f4").tobytes()).hexdigest()
            if digest in digests or pcm_digest in pcm_digests:
                raise ValueError("Record each enrollment phrase separately; duplicates are not accepted.")
            digests.add(digest)
            pcm_digests.add(pcm_digest)
            prepared.append((language, data, digest))
        if {item[0] for item in prepared} != {"bn", "en"}:
            raise ValueError("Enrollment requires both Bengali and English recordings.")
        revision = self.profile.file_revision()
        active = self._active = asyncio.create_task(self._enroll(prepared, stamp, sid, revision))
        self._request_id = request_id
        try:
            return await asyncio.shield(active)
        except asyncio.CancelledError:
            if active.done() and not active.cancelled():
                # Publication won the race; never report an already-saved profile as absent.
                return active.result()
            await self.cancel(request_id)
            raise
        finally:
            if self._active is active and active.done():
                self._active, self._request_id = None, None

    async def _enroll(self, samples, stamp, sid, revision):
        evidence = []
        try:
            async with asyncio.timeout(self.timeout_s):
                for language, data, digest in samples:
                    self._check_current(stamp, sid, revision)
                    item = await self.speaker.extract(data)
                    if item.provenance_json != canonical_provenance():
                        raise ValueError("Pinned enrollment speaker provenance does not match.")
                    try:
                        validate_evidence({"embedding": list(item.embedding), "audio_sha256": item.audio_sha256, "provenance": provenance()}, digest)
                    except OwnedWorkerError as exc:
                        raise ValueError("Pinned enrollment evidence does not match this recording.") from exc
                    evidence.append((language, item))
                self._check_current(stamp, sid, revision)
                # No await between final validation and atomic profile publication.
                return self.profile.enroll(sid, evidence)
        except TimeoutError as exc:
            raise ValueError("Pinned enrollment exceeded its 150-second deadline; nothing was saved.") from exc

    async def cancel(self, request_id=None):
        if request_id is not None:
            request_id = _request_id(request_id)
            if request_id not in self._attempts:
                self._remember(request_id)
            if request_id != self._request_id:
                return False
        active = self._active
        if active is None or active.done():
            return False
        owner_loop = active.get_loop()
        current_loop = asyncio.get_running_loop()
        if owner_loop is not current_loop:
            # TestClient and shutdown callers can run on a different event loop
            # from the enrollment request. Task.cancel() is not thread-safe, so
            # marshal the cancellation and join onto the loop that owns the task.
            try:
                joined = asyncio.run_coroutine_threadsafe(
                    self._cancel_active(active), owner_loop
                )
                await asyncio.wrap_future(joined)
            except RuntimeError as exc:
                raise RuntimeError("Enrollment worker loop is unavailable for cleanup.") from exc
            return True
        return await self._cancel_active(active)

    async def _cancel_active(self, active):
        if active is not self._active or active.done():
            return False
        if not active.cancelling():
            active.cancel()
        interrupted = False
        while not active.done():
            try:
                await asyncio.shield(active)
            except asyncio.CancelledError:
                if not active.done():
                    interrupted = True
        if interrupted:
            raise asyncio.CancelledError
        return True

    async def close(self):
        self._closed = True
        await self.cancel()
