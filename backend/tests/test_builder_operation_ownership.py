"""Direct builder operations use owned fixture workers, never real native tools."""

import asyncio
import json
from pathlib import Path
import sys
import time

import psutil
import pytest

from adix.workspace.manager import WorkspaceManager


@pytest.mark.anyio
@pytest.mark.parametrize("target", ["web", "game", "android", "ios"])
async def test_source_scaffold_runs_without_native_build(tmp_path, target):
    from adix.builders.operations import BuilderOperations

    workspace = WorkspaceManager(tmp_path / "workspace")
    operations = BuilderOperations(workspace)
    files = await operations.scaffold(target, "fixture", "Fixture project", "Fixture prompt")
    assert "manifest.json" in files
    assert all((workspace.base_dir / "fixture" / filename).is_file() for filename in files)
    assert await operations.cancel() is False


@pytest.mark.anyio
@pytest.mark.parametrize("bad_id", ["../outside", "bad/name", "bad\\name", "x" * 121])
async def test_invalid_project_is_rejected_before_spawn(tmp_path, monkeypatch, bad_id):
    from adix.builders.operations import BuilderOperations

    async def cannot_spawn(*args, **kwargs):
        pytest.fail("Invalid project started a worker")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", cannot_spawn)
    with pytest.raises(ValueError, match="project"):
        await BuilderOperations(WorkspaceManager(tmp_path / "workspace")).build("android", bad_id)


def worker_script(tmp_path, body, *, child=False):
    import adix.owned_process_job as job

    script = tmp_path / "builder_fixture.py"
    marker = tmp_path / "builder-pids.json"
    script.write_text(
        "import json, os, subprocess, sys, time\nfrom pathlib import Path\n"
        f"sys.path.insert(0, {str(Path(job.__file__).parents[1])!r})\n"
        "from adix.owned_process_job import join_owned_windows_job\n"
        "job = join_owned_windows_job()\n"
        "request = json.loads(sys.stdin.buffer.read())\n"
        + (
            "child = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(30)'])\n"
            f"Path({str(marker)!r}).write_text(json.dumps([os.getpid(), child.pid]))\n"
            if child else ""
        ) + body,
        encoding="utf-8",
    )
    return script, marker


def patch_worker(monkeypatch, script):
    original = asyncio.create_subprocess_exec

    async def spawn(*args, **kwargs):
        return await original(sys.executable, "-I", str(script), **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)


async def wait_for_pids(marker):
    deadline = time.perf_counter() + 5
    while time.perf_counter() < deadline:
        if marker.exists():
            return [psutil.Process(pid) for pid in json.loads(marker.read_text())]
        await asyncio.sleep(0.02)
    raise AssertionError("Fixture worker did not start")


async def cleanup(processes):
    for process in processes:
        try:
            if process.is_running():
                process.kill()
                await asyncio.to_thread(process.wait, timeout=3)
        except psutil.NoSuchProcess:
            pass


@pytest.mark.anyio
async def test_direct_build_cancel_reaps_descendants_and_repeated_stop_is_safe(tmp_path, monkeypatch):
    from adix.builders.operations import BuilderOperations, BuilderOperationError

    script, marker = worker_script(tmp_path, "time.sleep(30)\n", child=True)
    patch_worker(monkeypatch, script)
    operations = BuilderOperations(WorkspaceManager(tmp_path / "workspace"))
    operation = asyncio.create_task(operations.build("android", "fixture"))
    processes = []
    try:
        try:
            processes = await wait_for_pids(marker)
        except AssertionError:
            if operation.done():
                operation.result()
            raise
        with pytest.raises(BuilderOperationError, match="already running"):
            await operations.scaffold("web", "other", "Other", "")
        stopped = await asyncio.gather(operations.cancel(), operations.cancel())
        assert any(stopped)
        with pytest.raises(asyncio.CancelledError):
            await operation
        assert all(not process.is_running() for process in processes)
        assert await operations.cancel() is False
    finally:
        if not operation.done():
            await operations.cancel()
        await cleanup(processes)
