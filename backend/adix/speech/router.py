"""One policy/evidence boundary for persona activation and spoken replies."""

import asyncio
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import time
import uuid

from .audio import decode_pcm
from .conversation_service import MAX_AUDIO_BYTES, prepare_request
from .google_tts import GEMINI_TTS_MODELS, VOICE_MAP, GoogleTTSError
from .profiles import selected_profile


class SpeechRouterError(RuntimeError):
    stage = "speech"
    def __init__(self, code):
        self.code = code
        super().__init__(f"Speech unavailable ({code}).")


@dataclass(frozen=True)
class VoiceSelection:
    provider_id: str
    model_id: str
    voice_id: str
    language: str
    gender: str
    policy_sha256: str


@dataclass(frozen=True)
class SpeechEvidence:
    path: Path
    selection: VoiceSelection
    request_sha256: str
    audio_sha256: str


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


class SpeechRouter:
    def __init__(self, settings, local_service, *, cloud_client=None, credential_store=None,
                 usage_tracker=None, clock=time.monotonic):
        self.settings, self.local_service = settings, local_service
        self.cloud_client, self.credential_store = cloud_client, credential_store
        self.usage_tracker, self.clock = usage_tracker, clock
        self._active = None
        self._generation = 0
        self._closed = False

    def select(self, language: str, gender: str) -> VoiceSelection:
        if language not in {"en", "bn"} or gender not in {"male", "female"}:
            raise SpeechRouterError("unsupported_voice")
        mode = getattr(self.settings.mode, "value", self.settings.mode)
        if mode not in {"local_only", "cloud_only", "hybrid"}:
            raise SpeechRouterError("invalid_mode")
        route = None if mode == "local_only" else self.settings.get_routing().get("speech_synthesis")
        local = mode == "local_only" or mode == "hybrid" and isinstance(route, dict) and route.get("provider") == "local"
        if local:
            if route is not None and route.get("model") != "selected-voices-v1":
                raise SpeechRouterError("speech_route_required")
            voice = selected_profile(gender)[language][0]
            model = "kokoro-v1.0-int8" if language == "en" else "vits-mimic3-bn-multi_low"
            return VoiceSelection("local", model, voice, language, gender, _digest({"mode": mode, "route": route}))
        if not isinstance(route, dict) or route.keys() != {"provider", "model"}:
            raise SpeechRouterError("speech_route_required")
        if not self.settings.cloud_enabled:
            raise SpeechRouterError("cloud_consent_required")
        if route["provider"] != "gemini" or route["model"] not in GEMINI_TTS_MODELS:
            raise SpeechRouterError("unsupported_speech_provider")
        provider = self.settings.get_provider_config("gemini")
        if not provider or provider.get("enabled") is not True or provider.get("provider_type") != "gemini":
            raise SpeechRouterError("speech_provider_disabled")
        identity = {"mode": mode, "cloud_enabled": True, "route": route, "provider_enabled": True}
        return VoiceSelection("gemini", route["model"], VOICE_MAP[gender], language, gender, _digest(identity))

    @staticmethod
    def request_digest(text, selection):
        # Preserve the existing bounded spoken excerpt policy in both modes.
        # This digest covers the exact excerpt sent, not an unspoken long reply.
        request = prepare_request(text, selection.language, selection.gender)
        return _digest({"text": request["text"], "selection": asdict(selection)})

    def validate_evidence(self, evidence, text, selection, output):
        if (not isinstance(evidence, SpeechEvidence) or evidence.selection != selection
                or evidence.path.resolve() != Path(output).resolve()
                or evidence.request_sha256 != self.request_digest(text, selection)
                or self.select(selection.language, selection.gender) != selection):
            raise SpeechRouterError("speech_evidence_mismatch")
        self._read_audio(evidence.path, evidence.audio_sha256)

    @staticmethod
    def _read_audio(path, expected_digest=None):
        try:
            with Path(path).open("rb") as reader:
                data = reader.read(MAX_AUDIO_BYTES + 1)
            if not 44 < len(data) <= MAX_AUDIO_BYTES or expected_digest is not None and hashlib.sha256(data).hexdigest() != expected_digest:
                raise ValueError("Invalid audio size or digest.")
            decode_pcm(data)
            return data
        except (OSError, ValueError):
            raise SpeechRouterError("invalid_audio_evidence") from None

    async def synthesize(self, text: str, selection: VoiceSelection, output_path: Path, *, deadline: float) -> SpeechEvidence:
        if self._closed or self._active is not None and not self._active.done():
            raise SpeechRouterError("speech_busy_or_closed")
        if (not isinstance(selection, VoiceSelection)
                or self.select(selection.language, selection.gender) != selection):
            raise SpeechRouterError("speech_policy_changed")
        if (isinstance(deadline, bool) or not isinstance(deadline, (int, float))
                or not math.isfinite(deadline) or not 0 < deadline - self.clock() <= 180):
            raise SpeechRouterError("speech_deadline_exceeded")
        try:
            request = prepare_request(text, selection.language, selection.gender)
        except ValueError:
            raise SpeechRouterError("invalid_speech_text") from None
        self._generation += 1
        generation = self._generation
        operation = self._active = asyncio.create_task(self._synthesize(text, request["text"], selection, Path(output_path), deadline, generation))
        operation.add_done_callback(self._operation_finished)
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

    async def _synthesize(self, original, phrase, selection, output, deadline, generation):
        output.parent.mkdir(parents=True, exist_ok=True)
        pending = output.with_name(f".{output.name}.{uuid.uuid4().hex}.pending")
        try:
            async with asyncio.timeout(max(0, deadline - self.clock())) as deadline_timer:
                if selection.provider_id == "local":
                    actual = await self.local_service.synthesize_to_file(phrase, selection.language, selection.gender, pending)
                    if not isinstance(actual, Path) or actual.resolve() != pending.resolve():
                        raise SpeechRouterError("speech_evidence_mismatch")
                else:
                    if self.usage_tracker is not None:
                        if (not self.usage_tracker.check_budget_limits()[0]
                                or not self.usage_tracker.reserve_audio_request("tts")):
                            raise SpeechRouterError("speech_budget_exhausted")
                    if self.cloud_client is None:
                        from .google_tts import GoogleTTSClient
                        self.cloud_client = GoogleTTSClient(self.credential_store)
                    data = await self.cloud_client.synthesize(phrase, selection.language, selection.gender,
                                                              selection.model_id, deadline=min(deadline, self.clock() + 30))
                    if type(data) is not bytes or not 44 < len(data) <= MAX_AUDIO_BYTES:
                        raise SpeechRouterError("invalid_audio_evidence")
                    pending.write_bytes(data)
                if deadline_timer.expired():
                    raise TimeoutError
                data = self._read_audio(pending)
                if (self._closed or generation != self._generation or self.clock() >= deadline
                        or self.select(selection.language, selection.gender) != selection):
                    raise SpeechRouterError("speech_policy_changed")
                evidence = SpeechEvidence(output, selection, self.request_digest(original, selection), hashlib.sha256(data).hexdigest())
                # Nothing can await or change the selection between check and publish.
                pending.replace(output)
                return evidence
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            raise SpeechRouterError("speech_deadline_exceeded") from None
        except SpeechRouterError:
            raise
        except GoogleTTSError as exc:
            raise SpeechRouterError(exc.code) from None
        except Exception:
            raise SpeechRouterError("speech_provider_failed") from None
        finally:
            pending.unlink(missing_ok=True)

    def _operation_finished(self, operation):
        # A cancelled caller may finish before a broken client releases. Keep that
        # client's ownership until it actually finishes, then observe its exception.
        if self._active is operation:
            self._active = None
        if not operation.cancelled():
            operation.exception()

    @staticmethod
    async def _join(operation):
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
