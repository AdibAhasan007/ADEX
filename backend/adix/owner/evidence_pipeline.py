"""Compose backend ASR/model/profile/action evidence without claiming acceptance.

No calibrated owner/non-owner/replay acceptance has been performed. This review
component cannot issue a command grant and must not replace the production lock.
"""

import asyncio
from dataclasses import dataclass, field
import hashlib
import time
import uuid

import numpy as np

from .action_binding import ActionBinding
from .model_service import canonical_provenance
from .verifier import score_against_profile
from ..speech.recognition_context import validate_transcription


@dataclass(frozen=True)
class OwnerUtteranceReview:
    text: str
    language: str
    audio_sha256: str
    profile_revision: str
    score: float
    action: ActionBinding
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    issued_monotonic: float = field(default_factory=time.monotonic)
    @property
    def authorization_ready(self) -> bool:
        return False


class OwnerEvidencePipeline:
    def __init__(self, profile, speaker, recognizer):
        self.profile, self.speaker, self.recognizer = profile, speaker, recognizer
        self._active: asyncio.Task | None = None
        self._reviews: dict[str, OwnerUtteranceReview] = {}

    async def review(self, data: bytes, language: str, path: str, parameters: dict) -> OwnerUtteranceReview:
        if type(data) is not bytes or not 44 <= len(data) <= 2_000_000 or language not in ("bn", "en", "auto"):
            raise ValueError("Use bounded WAV bytes and a supported language.")
        if path not in {"/api/requests", "/api/voice/interaction", "/api/desktop/dictate"}:
            raise ValueError("Unsupported utterance action.")
        if self._active is not None and not self._active.done():
            raise ValueError("Owner evidence review is already running.")
        active = self._active = asyncio.create_task(self._review(data, language, path, parameters))
        try:
            return await asyncio.shield(active)
        except asyncio.CancelledError:
            await self.cancel()
            raise
        finally:
            if self._active is active and active.done():
                self._active = None

    async def _review(self, data, language, path, parameters):
        snapshot = self.profile.snapshot()
        if snapshot is None:
            raise ValueError("No valid enrollment for the pinned speaker model exists.")
        digest = hashlib.sha256(data).hexdigest()
        if digest in snapshot.enrollment_audio_sha256:
            raise ValueError("Enrollment audio cannot be replayed as a fresh utterance.")
        pending = [asyncio.create_task(self.speaker.extract(data)), asyncio.create_task(self.recognizer.transcribe(data, language))]
        try:
            speaker, recognized = await asyncio.gather(*pending)
        except BaseException:
            for task in pending:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            raise
        current = self.profile.snapshot()
        if current is None or current.revision != snapshot.revision:
            raise ValueError("Owner enrollment changed during evidence review.")
        validate_transcription(self.recognizer, recognized, data, language)
        if (
            speaker.audio_sha256 != digest or recognized.audio_sha256 != digest
            or speaker.provenance_json != canonical_provenance()
            or recognized.language not in ("bn", "en")
            or (language != "auto" and recognized.language != language)
            or not isinstance(recognized.text, str) or not recognized.text.strip()
        ):
            raise ValueError("Backend speaker/ASR evidence does not match this utterance.")
        bound_parameters = {**parameters, "text": recognized.text}
        action = ActionBinding.for_request("POST", path, bound_parameters)
        score = score_against_profile(np.asarray(speaker.embedding, dtype=np.float64), list(snapshot.embeddings))
        result = OwnerUtteranceReview(recognized.text, recognized.language, digest, snapshot.revision, score, action)
        self._reviews = {key: review for key, review in self._reviews.items()
                         if time.monotonic() - review.issued_monotonic < 30}
        if len(self._reviews) >= 16:
            self._reviews.pop(next(iter(self._reviews)))
        self._reviews[result.request_id] = result
        return result

    def consume_authorized_review(self, review: OwnerUtteranceReview, action: ActionBinding):
        """Consume an exact owned review; diagnostic similarity never grants access."""
        issued = self._reviews.pop(getattr(review, "request_id", None), None)
        current = self.profile.snapshot()
        if (issued is not review or not isinstance(review, OwnerUtteranceReview)
                or not review.authorization_ready or review.action != action
                or not 0 <= time.monotonic() - review.issued_monotonic < 30
                or current is None or current.revision != review.profile_revision):
            raise PermissionError("No fresh accepted backend owner evidence authorizes this action.")
        return review

    async def cancel(self) -> bool:
        self._reviews.clear()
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
