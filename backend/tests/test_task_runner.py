import asyncio
from pathlib import Path
import pytest

from adix.store import Store
from adix.workspace.manager import WorkspaceManager
from adix.tasks.runner import TaskRunner


@pytest.fixture
def test_env(tmp_path: Path):
    db_path = tmp_path / "test_state.sqlite3"
    workspace_dir = tmp_path / "workspace"
    store = Store(db_path)
    workspace = WorkspaceManager(base_dir=workspace_dir)
    runner = TaskRunner(store=store, workspace=workspace, poll_interval_s=0.05)
    return store, workspace, runner


@pytest.mark.anyio
async def test_task_runner_executes_python_task_to_completion(test_env):
    store, workspace, runner = test_env

    # Create task
    task = store.create_task("Create data calculation script")
    assert task["status"] == "queued"

    # Execute task
    completed_task = await runner.execute_task(task)
    assert completed_task["status"] == "completed"
    assert "Completed successfully" in completed_task["stage"]
    assert "main.py" in completed_task["artifacts"]
    assert "test_main.py" in completed_task["artifacts"]
    assert "manifest.json" in completed_task["artifacts"]

    # Verify artifacts exist in workspace
    project_id = f"{task['id'][:8]}_create_data_calculation_script"
    files = [f.path for f in workspace.list_files(project_id)]
    assert "main.py" in files
    assert "test_main.py" in files
    assert "manifest.json" in files

    # Inspect manifest
    manifest_content = workspace.read_file(project_id, "manifest.json")
    assert '"verified": true' in manifest_content


@pytest.mark.anyio
async def test_task_runner_executes_web_project_task(test_env):
    store, workspace, runner = test_env

    task = store.create_task("Build responsive portfolio web page")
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
        task = store.create_task("Generate math tool script")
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

    task = store.create_task("Long running task to cancel")
    # Cancel task in store before execution
    store.stop(all_tasks=True)

    result = await runner.execute_task(task)
    assert result["status"] == "cancelled"
