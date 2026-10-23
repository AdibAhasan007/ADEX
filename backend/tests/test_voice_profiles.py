import asyncio
import json
import os
import sys

import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.speech.checks import SpeechChecks
from adix.speech import profiles


def test_selected_runtime_requires_real_packages_including_parler(tmp_path, monkeypatch):
    monkeypatch.setattr(profiles, "voice_root", lambda: tmp_path)
    packages = (
        tmp_path
        / ".venv"
        / (
            "Lib/site-packages"
            if os.name == "nt"
            else f"lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages"
        )
    )
    core = ("torch", "transformers", "faster_whisper", "kokoro_onnx", "espeakng_loader")
    for name in core:
        (packages / name).mkdir(parents=True)
    assert not profiles.runtime_ready(), "Empty package directories are not installed modules"
    for name in (*core, "parler_tts"):
        module = packages / name
        module.mkdir(exist_ok=True)
        (module / "__init__.py").touch()
    assert profiles.runtime_ready()
    (packages / "parler_tts" / "__init__.py").unlink()
    assert not profiles.runtime_ready(), "Bengali synthesis requires parler_tts"


def test_stop_reaps_owned_worker_helper_process(tmp_path):
    import psutil

    async def scenario():
        checks = SpeechChecks(tmp_path / "checks")
        checks.inspect = lambda: {"state": "ready"}
        pid_file = tmp_path / "child.pid"
        child = None
        stopping = None

        async def spawn(*args, **kwargs):
            script = (
                "import subprocess,sys,time,pathlib; "
                "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); "
                f"pathlib.Path({str(pid_file)!r}).write_text(str(p.pid)); time.sleep(60)"
            )
            return await asyncio.create_subprocess_exec(
                sys._base_executable,
                "-c",
                script,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

        checks.spawn = spawn
        try:
            checks.start()
            for _ in range(150):
                if pid_file.exists():
                    break
                await asyncio.sleep(0.01)
            child = psutil.Process(int(pid_file.read_text()))
            stopping = asyncio.create_task(checks.cancel())
            # A helper inheriting the worker's pipes must not make Stop wait for its lifetime.
            await asyncio.wait_for(asyncio.shield(stopping), timeout=5)
            assert not child.is_running(), "Stop left an owned helper process alive"
        finally:
            if child is not None and child.is_running():
                child.kill()
                child.wait(timeout=3)
            if stopping is not None:
                await asyncio.wait_for(asyncio.shield(stopping), timeout=5)
            await checks.close()

    asyncio.run(scenario())


def test_profile_save_restart_and_running_guard(tmp_path):
    path = tmp_path / "state.sqlite3"
    with TestClient(create_app(path, manage_runtime=False)) as client:
        token = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        assert client.get("/api/snapshot").json()["settings"]["voice_gender"] == "male"
        saved = client.patch("/api/settings", headers=token, json={"voice_gender": "female"})
        assert saved.status_code == 200
        assert saved.json()["voice_gender"] == "female"
        assert (
            client.patch(
                "/api/settings", headers=token, json={"voice_gender": "../voice"}
            ).status_code
            == 422
        )
        client.app.state.speech.check["state"] = "running"
        assert (
            client.patch("/api/settings", headers=token, json={"voice_gender": "male"}).status_code
            == 409
        )
        assert client.get("/api/snapshot").json()["settings"]["voice_gender"] == "female"
    with TestClient(create_app(path, manage_runtime=False)) as client:
        state = client.get("/api/snapshot").json()
        assert state["settings"]["voice_gender"] == "female"
        assert state["voice"]["capturing"] is False


def test_selected_gender_is_captured_and_forwarded_to_worker(tmp_path):
    async def scenario():
        checks = SpeechChecks(tmp_path)
        checks.inspect = lambda: {"state": "ready"}
        calls = []

        class Process:
            returncode = 0

            async def communicate(self):
                return json.dumps(
                    {"results": [{"id": x} for x in ("bn", "en")]}
                ).encode(), b""

        async def spawn(*args, **kwargs):
            calls.append((args, kwargs))
            return Process()

        checks.spawn = spawn
        with pytest.raises(ValueError):
            checks.start("invalid")
        checks.start("female")
        await checks.task
        assert checks.check["voice_gender"] == "female"
        assert calls[0][0][-1] == "female"
        assert "Voice" in calls[0][1]["env"]["PYTHONPATH"]
        assert ".venv" in calls[0][1]["env"]["PYTHONPATH"]
        assert "-S" in calls[0][0]
        assert checks.check["state"] == "completed"

    asyncio.run(scenario())
