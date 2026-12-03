"""Mode-aware transcription and provenance; never an owner-authorization decision."""

import asyncio
from dataclasses import replace
import math
import time

from .cloud_recognition import (
    ACOUSTIC_POLICY_REVISION, SUPPORTED_RECOGNITION_MODELS, CloudRecognitionClient,
    CloudRecognitionError, TranscriptionEvidence, canonical_digest, checked_deadline,
    cloud_policy_digest, cloud_revision, validate_recognition_audio, validate_text,
)
from .config import REVISION
from .recognition_service import RecognitionError, RecognitionResult


class RecognitionRouterError(RecognitionError):
    stage = "recognition"

    def __init__(self, code):
        # Preserve granular routing failures instead of RecognitionError's worker-only map.
        RuntimeError.__init__(self, f"Recognition unavailable ({code}).")
        self.code = code


class RecognitionRouter:
    def __init__(self, settings, local_service, *, cloud_client=None, credential_store=None,
                 usage_tracker=None):
        self.settings, self.local_service = settings, local_service
        self.cloud_client, self.credential_store = cloud_client, credential_store
        self.usage_tracker = usage_tracker
        self._active, self._generation, self._closed = None, 0, False

    def policy_snapshot(self, language):
        if language not in ("auto", "bn", "en"):
            raise RecognitionRouterError("unsupported_language")
        mode = getattr(self.settings.mode, "value", self.settings.mode)
        if mode not in ("local_only", "cloud_only", "hybrid"):
            raise RecognitionRouterError("invalid_mode")
        routes = {} if mode == "local_only" else self.settings.get_routing()
        route = routes.get("speech_recognition") if isinstance(routes, dict) else None
        if mode == "local_only" or mode == "hybrid" and isinstance(route, dict) and route.get("provider") == "local":
            if route is not None and route != {"provider": "local", "model": "pinned-whisper-v1"}:
                raise RecognitionRouterError("recognition_route_required")
            return {"mode": mode, "provider": "local", "model": "pinned-whisper-v1",
                    "model_revision": REVISION, "language": language, "audio_policy": ACOUSTIC_POLICY_REVISION}
        if not isinstance(route, dict) or route.keys() != {"provider", "model"}:
            raise RecognitionRouterError("recognition_route_required")
        if self.settings.cloud_enabled is not True:
            raise RecognitionRouterError("cloud_consent_required")
        if (route["provider"] != "gemini" or not isinstance(route["model"], str)
                or route["model"] not in SUPPORTED_RECOGNITION_MODELS):
            raise RecognitionRouterError("unsupported_recognition_provider")
        provider = self.settings.get_provider_config("gemini")
        if not isinstance(provider, dict) or provider.get("enabled") is not True or provider.get("provider_type") != "gemini":
            raise RecognitionRouterError("recognition_provider_disabled")
        capabilities = provider.get("supported_capabilities")
        if not isinstance(capabilities, list) or "audio" not in capabilities:
            raise RecognitionRouterError("recognition_audio_capability_required")
        return {"mode": mode, "provider": "gemini", "model": route["model"], "cloud_enabled": True,
                "provider_enabled": True, "audio_capability": True, "language": language,
                "model_revision": cloud_revision(route["model"]), "audio_policy": ACOUSTIC_POLICY_REVISION}

    @staticmethod
    def _validate_common(evidence, digest, language):
        if (not isinstance(evidence, TranscriptionEvidence) or evidence.audio_sha256 != digest
                or evidence.language not in ("bn", "en")
                or language != "auto" and evidence.language != language
                or type(evidence.elapsed_seconds) not in (int, float)
                or not 0 <= evidence.elapsed_seconds <= 30 or not math.isfinite(evidence.elapsed_seconds)):
            raise RecognitionRouterError("recognition_evidence_mismatch")
        try:
            validate_text(evidence.text)
        except CloudRecognitionError:
            raise RecognitionRouterError("recognition_evidence_mismatch") from None

    def validate_evidence(self, evidence, data, language):
        try:
            digest = validate_recognition_audio(data, language)
            policy = self.policy_snapshot(language)
            self._validate_common(evidence, digest, language)
            if (evidence.provider_id != policy["provider"] or evidence.model_id != policy["model"]
                    or evidence.model_revision != policy["model_revision"]
                    or evidence.policy_sha256 != canonical_digest(policy)):
                raise RecognitionRouterError("recognition_evidence_mismatch")
        except CloudRecognitionError as error:
            raise RecognitionRouterError(error.code) from None

    async def transcribe(self, data: bytes, language: str, policy=None, *, deadline=None) -> TranscriptionEvidence:
        if self._closed or self._active is not None and not self._active.done():
            raise RecognitionRouterError("recognition_busy_or_closed")
        try:
            validate_recognition_audio(data, language)
            snapshot = self.policy_snapshot(language)
            if deadline is None:
                # Local Whisper is CPU-bound and has its own bounded worker timeout.
                # Do not apply the shorter cloud deadline to local-only conversations.
                default_timeout = (
                    getattr(self.local_service, "timeout_s", 120.0)
                    if snapshot["provider"] == "local" else 30.0
                )
                deadline = time.monotonic() + default_timeout
            deadline = checked_deadline(
                deadline, max_seconds=180 if snapshot["provider"] == "local" else 30,
            )
        except CloudRecognitionError as error:
            raise RecognitionRouterError(error.code) from None
        if policy is not None and (not isinstance(policy, dict) or policy != snapshot):
            raise RecognitionRouterError("recognition_policy_changed")
        self._generation += 1
        generation = self._generation
        operation = self._active = asyncio.create_task(self._transcribe(data, language, snapshot, deadline, generation))
        try:
            return await asyncio.shield(operation)
        except asyncio.CancelledError:
            self._generation += 1
            if not operation.done() and not operation.cancelling():
                operation.cancel()
            await self._join(operation)
            raise
        finally:
            if self._active is operation and operation.done():
                self._active = None

    async def _transcribe(self, data, language, policy, deadline, generation):
        try:
            async with asyncio.timeout(max(0, deadline - time.monotonic())) as deadline_timer:
                if self.policy_snapshot(language) != policy:
                    raise RecognitionRouterError("recognition_policy_changed")
                if policy["provider"] == "local":
                    result = await self.local_service.transcribe(data, language)
                    if not isinstance(result, RecognitionResult):
                        raise RecognitionRouterError("recognition_evidence_mismatch")
                    evidence = TranscriptionEvidence(result.text, result.language, result.audio_sha256,
                                                     "local", "pinned-whisper-v1", result.model_revision,
                                                     canonical_digest(policy), result.elapsed_seconds)
                else:
                    if self.usage_tracker is not None:
                        if not self.usage_tracker.check_budget_limits()[0] or not self.usage_tracker.reserve_audio_request("stt"):
                            raise RecognitionRouterError("recognition_budget_exhausted")
                    if self.cloud_client is None:
                        self.cloud_client = CloudRecognitionClient(self.credential_store)
                    evidence = await self.cloud_client.transcribe(data, language, policy["model"], deadline=deadline)
                    self._validate_common(evidence, validate_recognition_audio(data, language), language)
                    if (evidence.provider_id != "gemini" or evidence.model_id != policy["model"]
                            or evidence.model_revision != cloud_revision(policy["model"])
                            or evidence.policy_sha256 != cloud_policy_digest(policy["model"])):
                        raise RecognitionRouterError("recognition_evidence_mismatch")
                    evidence = replace(evidence, policy_sha256=canonical_digest(policy))
                if deadline_timer.expired():
                    raise TimeoutError
                if (self._closed or generation != self._generation or time.monotonic() >= deadline
                        or self.policy_snapshot(language) != policy):
                    raise RecognitionRouterError("recognition_policy_changed")
                self.validate_evidence(evidence, data, language)
                return evidence
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            raise RecognitionRouterError("deadline_exceeded") from None
        except CloudRecognitionError as error:
            raise RecognitionRouterError(error.code) from None
        except RecognitionRouterError:
            raise
        except RecognitionError as error:
            raise RecognitionRouterError(error.code) from None
        except Exception:
            raise RecognitionRouterError("recognition_provider_failed") from None

    @staticmethod
    async def _join(operation):
        # Keep ownership if a broken injected worker ignores cancellation. Generation
        # checks still forbid a late transcript; a second operation remains blocked.
        deadline = time.monotonic() + 2
        while not operation.done() and time.monotonic() < deadline:
            try:
                await asyncio.wait_for(asyncio.shield(operation), max(0, deadline - time.monotonic()))
            except asyncio.CancelledError:
                pass
            except Exception:
                break
        if operation.done() and not operation.cancelled():
            operation.exception()

    async def cancel(self):
        self._generation += 1
        operation = self._active
        if operation is None or operation.done():
            return False
        if not operation.cancelling():
            operation.cancel()
        await self._join(operation)
        return True

    async def close(self):
        self._closed = True
        await self.cancel()
