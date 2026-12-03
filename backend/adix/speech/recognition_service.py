"""Backend-owned offline ASR boundary; does not enable capture or authorize actions."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import sys

from adix.processes import stop_owned_process
from .audio import decode_pcm
from .config import REVISION, model_path

MAX_AUDIO_BYTES = 2_000_000
MAX_RESULT_BYTES = 65_536


class RecognitionError(RuntimeError):
    """Recognition unavailable, interrupted by a deadline or invalid worker evidence."""

    CODES = frozenset({
        "resource_exhausted", "no_speech", "unsupported_language", "setup_required",
        "worker_failed", "timeout", "busy",
    })

    def __init__(self, message: str, *, code: str = "worker_failed"):
        super().__init__(message)
        self.code = code if isinstance(code, str) and code in self.CODES else "worker_failed"


def _worker_failure_code(details: str) -> str:
    text = details.casefold()
    if any(marker in text for marker in (
        "mkl_malloc", "memoryerror", "out of memory", "bad allocation", "bad_alloc",
        "paging file", "winerror 1455", "os error 1455",
    )):
        return "resource_exhausted"
    if "no usable speech recognized" in text:
        return "no_speech"
    if "unsupported language" in text or "unsupported transcription language" in text:
        return "unsupported_language"
    if any(marker in text for marker in (
        "assets missing or changed", "no module named", "dll load failed",
        "filenotfounderror", "no such file",
    )):
        return "setup_required"
    return "worker_failed"


@dataclass(frozen=True)
class RecognitionResult:
    text: str
    language: str
    audio_sha256: str
    model_revision: str
    elapsed_seconds: float


def validate_audio(data: bytes, language: str) -> str:
    if language not in ("auto", "bn", "en"):
        raise ValueError("Choose a supported language: Auto, Bengali (bn) or English (en).")
    if type(data) is not bytes or not 44 <= len(data) <= MAX_AUDIO_BYTES:
        raise ValueError("Audio must be a bounded PCM WAV byte string.")
    decode_pcm(data)
    return hashlib.sha256(data).hexdigest()


def _validate_result(payload, digest: str, language: str) -> RecognitionResult:
    keys = {"text", "language", "audio_sha256", "model_revision", "elapsed_seconds"}
    if not isinstance(payload, dict) or set(payload) != keys:
        raise RecognitionError("Recognition worker returned an invalid result.")
    text = payload["text"]
    elapsed = payload["elapsed_seconds"]
    if (
        not isinstance(text, str) or not 1 <= len(text.strip()) <= 4000
        or "\ufffd" in text or "\x00" in text
        or payload["language"] not in ("bn", "en")
        or (language != "auto" and payload["language"] != language) or payload["audio_sha256"] != digest
        or payload["model_revision"] != REVISION
        or type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0
    ):
        raise RecognitionError("Recognition worker evidence does not match this utterance.")
    return RecognitionResult(text.strip(), payload["language"], digest, REVISION, float(elapsed))


async def _read_bounded(stream, limit: int) -> bytes:
    chunks = bytearray()
    while True:
        chunk = await stream.read(min(4096, limit + 1 - len(chunks)))
        if not chunk:
            return bytes(chunks)
        chunks.extend(chunk)
        if len(chunks) > limit:
            raise RecognitionError("Recognition worker exceeded its output limit.")


async def _send_audio(process, data: bytes):
    try:
        process.stdin.write(data)
        await process.stdin.drain()
    finally:
        process.stdin.close()


def _kill_posix_group(process):
    if os.name != "nt":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


async def _wait_for_exit(process):
    code = await process.wait()
    _kill_posix_group(process)
    return code


class BackendRecognitionService:
    """One bounded local worker per utterance, with no retained recording files."""

    def __init__(self, *, assets_path: Path | None = None, timeout_s: float = 120.0):
        if type(timeout_s) not in (int, float) or not math.isfinite(timeout_s) or not 0 < timeout_s <= 180:
            raise ValueError("Recognition timeout must be between zero and 180 seconds.")
        self.assets_path = Path(assets_path) if assets_path is not None else model_path()
        self.timeout_s = float(timeout_s)
        self._active: asyncio.Task | None = None

    async def transcribe(self, data: bytes, language: str) -> RecognitionResult:
        digest = validate_audio(data, language)
        if self._active is not None and not self._active.done():
            raise RecognitionError("Offline recognition is already running.", code="busy")
        active = self._active = asyncio.current_task()
        process = None
        spawning = None
        streams = []
        try:
            spawning = asyncio.create_task(asyncio.create_subprocess_exec(
                sys.executable, "-I", str(Path(__file__).with_name("recognition_worker.py")),
                str(self.assets_path.resolve()), language,
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={
                    **os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
                    "HF_DATASETS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1",
                },
                **({"creationflags": 0x08000000} if os.name == "nt" else {"start_new_session": True}),
            ))
            process = await asyncio.shield(spawning)
            streams = [
                asyncio.create_task(_read_bounded(process.stdout, MAX_RESULT_BYTES)),
                asyncio.create_task(_read_bounded(process.stderr, 8192)),
                asyncio.create_task(_send_audio(process, data)),
                asyncio.create_task(_wait_for_exit(process)),
            ]
            try:
                stdout, stderr, _, code = await asyncio.wait_for(asyncio.gather(*streams), self.timeout_s)
            except TimeoutError as exc:
                raise RecognitionError(f"Offline recognition exceeded its {self.timeout_s:g}-second limit.", code="timeout") from exc
            if code != 0:
                details = stderr.decode("utf-8", errors="replace").strip()
                failure = _worker_failure_code(details)
                messages = {
                    "resource_exhausted": "Insufficient memory for local recognition.",
                    "no_speech": "No usable speech recognized.",
                    "unsupported_language": "Choose Bengali or English for recognition.",
                    "setup_required": "Local speech assets or runtime packages are unavailable.",
                    "worker_failed": "The local inference worker could not complete.",
                }
                raise RecognitionError(
                    f"Offline recognition worker failed: {messages[failure]}", code=failure,
                ) from RuntimeError(details or "no transcript returned")
            try:
                payload = json.loads(stdout)
            except (ValueError, UnicodeError) as exc:
                raise RecognitionError("Recognition worker returned invalid JSON.") from exc
            return _validate_result(payload, digest, language)
        except (BrokenPipeError, ConnectionResetError, OSError) as exc:
            raise RecognitionError("Offline recognition worker could not run; check speech assets and runtime setup.", code="setup_required") from exc
        finally:
            try:
                for stream in streams:
                    if not stream.done():
                        stream.cancel()
                if streams:
                    await asyncio.gather(*streams, return_exceptions=True)
                if process is None and spawning is not None:
                    try:
                        process = await spawning
                    except Exception:
                        pass
                if process is not None:
                    _kill_posix_group(process)
                    if process.returncode is None:
                        await stop_owned_process(process)
            finally:
                if self._active is active:
                    self._active = None

    async def cancel(self) -> bool:
        active = self._active
        if active is None or active.done():
            return False
        if active is asyncio.current_task():
            raise RuntimeError("Recognition cannot cancel its own caller.")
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
