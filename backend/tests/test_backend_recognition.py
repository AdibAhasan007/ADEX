"""ASR contract tests use fixture engines/workers; no model or capture acceptance."""

import asyncio
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import wave

import pytest
import psutil


def fixture_wav():
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16000)
        writer.writeframes(struct.pack("<h", 4000) * 16000)
    return output.getvalue()


@pytest.mark.anyio
@pytest.mark.parametrize("language", ["hi", "", None])
async def test_recognition_rejects_unsupported_language_before_spawn(tmp_path, monkeypatch, language):
    from adix.speech.recognition_service import BackendRecognitionService

    async def cannot_spawn(*_args, **_kwargs):
        raise AssertionError("Unsupported input spawned recognition")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", cannot_spawn)
    service = BackendRecognitionService(assets_path=tmp_path / "missing")
    with pytest.raises(ValueError, match="language"):
        await service.transcribe(fixture_wav(), language)


@pytest.mark.anyio
async def test_invalid_recording_is_rejected_before_worker(tmp_path, monkeypatch):
    from adix.speech.recognition_service import BackendRecognitionService

    async def cannot_spawn(*_args, **_kwargs):
        raise AssertionError("Malformed audio spawned recognition")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", cannot_spawn)
    service = BackendRecognitionService(assets_path=tmp_path / "missing")
    with pytest.raises(ValueError, match="WAV"):
        await service.transcribe(b"not a recording", "en")


@pytest.mark.anyio
async def test_missing_pinned_assets_fail_without_any_fallback(tmp_path):
    from adix.speech.recognition_service import BackendRecognitionService, RecognitionError

    service = BackendRecognitionService(assets_path=tmp_path / "missing")
    with pytest.raises(RecognitionError, match="assets"):
        await service.transcribe(fixture_wav(), "bn")


def test_worker_output_uses_actual_engine_text_and_audio_digest(tmp_path, monkeypatch):
    from adix.speech import recognition_worker
    from adix.speech import engines

    calls = []

    class FixtureTranscriber:
        def __init__(self, path):
            calls.append(path)

        def transcribe(self, data, language):
            calls.append((data, language))
            return {"text": "পরীক্ষার fixture transcript", "language": "bn", "elapsed_seconds": 0.25}

    monkeypatch.setattr(engines, "LocalTranscriber", FixtureTranscriber)
    audio = fixture_wav()
    result = recognition_worker.transcribe_audio(audio, "bn", tmp_path / "model")
    assert result["text"] == "পরীক্ষার fixture transcript"
    assert result["language"] == "bn"
    assert result["audio_sha256"] == hashlib.sha256(audio).hexdigest()
    assert calls == [tmp_path / "model", (audio, "bn")]


def _payload(audio=None):
    from adix.speech.config import REVISION

    return {
        "text": "Controlled worker fixture transcript", "language": "en",
        "audio_sha256": hashlib.sha256(audio or fixture_wav()).hexdigest(),
        "model_revision": REVISION, "elapsed_seconds": 0.2,
    }


def _worker_script(tmp_path, body, *, child=False):
    from adix import owned_process_job

    script = tmp_path / "recognition_fixture.py"
    marker = tmp_path / "recognition-pids.json"
    script.write_text(
        "import hashlib, json, os, subprocess, sys, time\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {str(Path(owned_process_job.__file__).parents[1])!r})\n"
        "from adix.owned_process_job import join_owned_windows_job\n"
        "job = join_owned_windows_job()\n"
        "audio = sys.stdin.buffer.read()\n"
        + (
            "child = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(30)'])\n"
            f"Path({str(marker)!r}).write_text(json.dumps([os.getpid(), child.pid]))\n"
            if child else ""
        )
        + body,
        encoding="utf-8",
    )
    return script, marker


def _patch_worker_spawn(monkeypatch, script):
    original_spawn = asyncio.create_subprocess_exec

    async def fixture_spawn(*_args, **kwargs):
        return await original_spawn(sys.executable, "-I", str(script), **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fixture_spawn)


async def _wait_for_processes(marker):
    for _ in range(200):
        if marker.exists():
            return [psutil.Process(pid) for pid in json.loads(marker.read_text())]
        await asyncio.sleep(0.01)
    raise AssertionError("Controlled recognition worker did not start")


async def _cleanup_processes(processes):
    for process in processes:
        try:
            if process.is_running():
                process.kill()
                await asyncio.to_thread(process.wait, timeout=3)
        except psutil.NoSuchProcess:
            pass


@pytest.mark.anyio
async def test_worker_result_is_bound_to_exact_stdin_audio_without_recording_files(tmp_path, monkeypatch):
    from adix.speech.recognition_service import BackendRecognitionService

    payload = _payload()
    script, _ = _worker_script(tmp_path,
        f"result = {payload!r}\n"
        "assert os.environ['HF_HUB_OFFLINE'] == '1'\n"
        "assert os.environ['TRANSFORMERS_OFFLINE'] == '1'\n"
        "result['audio_sha256'] = hashlib.sha256(audio).hexdigest()\n"
        "print(json.dumps(result), flush=True)\n",
    )
    _patch_worker_spawn(monkeypatch, script)
    service = BackendRecognitionService(assets_path=tmp_path / "model")
    audio = fixture_wav()
    result = await service.transcribe(audio, "en")
    assert result.text == payload["text"]
    assert result.audio_sha256 == hashlib.sha256(audio).hexdigest()
    assert result.language == "en"
    assert not list(tmp_path.rglob("*.wav"))
    assert await service.cancel() is False


@pytest.mark.anyio
@pytest.mark.parametrize("field,value", [
    ("audio_sha256", "0" * 64), ("language", "bn"), ("model_revision", "untrusted"),
    ("text", ""), ("text", "bad\ufffdtext"), ("text", "x" * 4001),
    ("elapsed_seconds", float("nan")), ("elapsed_seconds", -1),
    ("elapsed_seconds", True), ("unexpected_client_transcript", "forged"),
])
async def test_unbound_or_malformed_worker_evidence_is_rejected(tmp_path, monkeypatch, field, value):
    from adix.speech.recognition_service import BackendRecognitionService, RecognitionError

    payload = _payload()
    payload[field] = value
    serialized = json.dumps(payload)
    script, _ = _worker_script(tmp_path, f"print({serialized!r}, flush=True)\n")
    _patch_worker_spawn(monkeypatch, script)
    service = BackendRecognitionService(assets_path=tmp_path / "model")
    with pytest.raises(RecognitionError, match="result|evidence"):
        await service.transcribe(fixture_wav(), "en")


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["cancel", "timeout", "oversized_stdout", "oversized_stderr"])
async def test_recognition_cancellation_and_limits_reap_worker_family(tmp_path, monkeypatch, mode):
    from adix.speech.recognition_service import BackendRecognitionService, RecognitionError

    body = "time.sleep(30)\n"
    if mode == "oversized_stdout":
        body = "sys.stdout.write('x' * 70000); sys.stdout.flush(); time.sleep(30)\n"
    elif mode == "oversized_stderr":
        body = "sys.stderr.write('x' * 10000); sys.stderr.flush(); time.sleep(30)\n"
    script, marker = _worker_script(tmp_path, body, child=True)
    _patch_worker_spawn(monkeypatch, script)
    service = BackendRecognitionService(assets_path=tmp_path / "model", timeout_s=1 if mode == "timeout" else 5)
    operation = asyncio.create_task(service.transcribe(fixture_wav(), "en"))
    processes = []
    try:
        processes = await _wait_for_processes(marker)
        if mode == "cancel":
            assert await service.cancel() is True
            with pytest.raises(asyncio.CancelledError):
                await operation
        else:
            with pytest.raises(RecognitionError, match="limit"):
                await asyncio.wait_for(operation, 8)
        assert all(not process.is_running() for process in processes)
    finally:
        if not operation.done():
            await service.cancel()
        await _cleanup_processes(processes)


@pytest.mark.anyio
async def test_late_spawn_cancellation_cannot_abandon_recognition_process(tmp_path, monkeypatch):
    from adix.speech.recognition_service import BackendRecognitionService

    script, marker = _worker_script(tmp_path, "time.sleep(30)\n", child=True)
    original_spawn = asyncio.create_subprocess_exec
    release = asyncio.Event()

    async def delayed_spawn(*_args, **kwargs):
        process = await original_spawn(sys.executable, "-I", str(script), **kwargs)
        # Read stdin ourselves before exposing the delayed process so the fixture
        # can report its PIDs while service ownership is still in the spawn phase.
        process.stdin.write(fixture_wav())
        await process.stdin.drain()
        process.stdin.close()
        await release.wait()
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", delayed_spawn)
    service = BackendRecognitionService(assets_path=tmp_path / "model")
    operation = asyncio.create_task(service.transcribe(fixture_wav(), "en"))
    processes = []
    try:
        processes = await _wait_for_processes(marker)
        operation.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, 8)
        assert all(not process.is_running() for process in processes)
    finally:
        release.set()
        if not operation.done():
            await service.cancel()
        await _cleanup_processes(processes)


@pytest.mark.anyio
async def test_overlapping_utterance_is_rejected_and_repeat_stop_is_safe(tmp_path, monkeypatch):
    from adix.speech.recognition_service import BackendRecognitionService, RecognitionError

    script, marker = _worker_script(tmp_path, "time.sleep(30)\n", child=True)
    _patch_worker_spawn(monkeypatch, script)
    service = BackendRecognitionService(assets_path=tmp_path / "model")
    operation = asyncio.create_task(service.transcribe(fixture_wav(), "en"))
    processes = []
    try:
        processes = await _wait_for_processes(marker)
        with pytest.raises(RecognitionError, match="already running"):
            await service.transcribe(fixture_wav(), "en")
        stopped = await asyncio.gather(service.cancel(), service.cancel())
        assert any(stopped)
        with pytest.raises(asyncio.CancelledError):
            await operation
        assert all(not process.is_running() for process in processes)
    finally:
        if not operation.done():
            await service.cancel()
        await _cleanup_processes(processes)


def test_changed_pinned_weight_is_rejected_before_engine_import(tmp_path, monkeypatch):
    import builtins
    from adix.speech import config
    from adix.speech.engines import LocalTranscriber

    (tmp_path / "fixture.bin").write_bytes(b"BAD")
    monkeypatch.setattr(config, "FILES", {"fixture.bin": (3, hashlib.sha256(b"PIN").hexdigest())})
    original_import = builtins.__import__

    def no_model_import(name, *args, **kwargs):
        if name == "faster_whisper":
            raise AssertionError("Changed model reached inference import")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_model_import)
    with pytest.raises(ValueError, match="assets missing or changed"):
        LocalTranscriber(tmp_path)


def test_recognition_error_codes_are_controlled_and_preserve_existing_messages():
    from adix.speech.recognition_service import RecognitionError

    assert str(RecognitionError("existing message")) == "existing message"
    assert RecognitionError("existing message").code == "worker_failed"
    assert RecognitionError("existing message", code="PRIVATE-WORKER-CODE").code == "worker_failed"
    assert RecognitionError("existing message", code="resource_exhausted").code == "resource_exhausted"


@pytest.mark.anyio
@pytest.mark.parametrize("failure,expected", [
    ("RuntimeError: mkl_malloc: failed to allocate memory", "resource_exhausted"),
    ("OSError: The paging file is too small (os error 1455)", "resource_exhausted"),
    ("OSError: [WinError 1455] not enough system resources", "resource_exhausted"),
    ("MemoryError: cannot allocate array", "resource_exhausted"),
    ("CUDA out of memory", "resource_exhausted"),
    ("RuntimeError: bad allocation", "resource_exhausted"),
    ("std::bad_alloc", "resource_exhausted"),
    ("warning " * 80 + "RuntimeError: mkl_malloc", "resource_exhausted"),
    ("ValueError: No usable speech recognized.", "no_speech"),
    ("ValueError: Recognition detected an unsupported language; choose Bengali or English.", "unsupported_language"),
    ("ValueError: Unsupported transcription language.", "unsupported_language"),
    ("ValueError: Local Whisper assets missing or changed; run speech setup.", "setup_required"),
    ("ModuleNotFoundError: No module named 'faster_whisper'", "setup_required"),
    ("ImportError: DLL load failed while importing inference", "setup_required"),
    ("RuntimeError: unknown inference failure", "worker_failed"),
])
async def test_worker_failure_has_a_safe_code_and_keeps_bounded_internal_cause(
    tmp_path, monkeypatch, failure, expected,
):
    from adix.speech.recognition_service import BackendRecognitionService, RecognitionError

    private_marker = "PRIVATE-WORKER-DETAIL"
    stderr = f"{failure} {private_marker}"
    script, _ = _worker_script(tmp_path, f"print({stderr!r}, file=sys.stderr, flush=True)\nraise SystemExit(1)\n")
    _patch_worker_spawn(monkeypatch, script)
    service = BackendRecognitionService(assets_path=tmp_path / "model")

    with pytest.raises(RecognitionError, match="Offline recognition worker failed") as caught:
        await service.transcribe(fixture_wav(), "en")

    assert caught.value.code == expected
    assert private_marker not in caught.value.code
    assert str(caught.value).startswith("Offline recognition worker failed: ")
    assert isinstance(caught.value.__cause__, RuntimeError)
    assert private_marker in str(caught.value.__cause__)
    assert len(str(caught.value.__cause__)) <= 8192
    assert await service.cancel() is False


@pytest.mark.anyio
async def test_worker_spawn_failure_has_setup_code_without_exposing_os_details(tmp_path, monkeypatch):
    from adix.speech.recognition_service import BackendRecognitionService, RecognitionError

    async def cannot_spawn(*args, **kwargs):
        raise OSError("PRIVATE-SPAWN-DETAIL")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", cannot_spawn)
    service = BackendRecognitionService(assets_path=tmp_path / "model")
    with pytest.raises(RecognitionError) as caught:
        await service.transcribe(fixture_wav(), "en")

    assert caught.value.code == "setup_required"
    assert "PRIVATE" not in str(caught.value)
    assert "PRIVATE-SPAWN-DETAIL" in str(caught.value.__cause__)


@pytest.mark.anyio
@pytest.mark.parametrize("detected", ["bn", "en", "hi"])
async def test_auto_only_returns_supported_detected_language(tmp_path, monkeypatch, detected):
    from adix.speech.recognition_service import BackendRecognitionService, RecognitionError

    payload = {**_payload(), "language": detected}
    script, _ = _worker_script(tmp_path, f"print({json.dumps(payload)!r}, flush=True)\n")
    _patch_worker_spawn(monkeypatch, script)
    service = BackendRecognitionService(assets_path=tmp_path / "model")
    if detected == "hi":
        with pytest.raises(RecognitionError, match="evidence"):
            await service.transcribe(fixture_wav(), "auto")
    else:
        assert (await service.transcribe(fixture_wav(), "auto")).language == detected
