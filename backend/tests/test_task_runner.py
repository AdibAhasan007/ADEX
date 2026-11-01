from authority_fixtures import create_authorized_task
import asyncio
import json
from pathlib import Path
import pytest

from adix.store import Store
from adix.workspace.manager import WorkspaceManager
from adix.tasks.runner import TaskRunner


class FixtureCodeModel:
    async def generate(self, _messages):
        return {"text": json.dumps({
            "main_py": "def total(values):\n    return sum(values)\n",
            "test_py": "from main import total\ndef test_total():\n    assert total([1,2,3]) == 6\n    assert total([]) == 0\n",
        }), "truncated": False}


@pytest.fixture
def test_env(tmp_path: Path):
    db_path = tmp_path / "test_state.sqlite3"
    workspace_dir = tmp_path / "workspace"
    store = Store(db_path)
    workspace = WorkspaceManager(base_dir=workspace_dir)
    runner = TaskRunner(store=store, workspace=workspace, poll_interval_s=0.05, local_model=FixtureCodeModel())
    return store, workspace, runner


@pytest.mark.anyio
async def test_python_source_generation_remains_diagnostic_without_executing_code(test_env):
    store, workspace, runner = test_env
    files = await runner._generate_python_project("diagnostic_source", "Create data calculation script")
    assert files == ["main.py", "test_main.py", "README.md"]
    assert "sum(values)" in workspace.read_file("diagnostic_source", "main.py")
    assert "total([1,2,3]) == 6" in workspace.read_file("diagnostic_source", "test_main.py")
    # This proves bounded source generation, not execution in a user-safe sandbox.
    assert store.tasks() == []


@pytest.mark.anyio
async def test_direct_python_verifier_cannot_spawn_generated_tests_on_host(test_env, monkeypatch):
    from unittest.mock import AsyncMock
    store, workspace, runner = test_env
    workspace.write_file("isolated_only", "test_main.py", "def test_public_fixture():\n    assert True\n")
    original = workspace.read_file("isolated_only", "test_main.py")
    spawn = AsyncMock(side_effect=AssertionError("Generated verification cannot execute on host"))
    monkeypatch.setattr(asyncio, "create_subprocess_exec", spawn)
    result, reason = await runner._verify_project("isolated_only")
    assert result is False and "execution_sandbox_required" in reason
    spawn.assert_not_awaited()
    assert workspace.read_file("isolated_only", "test_main.py") == original
    assert store.tasks() == []


@pytest.mark.anyio
async def test_task_runner_executes_web_project_task(test_env):
    store, workspace, runner = test_env

    task = create_authorized_task(runner, "Build responsive portfolio web page")
    completed_task = await runner.execute_task(task)

    assert completed_task["status"] == "completed"
    assert "index.html" in completed_task["artifacts"]
    assert "styles.css" in completed_task["artifacts"]
    assert "app.js" in completed_task["artifacts"]

    project_id = completed_task["project_id"]
    assert project_id is not None
    html = workspace.read_file(project_id, "index.html")
    assert "<!DOCTYPE html>" in html
    assert "Build responsive portfolio web page" in html


@pytest.mark.anyio
async def test_task_runner_polling_loop(test_env):
    store, workspace, runner = test_env

    runner.start()
    try:
        # Create queued task
        task = create_authorized_task(runner, "Build public web utility")
        # Wait for runner to pick up and complete
        for _ in range(50):
            await asyncio.sleep(0.1)
            t = store.get_task(task["id"])
            if t and t["status"] == "completed":
                break

        updated = store.get_task(task["id"])
        assert updated is not None
        assert updated["status"] == "completed"
        assert len(updated["artifacts"]) >= 3
    finally:
        await runner.stop()


@pytest.mark.anyio
async def test_task_runner_cancellation(test_env):
    store, workspace, runner = test_env

    task = create_authorized_task(runner, "Long running task to cancel")
    # Cancel task in store before execution
    store.stop(all_tasks=True)

    result = await runner.execute_task(task)
    assert result["status"] == "cancelled"


@pytest.mark.anyio
async def test_cancel_during_verification_never_writes_completion_manifest(test_env, monkeypatch):
    store, workspace, runner = test_env
    verifying = asyncio.Event()
    release = asyncio.Event()
    scaffold_manifest = []

    async def verify(_project_id):
        scaffold_manifest.append(workspace.read_file(_project_id, "manifest.json"))
        verifying.set()
        await release.wait()
        return True, "verification finished after Stop"

    monkeypatch.setattr(runner, "_verify_project", verify)
    task = create_authorized_task(runner, "Build web cancellation fixture")
    execution = asyncio.create_task(runner.execute_task(task))
    await asyncio.wait_for(verifying.wait(), 2)
    runner.cancel_active()
    release.set()
    result = await execution
    assert result["status"] == "cancelled"
    assert store.get_task(task["id"])["status"] == "cancelled"
    assert workspace.read_file(result["project_id"], "manifest.json") == scaffold_manifest[0]


@pytest.mark.anyio
async def test_stop_cancels_active_child_and_queue_can_resume(test_env, monkeypatch):
    store, _workspace, runner = test_env
    verifying = asyncio.Event()
    cancelled = asyncio.Event()

    async def verify(_project_id):
        verifying.set()
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.set()

    monkeypatch.setattr(runner, "_verify_project", verify)
    first = create_authorized_task(runner, "Build web interrupted fixture")
    runner.start()
    try:
        await asyncio.wait_for(verifying.wait(), 2)
        runner.cancel_active()
        await asyncio.wait_for(cancelled.wait(), 1)
        assert store.get_task(first["id"])["status"] == "cancelled"

        async def valid(_project_id):
            return True, "subsequent verification"

        monkeypatch.setattr(runner, "_verify_project", valid)
        second = create_authorized_task(runner, "Build web next fixture")
        for _ in range(50):
            if store.get_task(second["id"])["status"] == "completed":
                break
            await asyncio.sleep(0.02)
        assert store.get_task(second["id"])["status"] == "completed"
    finally:
        await runner.stop()


@pytest.mark.parametrize("terminal", ["cancelled", "interrupted"])
def test_late_store_updates_cannot_resurrect_stopped_task(test_env, terminal):
    store, _workspace, _runner = test_env
    task = store.create_task("stopped update fixture")
    store.update_task(task["id"], status=terminal, stage="Stopped")
    for status in ("running", "completed", "failed"):
        result = store.update_task(task["id"], status=status, stage="Late worker result", artifacts=["late.txt"])
        assert result["status"] == terminal
        assert result["stage"] == "Stopped"
        assert result["artifacts"] == []


@pytest.mark.anyio
async def test_repeated_stop_does_not_interrupt_child_cleanup(test_env, monkeypatch):
    store, _workspace, runner = test_env
    verifying = asyncio.Event()
    cleaning = asyncio.Event()
    release = asyncio.Event()
    cleaned = asyncio.Event()

    async def verify(_project_id):
        verifying.set()
        try:
            await asyncio.Event().wait()
        finally:
            cleaning.set()
            await release.wait()
            cleaned.set()

    monkeypatch.setattr(runner, "_verify_project", verify)
    create_authorized_task(runner, "Build web repeat stop")
    runner.start()
    try:
        await asyncio.wait_for(verifying.wait(), 2)
        runner.cancel_active()
        await asyncio.wait_for(cleaning.wait(), 1)
        for _ in range(3):
            runner.cancel_active()
        await asyncio.sleep(0)
        release.set()
        await asyncio.wait_for(cleaned.wait(), 1)
    finally:
        release.set()
        await runner.stop()
