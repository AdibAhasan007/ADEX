"""Task-runner mobile boundaries use stdlib workers, never native build tools."""

import asyncio
import json
from pathlib import Path
import sys
import time

import pytest
import psutil

from adix.builders import AndroidBuilder, IOSBuilder
from adix.store import Store
from adix.tasks.mobile import run_mobile_worker
from adix.tasks import mobile_worker
from adix.tasks.runner import TaskRunner
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import create_authorized_task


@pytest.fixture
def runner(tmp_path):
    return TaskRunner(Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "workspace"))


@pytest.mark.anyio
@pytest.mark.parametrize("target", ["android", "ios"])
@pytest.mark.parametrize("phase", ["scaffold", "verify"])
async def test_mobile_work_keeps_control_loop_responsive(runner, monkeypatch, target, phase):
    builder = AndroidBuilder if target == "android" else IOSBuilder

    def slow_scaffold(*_args, **_kwargs):
        time.sleep(0.15)
        return ["fixture"]

    def slow_build(*_args, **_kwargs):
        time.sleep(0.15)
        return {"status": "build_failed", "runtime_verification": "fixture not run"}

    monkeypatch.setattr(builder, "scaffold", slow_scaffold)
    if target == "android":
        monkeypatch.setattr(builder, "analyze_project", lambda *_args: {"syntax_valid": True, "analysis_verdict": "fixture"})
        monkeypatch.setattr(builder, "build_apk", slow_build)
    else:
        monkeypatch.setattr(builder, "analyze_package", lambda *_args: {"status": "compatible", "plugin_compatibility": "fixture"})
        monkeypatch.setattr(builder, "build_package", slow_build)
    runner.workspace.write_file("mobile", "pubspec.yaml" if target == "android" else "Package.swift", "fixture")

    # Replacing the process entry point keeps this test safe after isolation is
    # added: no real Flutter, WSL, adb, compiler, SDK or package download can run.
    original_spawn = asyncio.create_subprocess_exec
    result = ["fixture"] if phase == "scaffold" else [False, "fixture not run"]

    async def fixture_spawn(*_args, **kwargs):
        if phase == "scaffold":
            # The parent now stages subprocess output outside the accepted root.
            # Populate only the supplied worker root; never bypass publication.
            fixture = Path(_args[3]) / _args[4] / "fixture"
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.write_text("bounded draft fixture", encoding="utf-8")
        return await original_spawn(
            sys.executable, "-I", "-c", f"import json; print(json.dumps({{'result': {result!r}}}))",
            **kwargs,
        )

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fixture_spawn)
    operation = asyncio.create_task(
        runner._generate_project_files("mobile", f"Build {target} app")
        if phase == "scaffold" else runner._verify_project("mobile")
    )
    started = asyncio.get_running_loop().time()
    await asyncio.sleep(0.01)
    elapsed = asyncio.get_running_loop().time() - started
    await operation
    assert elapsed < 0.14, "A synchronous mobile phase prevented Stop from running"



def _controlled_worker_script(tmp_path, *, delay=30):
    script = tmp_path / "controlled_mobile.py"
    source_path = Path(mobile_worker.__file__).resolve()
    marker = tmp_path / "started.json"
    script.write_text(
        "import importlib.util, json, os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        f"spec = importlib.util.spec_from_file_location('scope', {str(source_path)!r})\n"
        "scope = importlib.util.module_from_spec(spec); spec.loader.exec_module(scope)\n"
        "job = scope._join_owned_windows_job()\n"
        "child = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(30)'])\n"
        f"Path({str(marker)!r}).write_text(json.dumps([os.getpid(), child.pid]))\n"
        f"time.sleep({delay!r})\n"
        "print(json.dumps({'result': [False, 'fixture only']}), flush=True)\n",
        encoding="utf-8",
    )
    return script, marker


async def _wait_for_pids(marker):
    for _ in range(150):
        if marker.exists():
            return [psutil.Process(pid) for pid in json.loads(marker.read_text())]
        await asyncio.sleep(0.01)
    raise AssertionError("Controlled mobile worker did not start")


async def _cleanup_fixture_processes(processes):
    for process in processes:
        try:
            if process.is_running():
                process.kill()
                await asyncio.to_thread(process.wait, timeout=3)
        except psutil.NoSuchProcess:
            pass


@pytest.mark.anyio
@pytest.mark.parametrize("phase", ["scaffold", "verify"])
async def test_cancel_mobile_worker_reaps_parent_and_native_descendant(runner, tmp_path, monkeypatch, phase):
    script, marker = _controlled_worker_script(tmp_path)
    original_spawn = asyncio.create_subprocess_exec

    async def controlled_spawn(*_args, **kwargs):
        return await original_spawn(sys.executable, "-I", str(script), **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", controlled_spawn)
    operation = asyncio.create_task(run_mobile_worker(runner.workspace.base_dir, "mobile", "android", phase))
    processes = []
    try:
        processes = await _wait_for_pids(marker)
        operation.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, 8)
        assert all(not process.is_running() for process in processes)
    finally:
        if not operation.done():
            operation.cancel()
            await asyncio.gather(operation, return_exceptions=True)
        await _cleanup_fixture_processes(processes)


@pytest.mark.anyio
async def test_mobile_worker_timeout_reaps_native_descendant(runner, tmp_path, monkeypatch):
    script, marker = _controlled_worker_script(tmp_path)
    original_spawn = asyncio.create_subprocess_exec

    async def controlled_spawn(*_args, **kwargs):
        return await original_spawn(sys.executable, "-I", str(script), **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", controlled_spawn)
    operation = asyncio.create_task(run_mobile_worker(runner.workspace.base_dir, "mobile", "android", "verify", timeout_s=1))
    processes = []
    try:
        processes = await _wait_for_pids(marker)
        with pytest.raises(RuntimeError, match="exceeded"):
            await asyncio.wait_for(operation, 8)
        assert all(not process.is_running() for process in processes)
    finally:
        if not operation.done():
            operation.cancel()
            await asyncio.gather(operation, return_exceptions=True)
        await _cleanup_fixture_processes(processes)


@pytest.mark.anyio
async def test_mobile_cancel_during_spawn_reaps_late_worker(runner, tmp_path, monkeypatch):
    script, marker = _controlled_worker_script(tmp_path)
    original_spawn = asyncio.create_subprocess_exec
    release = asyncio.Event()
    created = asyncio.Event()

    async def delayed_spawn(*_args, **kwargs):
        process = await original_spawn(sys.executable, "-I", str(script), **kwargs)
        created.set()
        await release.wait()
        return process

    monkeypatch.setattr(asyncio, "create_subprocess_exec", delayed_spawn)
    operation = asyncio.create_task(run_mobile_worker(runner.workspace.base_dir, "mobile", "android", "verify"))
    processes = []
    try:
        await asyncio.wait_for(created.wait(), 2)
        processes = await _wait_for_pids(marker)
        operation.cancel()
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(operation, 8)
        assert all(not process.is_running() for process in processes)
    finally:
        release.set()
        if not operation.done():
            operation.cancel()
            await asyncio.gather(operation, return_exceptions=True)
        await _cleanup_fixture_processes(processes)


@pytest.mark.anyio
async def test_worker_normal_exit_cannot_leave_native_daemon(runner, tmp_path, monkeypatch):
    script, marker = _controlled_worker_script(tmp_path, delay=0.3)
    original_spawn = asyncio.create_subprocess_exec

    async def controlled_spawn(*_args, **kwargs):
        return await original_spawn(sys.executable, "-I", str(script), **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", controlled_spawn)
    operation = asyncio.create_task(run_mobile_worker(runner.workspace.base_dir, "mobile", "android", "verify", timeout_s=2))
    processes = []
    try:
        processes = await _wait_for_pids(marker)
        assert await asyncio.wait_for(operation, 5) == [False, "fixture only"]
        assert all(not process.is_running() for process in processes)
    finally:
        if not operation.done():
            operation.cancel()
            await asyncio.gather(operation, return_exceptions=True)
        await _cleanup_fixture_processes(processes)


def test_windows_wsl_build_stays_unavailable_without_cancellation_adapter(runner, monkeypatch):
    if mobile_worker.os.name != "nt":
        pytest.skip("Windows-to-WSL cancellation boundary")
    monkeypatch.setattr(IOSBuilder, "analyze_package", lambda *_args: {"status": "compatible", "plugin_compatibility": "fixture"})
    monkeypatch.setattr(IOSBuilder, "preflight", lambda: {"ready": True})

    def cannot_start(*_args):
        raise AssertionError("An unowned WSL build was launched")

    monkeypatch.setattr(IOSBuilder, "build_package", cannot_start)
    result = mobile_worker.execute(runner.workspace.base_dir, "mobile", "ios", "verify", "")
    assert result[0] is False
    assert "cancellation" in result[1]


@pytest.mark.anyio
@pytest.mark.parametrize("target, entry", [("android", "pubspec.yaml"), ("ios", "Package.swift")])
async def test_source_worker_scaffold_runs_with_explicit_checkout_import(runner, target, entry):
    # Scaffold only performs local presence checks and writes to tmp_path.
    # In particular, this does not start a native tool or build/download step.
    files = await run_mobile_worker(runner.workspace.base_dir, "source_fixture", target, "scaffold", "Fixture app")
    assert entry in files
    assert runner.workspace.resolve_safe_path("source_fixture", entry).is_file()


@pytest.mark.anyio
async def test_task_stop_waits_for_mobile_cleanup_before_queue_resume(runner, tmp_path, monkeypatch):
    script, marker = _controlled_worker_script(tmp_path)
    original_spawn = asyncio.create_subprocess_exec

    async def controlled_spawn(*_args, **kwargs):
        return await original_spawn(sys.executable, "-I", str(script), **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", controlled_spawn)
    first = create_authorized_task(runner, "Build Android fixture app")
    runner.poll_interval_s = 0.01
    runner.start()
    processes = []
    try:
        processes = await _wait_for_pids(marker)
        runner.cancel_active()
        second = create_authorized_task(runner, "Build web next fixture")
        for _ in range(200):
            if runner.store.get_task(second["id"])["status"] == "completed":
                break
            await asyncio.sleep(0.01)
        assert runner.store.get_task(first["id"])["status"] == "cancelled"
        assert runner.store.get_task(first["id"])["artifacts"] == []
        assert runner.store.get_task(second["id"])["status"] == "completed"
        assert all(not process.is_running() for process in processes)
    finally:
        await runner.stop()
        await _cleanup_fixture_processes(processes)


def test_worker_fails_closed_before_build_when_process_ownership_fails(monkeypatch, capsys):
    def unavailable():
        raise OSError("fixture job ownership unavailable")

    def cannot_execute(*_args):
        raise AssertionError("A builder started without process ownership")

    monkeypatch.setattr(mobile_worker, "_join_owned_windows_job", unavailable)
    monkeypatch.setattr(mobile_worker, "execute", cannot_execute)
    assert mobile_worker.main() == 1
    assert "ownership unavailable" in capsys.readouterr().err


@pytest.mark.anyio
async def test_worker_does_not_reuse_shared_gradle_daemon(runner, monkeypatch):
    original_spawn = asyncio.create_subprocess_exec
    monkeypatch.setenv("GRADLE_USER_HOME", "shared-unowned-cache")
    monkeypatch.setenv("GRADLE_OPTS", "-Xmx512m")

    async def environment_fixture(*_args, **kwargs):
        return await original_spawn(
            sys.executable, "-I", "-c",
            "import json, os; print(json.dumps({'result': [False, json.dumps({key: os.environ[key] for key in ('GRADLE_USER_HOME', 'GRADLE_OPTS')})]}))",
            **kwargs,
        )

    monkeypatch.setattr(asyncio, "create_subprocess_exec", environment_fixture)
    result = await run_mobile_worker(runner.workspace.base_dir, "mobile", "android", "verify")
    environment = json.loads(result[1])
    assert environment["GRADLE_USER_HOME"] == str(runner.workspace.base_dir / "mobile" / ".adix-gradle")
    assert environment["GRADLE_OPTS"] == "-Xmx512m -Dorg.gradle.daemon=false"
