"""Owned offline conversation speech; no engine fallback or command authorization."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import uuid

from ..processes import stop_owned_process
from .audio import decode_pcm
from .profiles import selected_profile, worker_runtime

MAX_REQUEST_BYTES = 20_000
MAX_RESULT_BYTES = 65_536
MAX_AUDIO_BYTES = 2_000_000


class ConversationSpeechError(RuntimeError):
    """Selected speech unavailable, exceeded a limit, or returned invalid evidence."""


def prepare_request(text: str, language: str, gender: str) -> dict:
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 4000 or "\x00" in text or "\ufffd" in text:
        raise ValueError("Conversation speech needs 1–4000 characters of valid text.")
    if language not in ("bn", "en"):
        raise ValueError("Choose Bengali or English for speech synthesis.")
    selected_profile(gender)
    phrase = text.strip()
    if len(phrase) > 280:
        short = phrase[:280]
        cut = short.rfind("।") if language == "bn" else short.rfind(". ")
        phrase = short[:cut + 1] if cut > (50 if language == "bn" else 100) else short
    return {"text": phrase, "language": language, "gender": gender}


def encode_request(request: dict) -> bytes:
    return json.dumps(request, sort_keys=True, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


async def _read_bounded(stream, limit: int):
    result = bytearray()
    while True:
        chunk = await stream.read(min(4096, limit + 1 - len(result)))
        if not chunk:
            return bytes(result)
        result.extend(chunk)
        if len(result) > limit:
            raise ConversationSpeechError("Conversation speech worker exceeded its output limit.")


async def _send_request(process, encoded: bytes):
    try:
        process.stdin.write(encoded)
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


def validate_report(payload, request: dict, encoded: bytes, temporary: Path):
    keys = {"request_sha256", "audio_sha256", "audio_bytes", "language", "gender", "voice"}
    if not isinstance(payload, dict) or set(payload) != keys:
        raise ConversationSpeechError("Conversation speech worker returned an invalid result.")
    if (
        payload["request_sha256"] != hashlib.sha256(encoded).hexdigest()
        or payload["language"] != request["language"] or payload["gender"] != request["gender"]
        or payload["voice"] != selected_profile(request["gender"])[request["language"]][0]
        or type(payload["audio_bytes"]) is not int or not 44 <= payload["audio_bytes"] <= MAX_AUDIO_BYTES
    ):
        raise ConversationSpeechError("Conversation speech evidence does not match this request.")
    try:
        if temporary.stat().st_size != payload["audio_bytes"]:
            raise ValueError("Wrong audio size.")
        data = temporary.read_bytes()
        if hashlib.sha256(data).hexdigest() != payload["audio_sha256"]:
            raise ValueError("Wrong audio digest.")
        decode_pcm(data)
    except (OSError, ValueError) as exc:
        raise ConversationSpeechError("Conversation speech worker returned invalid audio.") from exc


class ConversationSpeechService:
    """Serialize one isolated selected-voice worker and await owned cleanup on Stop."""

    def __init__(self, *, timeout_s: float = 120):
        if type(timeout_s) not in (int, float) or not math.isfinite(timeout_s) or not 0 < timeout_s <= 180:
            raise ValueError("Conversation speech timeout must be between zero and 180 seconds.")
        self.timeout_s = float(timeout_s)
        self._active: asyncio.Task | None = None

    async def synthesize_to_file(self, text: str, language: str, gender: str, output_path: Path) -> Path:
        request = prepare_request(text, language, gender)
        if self._active is not None and not self._active.done():
            raise ConversationSpeechError("Conversation speech synthesis is already running.")
        operation = self._active = asyncio.create_task(self._synthesize(request, Path(output_path)))
        try:
            return await asyncio.shield(operation)
        except asyncio.CancelledError:
            if not operation.done() and not operation.cancelling():
                operation.cancel()
            try:
                await asyncio.shield(operation)
            except asyncio.CancelledError:
                if not operation.done():
                    raise
            raise
        finally:
            if self._active is operation and operation.done():
                self._active = None

    async def _synthesize(self, request: dict, output: Path) -> Path:
        encoded = encode_request(request)
        if len(encoded) > MAX_REQUEST_BYTES:
            raise ValueError("Conversation speech request exceeds its limit.")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.unlink(missing_ok=True)
        temporary = output.with_name(f".{output.name}.{uuid.uuid4().hex}.pending")
        process, spawning, streams = None, None, []
        try:
            try:
                executable, environment = worker_runtime()
                spawning = asyncio.create_task(asyncio.create_subprocess_exec(
                    executable, "-S", "-u", str(Path(__file__).with_name("conversation_worker.py")), str(temporary),
                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE, env=environment,
                    **({"creationflags": 0x08000000} if os.name == "nt" else {"start_new_session": True}),
                ))
                process = await asyncio.shield(spawning)
                streams = [
                    asyncio.create_task(_read_bounded(process.stdout, MAX_RESULT_BYTES)),
                    asyncio.create_task(_read_bounded(process.stderr, 8192)),
                    asyncio.create_task(_send_request(process, encoded)),
                    asyncio.create_task(_wait_for_exit(process)),
                ]
                try:
                    stdout, stderr, _, code = await asyncio.wait_for(asyncio.gather(*streams), self.timeout_s)
                except TimeoutError as exc:
                    raise ConversationSpeechError(f"Conversation speech exceeded its {self.timeout_s:g}-second limit.") from exc
                if code != 0:
                    message = stderr.decode("utf-8", errors="replace").strip()[:500]
                    raise ConversationSpeechError(f"Selected conversation speech unavailable: {message or 'worker failed'}")
                try:
                    payload = json.loads(stdout)
                except (ValueError, UnicodeError) as exc:
                    raise ConversationSpeechError("Conversation speech worker returned invalid JSON.") from exc
                validate_report(payload, request, encoded, temporary)
            except (BrokenPipeError, ConnectionResetError, OSError) as exc:
                raise ConversationSpeechError("Conversation speech worker could not run; check the selected Voice runtime/assets.") from exc
            finally:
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
            # Publish only after process-family cleanup, with no subsequent await.
            temporary.replace(output)
            return output
        finally:
            temporary.unlink(missing_ok=True)

    async def cancel(self) -> bool:
        active = self._active
        if active is None or active.done():
            return False
        if active is asyncio.current_task():
            raise RuntimeError("Conversation speech cannot cancel its own worker task.")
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
