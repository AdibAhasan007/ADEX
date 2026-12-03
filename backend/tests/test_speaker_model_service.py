"""Controlled speaker-worker protocol/process tests; no biometric acceptance."""

import asyncio
from dataclasses import FrozenInstanceError
import hashlib
import json

import pytest

from test_pinned_speaker_engine import audio_fixture
from test_backend_recognition import _worker_script, _patch_worker_spawn, _wait_for_processes, _cleanup_processes
from adix.owner import model_assets as assets
from adix.owner.model_service import SpeakerModelService
from adix.owned_worker import OwnedWorkerError


def evidence_payload():
    return {"embedding": [0.0625] * 256, "audio_sha256": hashlib.sha256(audio_fixture()).hexdigest(), "provenance": assets.provenance()}


@pytest.mark.anyio
async def test_exact_speaker_evidence_is_immutable_and_has_no_recording_file(tmp_path, monkeypatch):
    payload = evidence_payload()
    script, _ = _worker_script(tmp_path, f"print({json.dumps(payload)!r}, flush=True)\n")
    _patch_worker_spawn(monkeypatch, script)
    service = SpeakerModelService(assets_path=tmp_path / "model.onnx")
    result = await service.extract(audio_fixture())
    assert result.embedding == tuple(payload["embedding"])
    assert result.audio_sha256 == payload["audio_sha256"]
    with pytest.raises(FrozenInstanceError):
        result.audio_sha256 = "forged"
    assert not list(tmp_path.rglob("*.wav"))
    assert not await service.cancel()


@pytest.mark.anyio
@pytest.mark.parametrize("field,value", [
    ("audio_sha256", "0" * 64), ("provenance", {}),
    ("embedding", [0.0625] * 192), ("embedding", [0.0] * 256),
    ("embedding", [float("nan")] * 256), ("embedding", [True] * 256),
    ("client_score", 1.0),
])
async def test_changed_worker_evidence_never_authorizes_or_falls_back(tmp_path, monkeypatch, field, value):
    payload = {**evidence_payload(), field: value}
    script, _ = _worker_script(tmp_path, f"print({json.dumps(payload)!r}, flush=True)\n")
    _patch_worker_spawn(monkeypatch, script)
    service = SpeakerModelService(assets_path=tmp_path / "model.onnx")
    with pytest.raises(OwnedWorkerError):
        await service.extract(audio_fixture())


@pytest.mark.anyio
async def test_missing_asset_fails_in_real_worker_without_native_model(tmp_path):
    with pytest.raises(OwnedWorkerError, match="pinned"):
        await SpeakerModelService(assets_path=tmp_path / "missing.onnx").extract(audio_fixture())


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["cancel", "deadline", "output_limit", "stderr_limit"])
async def test_worker_family_is_reaped_on_stop_or_failure(tmp_path, monkeypatch, mode):
    body = "time.sleep(30)\n"
    if mode == "output_limit":
        body = "sys.stdout.write('x'*40000); sys.stdout.flush(); time.sleep(30)\n"
    if mode == "stderr_limit":
        body = "sys.stderr.write('x'*10000); sys.stderr.flush(); time.sleep(30)\n"
    script, marker = _worker_script(tmp_path, body, child=True)
    _patch_worker_spawn(monkeypatch, script)
    service = SpeakerModelService(assets_path=tmp_path / "model.onnx", timeout_s=1 if mode == "deadline" else 5)
    operation = asyncio.create_task(service.extract(audio_fixture()))
    processes = []
    try:
        processes = await _wait_for_processes(marker)
        if mode == "cancel":
            stopped = await asyncio.gather(service.cancel(), service.cancel())
            assert any(stopped)
            with pytest.raises(asyncio.CancelledError):
                await operation
        else:
            with pytest.raises(OwnedWorkerError):
                await asyncio.wait_for(operation, 8)
        assert all(not process.is_running() for process in processes)
    finally:
        if not operation.done():
            await service.cancel()
        await _cleanup_processes(processes)
