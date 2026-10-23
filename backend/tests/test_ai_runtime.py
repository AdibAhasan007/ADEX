import asyncio
import subprocess
import sys
import psutil
import pytest
import httpx
from fastapi.testclient import TestClient
from adix.app import create_app
from adix.ai.adapter import LocalModel
from adix.ai.checks import AiChecks
from adix.ai.runtime import ManagedRuntime


def test_owned_runtime_shutdown_does_not_leave_a_model_child_alive():
    program = 'import subprocess,sys,time; child=subprocess.Popen([sys.executable,"-c","import time; time.sleep(30)"]); print(child.pid,flush=True); time.sleep(30)'
    parent = subprocess.Popen(
        [sys.executable, "-c", program],
        stdout=subprocess.PIPE,
        text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    child_id = int(parent.stdout.readline().strip())
    runtime = ManagedRuntime()
    runtime.process = parent
    try:
        asyncio.run(runtime.close())
        assert not psutil.pid_exists(child_id), (
            "Owned model runner was orphaned after runtime shutdown"
        )
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait()
        if psutil.pid_exists(child_id):
            child = psutil.Process(child_id)
            child.kill()
            child.wait(timeout=5)


def test_runtime_is_closed_even_if_ai_shutdown_raises(tmp_path, monkeypatch):
    parent = subprocess.Popen(
        [sys.executable, "-c", "import time;time.sleep(30)"],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    runtime = ManagedRuntime()
    runtime.process = parent

    async def already_started():
        return "managed"

    runtime.start = already_started
    monkeypatch.setattr("adix.app.ManagedRuntime", lambda: runtime)
    checks = AiChecks(
        LocalModel(
            transport=httpx.MockTransport(
                lambda r: httpx.Response(200, json={"version": "test", "models": []})
            )
        ),
        tmp_path / "check.json",
    )

    async def failed_close():
        raise OSError("Simulated report error")

    checks.close = failed_close
    try:
        with pytest.raises(OSError, match="Simulated"):
            with TestClient(create_app(tmp_path / "state.sqlite3", ai_checks=checks)):
                pass
        assert parent.poll() is not None, "Owned runtime leaked when AI shutdown failed"
    finally:
        if parent.poll() is None:
            parent.kill()
            parent.wait()
