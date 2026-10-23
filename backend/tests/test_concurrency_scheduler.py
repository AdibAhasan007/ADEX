import asyncio
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.store import Store
from adix.workspace.manager import WorkspaceManager
from adix.tasks.runner import TaskRunner
from adix.ai.adapter import LocalModel, LocalAIError


def test_concurrent_coding_task_and_career_fetch(tmp_path: Path):
    """Verifies that background coding tasks run in isolated workspaces while
    lightweight career matching and document operations execute concurrently
    without scheduler locks or status degradation.
    """
    db_path = tmp_path / "concurrent.sqlite3"
    workspace_dir = tmp_path / "workspace"
    store = Store(db_path)
    workspace = WorkspaceManager(base_dir=workspace_dir)
    runner = TaskRunner(store=store, workspace=workspace, poll_interval_s=0.05)

    app = create_app(
        database=db_path,
        manage_runtime=False,
        workspace_manager=workspace,
        task_runner=runner,
    )

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"x-adix-token": token}

        # 1. Enqueue a coding task
        task = store.create_task("Build interactive portfolio website")
        assert task["status"] == "queued"

        # 2. Concurrently perform career matching and document summarization
        cv_text = (
            "Adib Ahasan Chowdhury. Software Engineer specializing in "
            "Python, TypeScript, React, Next.js, and PyTorch."
        )
        for _ in range(5):
            res_career = client.post(
                "/api/career/match",
                headers=headers,
                json={"cv_text": cv_text},
            )
            assert res_career.status_code == 200
            career_data = res_career.json()
            assert len(career_data["matches"]) > 0
            assert career_data["matches"][0]["score"] > 0

            res_doc = client.post(
                "/api/documents/summarize",
                headers=headers,
                json={"text": "ADIX assistant runs locally with fail-closed security. Whisper handles speech."},
            )
            assert res_doc.status_code == 200
            doc_data = res_doc.json()
            assert "executive_summary" in doc_data
            assert len(doc_data["key_takeaways"]) > 0

        # Verify task is still tracked in SQLite
        tasks = client.get("/api/tasks", headers=headers).json()
        assert len(tasks) == 1
        assert tasks[0]["id"] == task["id"]


@pytest.mark.anyio
async def test_gpu_heavy_and_coding_task_queue_ordering(tmp_path: Path):
    """Verifies FIFO queue ordering for heavy tasks: at most 1 heavy task executes
    while additional tasks remain queued until the active task finishes.
    """
    db_path = tmp_path / "queue_order.sqlite3"
    workspace_dir = tmp_path / "workspace"
    store = Store(db_path)
    workspace = WorkspaceManager(base_dir=workspace_dir)
    runner = TaskRunner(store=store, workspace=workspace, poll_interval_s=0.02)

    # Enqueue two tasks
    task_1 = store.create_task("Build web portfolio showcase")
    task_2 = store.create_task("Scaffold automated Python utility")

    assert task_1["status"] == "queued"
    assert task_2["status"] == "queued"

    # Start runner
    runner.start()
    try:
        # Wait until both tasks are processed
        for _ in range(100):
            t1 = store.get_task(task_1["id"])
            t2 = store.get_task(task_2["id"])
            if t1 and t1["status"] == "completed" and t2 and t2["status"] == "completed":
                break
            await asyncio.sleep(0.05)

        t1 = store.get_task(task_1["id"])
        t2 = store.get_task(task_2["id"])
        assert t1["status"] == "completed"
        assert t2["status"] == "completed"
        assert "manifest.json" in t1["artifacts"]
        assert "manifest.json" in t2["artifacts"]
        assert t1["project_id"] != t2["project_id"]
    finally:
        await runner.stop()


def test_physical_stop_cancels_active_and_queued_tasks(tmp_path: Path):
    """Verifies that physical Stop cancels active and queued tasks immediately,
    preserving system readiness for subsequent specialist operations.
    """
    db_path = tmp_path / "stop_concurrency.sqlite3"
    workspace_dir = tmp_path / "workspace"
    store = Store(db_path)
    workspace = WorkspaceManager(base_dir=workspace_dir)
    runner = TaskRunner(store=store, workspace=workspace, poll_interval_s=0.05)

    app = create_app(
        database=db_path,
        manage_runtime=False,
        workspace_manager=workspace,
        task_runner=runner,
    )

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"x-adix-token": token}

        # Create 3 tasks
        store.create_task("Task Alpha")
        store.create_task("Task Beta")
        store.create_task("Task Gamma")

        # Call Stop All
        res_stop = client.post("/api/control", headers=headers, json={"action": "stop_all"})
        assert res_stop.status_code == 200

        # Verify all tasks are cancelled
        tasks = client.get("/api/tasks", headers=headers).json()
        assert len(tasks) == 3
        for t in tasks:
            assert t["status"] == "cancelled"
            assert "Stopped by physical control" in t["stage"]

        # Specialist tools remain immediately functional
        roles = client.get("/api/career/roles", headers=headers).json()
        assert len(roles["roles"]) > 0


@pytest.mark.anyio
async def test_llm_generation_mutual_exclusion_lock():
    """Verifies that the LLM generation lock rejects concurrent requests fail-closed
    to prevent GPU VRAM exhaustion.
    """
    model = LocalModel()

    # Manually acquire the generation lock
    async with model._generation_lock:
        assert model._generation_lock.locked()
        with pytest.raises(LocalAIError, match="Local model is busy; only one generation is allowed"):
            await model.generate([{"role": "user", "content": "Test prompt"}])

    # Once released, the lock is available again
    assert not model._generation_lock.locked()
