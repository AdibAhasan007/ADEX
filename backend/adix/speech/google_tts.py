"""Bounded Google TTS transport; routing/consent and publication belong to the caller.

Gemini 3.8 uses Interactions and returns WAV. Explicit legacy models use
generateContent and return PCM16. See ai.google.dev/gemini-api/docs/speech-generation.
Documented model/voice names do not establish account availability or voice quality.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import io
import json
import math
from pathlib import Path
import struct
import tempfile
import time
import wave

import httpx

from ..ai.secure_credentials import SecureCredentialStore, get_credential_store
from .audio import decode_pcm

_INTERACTIONS_MODELS = frozenset({"gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"})
_PCM_MODELS = frozenset({
    "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts",
})
# Compatibility inventory only: never iterate this list to retry or choose a model.
GEMINI_TTS_MODELS = sorted(_INTERACTIONS_MODELS | _PCM_MODELS)
VOICE_MAP = {"male": "Puck", "female": "Aoede"}
_API_ROOT = "https://generativelanguage.googleapis.com/v1beta"
_MAX_BODY = 3_000_000
_MAX_AUDIO = 2_000_000
_MAX_SECONDS = 120


class GoogleTTSError(Exception):
    """Safe machine-readable failure; never contains provider bodies or credentials."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(f"Google TTS unavailable: {code}")


def get_gemini_api_key(credential_store: SecureCredentialStore | None = None) -> str | None:
    try:
        key = (credential_store or get_credential_store()).get_credential("gemini")
        return key.strip() if isinstance(key, str) and key.strip() else None
    except Exception:
        return None


def _pcm_wav_bytes(pcm: bytes, sample_rate: int = 24000, channels: int = 1,
                   sampwidth: int = 2) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(sampwidth)
        writer.setframerate(sample_rate)
        writer.writeframes(pcm)
    return output.getvalue()


def _atomic_wav_write(data: bytes, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=target.parent, prefix=f".{target.name}.", suffix=".pending", delete=False,
        ) as writer:
            temporary = Path(writer.name)
            writer.write(data)
        temporary.replace(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def pcm_to_wav(pcm_bytes: bytes, wav_path: Path, sample_rate: int = 24000,
               channels: int = 1, sampwidth: int = 2) -> None:
    """Compatibility file converter; cloud callers use the validated byte client."""
    _atomic_wav_write(_pcm_wav_bytes(pcm_bytes, sample_rate, channels, sampwidth), Path(wav_path))


def _checkpoint(deadline: float) -> None:
    task = asyncio.current_task()
    if task is not None and task.cancelling():
        raise asyncio.CancelledError
    if time.monotonic() >= deadline:
        raise GoogleTTSError("deadline_exceeded")


def _validate_wav(data: bytes) -> bytes:
    if not 44 <= len(data) <= _MAX_AUDIO:
        raise GoogleTTSError("invalid_audio")
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise GoogleTTSError("invalid_audio")
    if struct.unpack_from("<I", data, 4)[0] + 8 != len(data):
        raise GoogleTTSError("invalid_audio")
    # wave.open alone accepts truncated/duplicate chunks and ignores trailing data.
    offset, formats, audio_chunks = 12, 0, 0
    while offset < len(data):
        if offset + 8 > len(data):
            raise GoogleTTSError("invalid_audio")
        kind, size = struct.unpack_from("<4sI", data, offset)
        offset += 8
        end = offset + size
        if end > len(data):
            raise GoogleTTSError("invalid_audio")
        if kind == b"fmt ":
            formats += 1
            if size < 16:
                raise GoogleTTSError("invalid_audio")
            encoding, channels, rate, byte_rate, alignment, bits = struct.unpack_from(
                "<HHIIHH", data, offset,
            )
            if (encoding != 1 or channels != 1 or bits != 16
                    or not 8000 <= rate <= 48000 or alignment != 2 or byte_rate != rate * 2):
                raise GoogleTTSError("invalid_audio")
        elif kind == b"data":
            audio_chunks += 1
            if size % 2:
                raise GoogleTTSError("invalid_audio")
        offset = end + size % 2
    if offset != len(data) or formats != 1 or audio_chunks != 1:
        raise GoogleTTSError("invalid_audio")
    try:
        decode_pcm(data)  # mono PCM16, 8–48 kHz, 0.1–20 s, complete and audible.
    except (ValueError, wave.Error, EOFError, struct.error):
        raise GoogleTTSError("invalid_audio") from None
    return data


def _decode_audio(part: dict, *, pcm: bool) -> bytes:
    mime = part.get("mimeType" if pcm else "mime_type")
    encoded = part.get("data")
    if not isinstance(mime, str) or not isinstance(encoded, str) or not encoded:
        raise GoogleTTSError("invalid_audio")
    fields = [field.strip().lower() for field in mime.split(";")]
    if pcm:
        if fields[0] != "audio/l16":
            raise GoogleTTSError("invalid_audio")
        parameters = {}
        for field in fields[1:]:
            name, separator, value = field.partition("=")
            if not separator or name in parameters:
                raise GoogleTTSError("invalid_audio")
            parameters[name] = value
        if (parameters.get("rate") != "24000"
                or parameters.get("codec", "pcm") != "pcm"
                or parameters.get("channels", "1") != "1"
                or set(parameters) - {"rate", "codec", "channels"}):
            raise GoogleTTSError("invalid_audio")
    elif fields != ["audio/wav"]:
        raise GoogleTTSError("invalid_audio")
    if len(encoded) > ((_MAX_AUDIO + 2) // 3) * 4:
        raise GoogleTTSError("invalid_audio")
    try:
        audio = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise GoogleTTSError("invalid_audio") from None
    if not audio or len(audio) > _MAX_AUDIO:
        raise GoogleTTSError("invalid_audio")
    if pcm:
        if len(audio) % 2 or audio.startswith(b"RIFF"):
            raise GoogleTTSError("invalid_audio")
        audio = _pcm_wav_bytes(audio)
    return _validate_wav(audio)


def _response_audio(body: object, model: str) -> bytes:
    if not isinstance(body, dict):
        raise GoogleTTSError("invalid_response")
    if model in _INTERACTIONS_MODELS:
        if body.get("status") != "completed" or body.get("model") != model:
            raise GoogleTTSError("invalid_response")
        steps = body.get("steps")
        if not isinstance(steps, list):
            raise GoogleTTSError("invalid_response")
        parts = []
        for step in steps:
            if not isinstance(step, dict):
                raise GoogleTTSError("invalid_response")
            if step.get("type") == "model_output":
                content = step.get("content")
                if not isinstance(content, list):
                    raise GoogleTTSError("invalid_response")
                for part in content:
                    if not isinstance(part, dict):
                        raise GoogleTTSError("invalid_response")
                    if part.get("type") == "audio":
                        parts.append(part)
    else:
        candidates = body.get("candidates")
        if not isinstance(candidates, list) or len(candidates) != 1:
            raise GoogleTTSError("invalid_response")
        candidate = candidates[0]
        if not isinstance(candidate, dict) or candidate.get("finishReason") != "STOP":
            raise GoogleTTSError("invalid_response")
        content = candidate.get("content")
        if not isinstance(content, dict) or not isinstance(content.get("parts"), list):
            raise GoogleTTSError("invalid_response")
        parts = []
        for part in content["parts"]:
            if not isinstance(part, dict):
                raise GoogleTTSError("invalid_response")
            if "inlineData" in part:
                parts.append(part["inlineData"])
    if len(parts) != 1 or not isinstance(parts[0], dict):
        raise GoogleTTSError("invalid_response")
    return _decode_audio(parts[0], pcm=model in _PCM_MODELS)


async def _close(resource) -> None:
    try:
        async with asyncio.timeout(0.25):
            await resource.aclose()
    except Exception:
        # Cleanup failure cannot turn a denied response into published audio.
        pass


class GoogleTTSClient:
    """Exactly one configured model request, cancellable without background threads."""

    def __init__(self, credential_store: SecureCredentialStore, *,
                 transport: httpx.AsyncBaseTransport | None = None):
        self._credentials = credential_store
        self._transport = transport

    async def synthesize(self, text: str, language: str, gender: str, model_id: str, *,
                         deadline: float) -> bytes:
        if not isinstance(text, str) or not 1 <= len(text) <= 4000 or not text.strip():
            raise GoogleTTSError("invalid_text")
        try:
            text.encode("utf-8")
        except UnicodeError:
            raise GoogleTTSError("invalid_text") from None
        if language not in ("bn", "en"):
            raise GoogleTTSError("invalid_language")
        if not isinstance(gender, str) or gender not in VOICE_MAP:
            raise GoogleTTSError("invalid_gender")
        if not isinstance(model_id, str) or model_id not in GEMINI_TTS_MODELS:
            raise GoogleTTSError("unsupported_model")
        if isinstance(deadline, bool) or not isinstance(deadline, (float, int)):
            raise GoogleTTSError("invalid_deadline")
        try:
            deadline = float(deadline)
        except OverflowError:
            raise GoogleTTSError("invalid_deadline") from None
        if not math.isfinite(deadline) or deadline - time.monotonic() > _MAX_SECONDS:
            raise GoogleTTSError("invalid_deadline")
        _checkpoint(deadline)
        try:
            key = self._credentials.get_credential("gemini")
        except Exception:
            raise GoogleTTSError("credential_unavailable") from None
        if not isinstance(key, str) or not key.strip():
            raise GoogleTTSError("missing_credential")
        key = key.strip()
        if any(ord(character) < 33 or ord(character) > 126 for character in key):
            raise GoogleTTSError("credential_unavailable")
        voice = VOICE_MAP[gender]
        if model_id in _INTERACTIONS_MODELS:
            endpoint = f"{_API_ROOT}/interactions"
            payload = {
                "model": model_id,
                "input": [{"type": "user_input", "content": [{"type": "text", "text": text.strip()}]}],
                "response_format": {"type": "audio"},
                "generation_config": {"speech_config": [{"voice": voice}]},
            }
        else:
            endpoint = f"{_API_ROOT}/models/{model_id}:generateContent"
            payload = {
                "contents": [{"parts": [{"text": text.strip()}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
                },
            }
        _checkpoint(deadline)
        http = httpx.AsyncClient(
            transport=self._transport, trust_env=False, follow_redirects=False,
            timeout=httpx.Timeout(deadline - time.monotonic()),
        )
        response = None
        try:
            async with asyncio.timeout(deadline - time.monotonic()):
                request = http.build_request("POST", endpoint, json=payload, headers={
                    "x-goog-api-key": key, "Content-Type": "application/json",
                    "Accept": "application/json", "Accept-Encoding": "identity",
                })
                response = await http.send(request, stream=True)
                _checkpoint(deadline)
                if response.status_code != 200:
                    code = {429: "quota_exceeded", 401: "authentication_failed",
                            403: "authentication_failed"}.get(response.status_code, "provider_unavailable")
                    raise GoogleTTSError(code)
                if response.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                    raise GoogleTTSError("invalid_response")
                if response.headers.get("content-encoding", "identity").lower() != "identity":
                    raise GoogleTTSError("invalid_response")
                declared_length = response.headers.get("content-length")
                if declared_length is not None:
                    if not declared_length.isdecimal():
                        raise GoogleTTSError("invalid_response")
                    declared_length = declared_length.lstrip("0") or "0"
                    if len(declared_length) > 7 or int(declared_length) > _MAX_BODY:
                        raise GoogleTTSError("response_too_large")
                    declared_length = int(declared_length)
                chunks, total = [], 0
                async for chunk in response.aiter_bytes():
                    _checkpoint(deadline)
                    total += len(chunk)
                    if total > _MAX_BODY:
                        raise GoogleTTSError("response_too_large")
                    chunks.append(chunk)
                if declared_length is not None and declared_length != total:
                    raise GoogleTTSError("invalid_response")
                try:
                    body = json.loads(b"".join(chunks))
                except (ValueError, UnicodeError, RecursionError):
                    raise GoogleTTSError("invalid_response") from None
                result = _response_audio(body, model_id)
                _checkpoint(deadline)
        except (TimeoutError, httpx.TimeoutException):
            raise GoogleTTSError("deadline_exceeded") from None
        except httpx.HTTPError:
            raise GoogleTTSError("transport_error") from None
        finally:
            if response is not None:
                await _close(response)
            await _close(http)
        _checkpoint(deadline)
        return result


async def synthesize_google_tts(
    text: str, language: str, gender: str, output_path: Path, *, timeout: float = 30.0,
    credential_store: SecureCredentialStore | None = None, model_id: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> Path | None:
    """Compatibility wrapper; absent explicit model means no credential read or request."""
    if model_id is None:
        return None
    if (isinstance(timeout, bool) or not isinstance(timeout, (int, float))
            or not 0 < timeout <= _MAX_SECONDS or not math.isfinite(timeout)):
        return None
    deadline = time.monotonic() + timeout
    try:
        data = await GoogleTTSClient(
            credential_store or get_credential_store(), transport=transport,
        ).synthesize(text, language, gender, model_id, deadline=deadline)
        _checkpoint(deadline)
        target = Path(output_path)
        _atomic_wav_write(data, target)
        return target
    except (GoogleTTSError, OSError):
        return None
