"""Conversation TTS boundary tests; controlled workers never run inference."""

import asyncio
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import wave

import psutil
import pytest


def fixture_wav():
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16000)
        writer.writeframes(struct.pack("<h", 4000) * 16000)
    return output.getvalue()


@pytest.mark.anyio
@pytest.mark.parametrize("text,language,gender", [
    ("", "en", "male"), ("x" * 4001, "en", "male"),
    ("fixture", "hi", "male"), ("fixture", "auto", "male"),
    ("fixture", "en", "other"), (None, "en", "male"),
], ids=["empty", "long", "unsupported-language", "unresolved-language", "invalid-gender", "null"])
async def test_invalid_tts_request_does_not_spawn(tmp_path, monkeypatch, text, language, gender):
    from adix.speech.conversation_service import ConversationSpeechService

    async def forbidden(*_args, **_kwargs):
        raise AssertionError("Malformed TTS request spawned a worker")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", forbidden)
    service = ConversationSpeechService()
    with pytest.raises(ValueError):
        await service.synthesize_to_file(text, language, gender, tmp_path / "speech.wav")


@pytest.mark.anyio
async def test_missing_selected_assets_do_not_fall_back_to_another_voice(tmp_path, monkeypatch):
    from adix.speech.conversation_service import ConversationSpeechService, ConversationSpeechError
    from adix.speech import profiles

    target = tmp_path / "result.wav"
    target.write_bytes(fixture_wav())
    service = ConversationSpeechService(timeout_s=10)
    monkeypatch.setattr(profiles, "voice_root", lambda: tmp_path / "missing_voice")
    with pytest.raises(ConversationSpeechError):
        await service.synthesize_to_file("public fixture phrase", "en", "female", target)
    assert not target.exists()
    assert not list(tmp_path.glob("*.pending"))


def test_worker_uses_only_selected_voice_and_binds_request_and_output(tmp_path, monkeypatch):
    from adix.speech import conversation_worker, selected
    from adix.speech.conversation_service import prepare_request

    data = fixture_wav()
    calls = []

    def selected_fixture(text, language, gender, *, required_engine):
        calls.append((text, language, gender, required_engine))
        return data, "Fixture synthesis only"

    monkeypatch.setattr(selected, "synthesize_selected", selected_fixture)
    request = prepare_request("fixture বাংলা", "bn", "female")
    target = tmp_path / "output.pending"
    result = conversation_worker.synthesize_request(request, target)
    assert calls == [("fixture বাংলা", "bn", "female", "vits")]
    assert result["voice"] == "Rashmi"
    assert result["audio_sha256"] == hashlib.sha256(data).hexdigest()
    assert target.read_bytes() == data


def _fixture_worker(tmp_path, body="", *, child=False):
    from adix import owned_process_job

    script, marker = tmp_path / "controlled_tts_worker.py", tmp_path / "tts-pids.json"
    script.write_text(
        "import hashlib, io, json, os, struct, subprocess, sys, time, wave\n"
        "from pathlib import Path\n"
        f"sys.path.insert(0, {str(Path(owned_process_job.__file__).parents[1])!r})\n"
        "from adix.owned_process_job import join_owned_windows_job\n"
        "job = join_owned_windows_job()\n"
        "request = json.loads(sys.stdin.buffer.read())\n"
        "target = Path(sys.argv[1])\n"
        + (
            "child = subprocess.Popen([sys.executable, '-I', '-c', 'import time;time.sleep(30)'])\n"
            f"Path({str(marker)!r}).write_text(json.dumps([os.getpid(), child.pid]))\n"
            if child else ""
        )
        + body,
        encoding="utf-8",
    )
    return script, marker


def _success_body(*, change=""):
    data = fixture_wav()
    return (
        f"data = {data!r}\n"
        "target.write_bytes(data)\n"
        "encoded = json.dumps(request, sort_keys=True, ensure_ascii=True, separators=(',', ':')).encode()\n"
        "result = {'request_sha256': hashlib.sha256(encoded).hexdigest(), 'audio_sha256': hashlib.sha256(data).hexdigest(), "
        "'audio_bytes': len(data), 'language': request['language'], 'gender': request['gender'], "
        "'voice': {'en': {'male':'am_puck','female':'af_heart'},'bn': {'male':'Tapan','female':'Rashmi'}}[request['language']][request['gender']]}\n"
        + change
        + "print(json.dumps(result), flush=True)\n"
    )


def _patch_spawn(monkeypatch, script):
    original = asyncio.create_subprocess_exec
    commands = []

    async def spawn(*args, **kwargs):
        commands.append((args, kwargs))
        return await original(sys.executable, "-I", str(script), args[-1], **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    return commands


async def _wait_processes(marker):
    for _ in range(200):
        if marker.is_file():
            try:
                text = marker.read_text().strip()
                if text:
                    return [psutil.Process(pid) for pid in json.loads(text)]
            except (json.JSONDecodeError, ValueError):
                pass
        await asyncio.sleep(0.01)
    raise AssertionError("Controlled TTS worker did not start")


async def _cleanup_processes(processes):
    for process in processes:
        try:
            if process.is_running():
                process.kill()
                await asyncio.to_thread(process.wait, timeout=3)
        except psutil.NoSuchProcess:
            pass


@pytest.mark.anyio
async def test_success_is_atomic_and_keeps_text_off_command_line(tmp_path, monkeypatch):
    from adix.speech.conversation_service import ConversationSpeechService

    script, _ = _fixture_worker(tmp_path, _success_body())
    commands = _patch_spawn(monkeypatch, script)
    target = tmp_path / "speech.wav"
    result = await ConversationSpeechService().synthesize_to_file("private-ish fixture phrase", "en", "female", target)
    assert result == target
    assert target.read_bytes() == fixture_wav()
    args, kwargs = commands[0]
    assert "private-ish fixture phrase" not in " ".join(args)
    assert "-S" in args
    assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
    assert kwargs["env"]["TRANSFORMERS_OFFLINE"] == "1"
    assert not list(tmp_path.glob("*.pending"))


@pytest.mark.anyio
@pytest.mark.parametrize("change", [
    "result['request_sha256'] = '0' * 64\n",
    "result['audio_sha256'] = '0' * 64\n",
    "result['voice'] = 'unapproved'\n",
    "result['language'] = 'bn'\n",
    "result['audio_bytes'] += 1\n",
    "target.write_bytes(b'not audio')\n",
])
async def test_malformed_or_unbound_output_is_not_published(tmp_path, monkeypatch, change):
    from adix.speech.conversation_service import ConversationSpeechService, ConversationSpeechError

    script, _ = _fixture_worker(tmp_path, _success_body(change=change))
    _patch_spawn(monkeypatch, script)
    target = tmp_path / "speech.wav"
    target.write_bytes(fixture_wav())
    with pytest.raises(ConversationSpeechError):
        await ConversationSpeechService().synthesize_to_file("fixture phrase", "en", "male", target)
    assert not target.exists()
    assert not list(tmp_path.glob("*.pending"))


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["cancel", "timeout", "stdout", "stderr"])
async def test_cancel_deadline_and_output_limits_reap_owned_family(tmp_path, monkeypatch, mode):
    from adix.speech.conversation_service import ConversationSpeechService, ConversationSpeechError

    body = "target.write_bytes(b'partial')\n"
    if mode == "stdout":
        body += "sys.stdout.write('x' * 70000);sys.stdout.flush()\n"
    elif mode == "stderr":
        body += "sys.stderr.write('x' * 10000);sys.stderr.flush()\n"
    body += "time.sleep(30)\n"
    script, marker = _fixture_worker(tmp_path, body, child=True)
    _patch_spawn(monkeypatch, script)
    target = tmp_path / "speech.wav"
    service = ConversationSpeechService(timeout_s=1 if mode == "timeout" else 5)
    operation = asyncio.create_task(service.synthesize_to_file("fixture", "bn", "male", target))
    processes = []
    try:
        processes = await _wait_processes(marker)
        if mode == "cancel":
            assert await service.cancel()
            with pytest.raises(asyncio.CancelledError):
                await operation
        else:
            with pytest.raises(ConversationSpeechError, match="limit"):
                await asyncio.wait_for(operation, 8)
        assert all(not process.is_running() for process in processes)
        assert not target.exists()
        assert not list(tmp_path.glob("*.pending"))
    finally:
        await service.close()
        await _cleanup_processes(processes)


@pytest.mark.anyio
async def test_overlapping_synthesis_is_rejected_before_touching_output(tmp_path, monkeypatch):
    from adix.speech.conversation_service import ConversationSpeechService, ConversationSpeechError

    script, marker = _fixture_worker(tmp_path, "time.sleep(30)\n", child=True)
    _patch_spawn(monkeypatch, script)
    service = ConversationSpeechService()
    operation = asyncio.create_task(service.synthesize_to_file("fixture", "bn", "female", tmp_path / "first.wav"))
    processes = []
    second = tmp_path / "second.wav"
    second.write_bytes(b"preserved")
    try:
        processes = await _wait_processes(marker)
        with pytest.raises(ConversationSpeechError, match="already"):
            await service.synthesize_to_file("fixture", "en", "male", second)
        assert second.read_bytes() == b"preserved"
        assert await service.cancel()
        with pytest.raises(asyncio.CancelledError):
            await operation
    finally:
        await service.close()
        await _cleanup_processes(processes)


@pytest.mark.anyio
async def test_late_spawn_parent_cancellation_cannot_orphan_tts_family(tmp_path, monkeypatch):
    from adix.speech.conversation_service import ConversationSpeechService, encode_request, prepare_request

    script, marker = _fixture_worker(tmp_path, "target.write_bytes(b'partial');time.sleep(30)\n", child=True)
    original = asyncio.create_subprocess_exec
    release = asyncio.Event()

    async def delayed_spawn(*args, **kwargs):
        process = await original(sys.executable, "-I", str(script), args[-1], **kwargs)
        process.stdin.write(encode_request(prepare_request("fixture", "en", "male")))
        await process.stdin.drain()
        process.stdin.close()
        await release.wait()
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", delayed_spawn)
    service = ConversationSpeechService()
    target = tmp_path / "speech.wav"
    operation = asyncio.create_task(service.synthesize_to_file("fixture", "en", "male", target))
    processes = []
    try:
        processes = await _wait_processes(marker)
        operation.cancel()
        await asyncio.sleep(0)
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, 8)
        assert all(not process.is_running() for process in processes)
        assert not target.exists()
        assert not list(tmp_path.glob("*.pending"))
    finally:
        release.set()
        await service.close()
        await _cleanup_processes(processes)


@pytest.mark.anyio
async def test_normal_worker_exit_reaps_descendants_before_audio_publication(tmp_path, monkeypatch):
    from adix.speech.conversation_service import ConversationSpeechService

    script, marker = _fixture_worker(tmp_path, "time.sleep(0.2)\n" + _success_body(), child=True)
    _patch_spawn(monkeypatch, script)
    service = ConversationSpeechService()
    target = tmp_path / "speech.wav"
    operation = asyncio.create_task(service.synthesize_to_file("fixture", "en", "male", target))
    processes = []
    try:
        processes = await _wait_processes(marker)
        assert not target.exists()
        assert await operation == target
        assert all(not process.is_running() for process in processes)
    finally:
        await service.close()
        await _cleanup_processes(processes)


@pytest.mark.anyio
async def test_repeated_stop_does_not_interrupt_in_progress_cleanup(tmp_path, monkeypatch):
    from adix.speech.conversation_service import ConversationSpeechService

    script, marker = _fixture_worker(tmp_path, "time.sleep(30)\n", child=True)
    _patch_spawn(monkeypatch, script)
    service = ConversationSpeechService()
    operation = asyncio.create_task(service.synthesize_to_file("fixture", "bn", "female", tmp_path / "speech.wav"))
    processes = []
    try:
        processes = await _wait_processes(marker)
        results = await asyncio.gather(service.cancel(), service.cancel())
        assert any(results)
        with pytest.raises(asyncio.CancelledError):
            await operation
        assert all(not process.is_running() for process in processes)
        assert await service.cancel() is False
    finally:
        await service.close()
        await _cleanup_processes(processes)


def test_selected_voice_failure_has_no_other_engine_fallback(tmp_path, monkeypatch):
    from adix.speech import conversation_worker, selected
    from adix.speech.conversation_service import prepare_request

    def unavailable(*_args, **_kwargs):
        raise ValueError("selected fixture assets unavailable")

    monkeypatch.setattr(selected, "synthesize_selected", unavailable)
    output = tmp_path / "speech.pending"
    with pytest.raises(ValueError, match="selected fixture"):
        conversation_worker.synthesize_request(prepare_request("fixture", "bn", "male"), output)
    assert not output.exists()
