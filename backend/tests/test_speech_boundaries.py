import asyncio
import sys
import uuid

import pytest

from adix.speech.checks import SpeechChecks
from adix.speech.config import validate_weights


def test_corrupt_or_partial_weights_never_report_ready(tmp_path):
    for name in ("config.json", "model.bin", "tokenizer.json", "vocabulary.txt"):
        (tmp_path / name).write_bytes(b"partial")
    assert validate_weights(tmp_path) is False


def test_missing_assets_start_fails_without_a_worker(tmp_path):
    async def scenario():
        checks = SpeechChecks(tmp_path)
        checks.inspect = lambda: {"state": "setup_needed"}
        checks.start()
        await checks.task
        assert checks.check["state"] == "failed"
        assert checks.process is None
        assert not (tmp_path / "previews").exists()

    asyncio.run(scenario())


def test_worker_failure_preserves_service_and_next_run_can_start(tmp_path):
    async def scenario():
        checks = SpeechChecks(tmp_path)
        checks.inspect = lambda: {"state": "ready"}

        async def spawn(*args, **kwargs):
            return await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                "raise SystemExit(7)",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

        checks.spawn = spawn
        checks.start()
        await checks.task
        assert checks.check["state"] == "failed"
        assert checks.process is None
        checks.start()
        await checks.task
        assert checks.check["state"] == "failed"

    asyncio.run(scenario())


def test_audio_delivery_is_bound_to_completed_current_run_and_fixed_language(tmp_path):
    checks = SpeechChecks(tmp_path)
    run_id = str(uuid.uuid4())
    directory = tmp_path / "previews" / run_id
    directory.mkdir(parents=True)
    (directory / "bn.wav").write_bytes(b"fixed synthetic preview")
    checks.check = {"id": run_id, "state": "running", "results": []}
    with pytest.raises(ValueError):
        checks.audio_path(run_id, "bn")
    checks.check["state"] = "completed"
    assert checks.audio_path(run_id, "bn") == directory / "bn.wav"
    for bad_id, language in [(run_id, "../private"), (str(uuid.uuid4()), "bn"), ("..", "bn")]:
        with pytest.raises(ValueError):
            checks.audio_path(bad_id, language)
    checks.remove_previous_audio()
    assert not directory.exists()


def test_worker_deadline_terminates_process_and_releases_service(tmp_path, monkeypatch):
    from adix.speech import checks as module

    monkeypatch.setattr(module, "WORKER_TIMEOUT_SECONDS", 0.05, raising=False)

    async def scenario():
        checks = SpeechChecks(tmp_path)
        checks.inspect = lambda: {"state": "ready"}
        processes = []

        async def spawn(*args, **kwargs):
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                "import time; time.sleep(60)",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            processes.append(process)
            return process

        checks.spawn = spawn
        checks.start()
        try:
            await asyncio.wait_for(asyncio.shield(checks.task), 1)
            assert checks.check["state"] == "failed"
            assert "timed out" in checks.check["stage"]
            assert processes[0].returncode is not None
        finally:
            await checks.close()

    asyncio.run(scenario())
