import asyncio
import importlib
import json
import sys

import pytest
from fastapi.testclient import TestClient

from adix.app import create_app


def service(tmp_path):
    return importlib.import_module("adix.speech.checks").SpeechChecks(tmp_path / "speech")


def test_stopped_worker_is_gone_and_second_run_is_not_affected(tmp_path):
    async def scenario():
        checks = service(tmp_path)

        # Real harmless worker tests lifecycle without loading a model in unit tests.
        async def spawn(*args, **kwargs):
            return await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                "import time; time.sleep(60)",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

        checks.spawn = spawn
        checks.inspect = lambda: {"state": "ready"}
        checks.start()
        with pytest.raises(ValueError, match="running"):
            checks.start()
        for _ in range(100):
            if checks.process:
                break
            await asyncio.sleep(0.01)
        process = checks.process
        assert process is not None
        assert await checks.cancel()
        assert process.returncode is not None
        assert checks.snapshot()["check"]["state"] == "cancelled"
        assert not await checks.cancel()
        checks.start()
        assert checks.snapshot()["check"]["state"] == "running"
        await checks.close()

    asyncio.run(scenario())


def test_cancel_during_spawn_cleans_up_late_process(tmp_path):
    async def scenario():
        checks = service(tmp_path)
        processes = []
        entered = asyncio.Event()

        async def spawn(*args, **kwargs):
            entered.set()
            await asyncio.sleep(0.05)
            p = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                "import time; time.sleep(60)",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            processes.append(p)
            return p

        checks.spawn = spawn
        checks.inspect = lambda: {"state": "ready"}
        checks.start()
        await entered.wait()
        await checks.cancel()
        assert processes[0].returncode is not None

    asyncio.run(scenario())


def test_simultaneous_stop_requests_cannot_interrupt_worker_cleanup(tmp_path):
    async def scenario():
        checks = service(tmp_path)
        processes = []
        entered = asyncio.Event()

        async def spawn(*args, **kwargs):
            process = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                "import time; time.sleep(60)",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            processes.append(process)
            entered.set()
            await asyncio.sleep(0.1)
            return process

        checks.spawn = spawn
        checks.inspect = lambda: {"state": "ready"}
        checks.start()
        await entered.wait()
        try:
            first = asyncio.create_task(checks.cancel())
            await asyncio.sleep(0.01)
            second = asyncio.create_task(checks.cancel())
            await asyncio.gather(first, second)
            assert processes[0].returncode is not None
        finally:
            for process in processes:
                if process.returncode is None:
                    process.kill()
                    await process.communicate()

    asyncio.run(scenario())


def test_persistence_failure_does_not_break_stop_and_restart_does_not_replay(tmp_path):
    checks = service(tmp_path)
    checks.root.mkdir(parents=True)
    checks.report_path.write_text(json.dumps({"state": "running", "id": "old", "results": []}))
    assert service(tmp_path).snapshot()["check"]["state"] == "interrupted"
    checks.report_path = checks.root  # A directory cannot be a report file.
    checks.persist()
    assert checks.snapshot()["check"]["storage_error"]


def test_speech_api_never_accepts_custom_text_audio_or_owner_claims(tmp_path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False)) as client:
        token = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        assert client.get("/api/speech/status").status_code == 200
        assert client.post("/api/speech/checks", json={}).status_code == 403
        for payload in ({"text": "hello"}, {"audio": "base64"}, {"owner_verified": True}):
            assert client.post("/api/speech/checks", headers=token, json=payload).status_code == 422
        assert client.get("/api/speech/audio/anything/bn").status_code == 404
        assert (
            client.post("/api/requests", headers=token, json={"owner_verified": True}).status_code
            == 403
        )
        assert client.get("/api/snapshot").json()["voice"]["capturing"] is False
