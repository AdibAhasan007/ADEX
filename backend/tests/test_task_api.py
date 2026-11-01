# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.workspace.manager import WorkspaceManager


@pytest.fixture
def test_setup(tmp_path: Path):
    db_path = tmp_path / "state.sqlite3"
    workspace_dir = tmp_path / "workspace"
    workspace = WorkspaceManager(base_dir=workspace_dir)

    app = create_app(
        db_path,
        manage_runtime=False,
        workspace_manager=workspace,
        allow_test_bypass=True,
    )
    with TestClient(app) as client:
        # This module verifies task persistence/listing, not background execution.
        # Keep the real runner alive for lifecycle cleanup while avoiding a race
        # that claims the fixture task before the endpoint assertions read it.
        app.state.task_runner.poll_interval_s = 3600
        yield client, app.state.store, workspace


def auth(client):
    return {"X-Adix-Token": client.get("/api/session").json()["token"]}


def test_list_and_get_tasks(test_setup):
    client, store, _ = test_setup

    # Initially empty
    res = client.get("/api/tasks")
    assert res.status_code == 200
    assert res.json() == []

    # Create task directly in store
    task = store.create_task("Create Python utility")
    res = client.get("/api/tasks")
    assert res.status_code == 200
    tasks = res.json()
    assert len(tasks) == 1
    assert tasks[0]["id"] == task["id"]
    assert tasks[0]["status"] == "queued"
    assert tasks[0]["artifacts"] == []

    # Get specific task
    res_one = client.get(f"/api/tasks/{task['id']}")
    assert res_one.status_code == 200
    assert res_one.json()["title"] == "Create Python utility"

    # Non-existent task
    assert client.get("/api/tasks/non-existent-id").status_code == 404


def test_cancel_task_endpoint(test_setup):
    client, store, _ = test_setup

    task = store.create_task("Task to cancel")
    res = client.post(
        f"/api/tasks/{task['id']}/cancel",
        headers=auth(client),
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "cancelled"
    assert data["stage"] == "Cancelled by user"

    # Verify state in store
    stored = store.get_task(task["id"])
    assert stored["status"] == "cancelled"


def test_task_artifacts_endpoints_and_traversal_prevention(test_setup):
    client, store, workspace = test_setup

    # Create task and add artifacts in workspace
    task = store.create_task("Web prototype")
    project_id = f"{task['id'][:8]}_web_prototype"
    workspace.write_file(project_id, "index.html", "<h1>Hello</h1>")
    workspace.write_file(project_id, "styles.css", "body { color: red; }")

    store.update_task(
        task["id"],
        status="completed",
        stage="Completed successfully",
        artifacts=["index.html", "styles.css"],
        project_id=project_id,
    )

    # List artifacts
    res_list = client.get(f"/api/tasks/{task['id']}/artifacts")
    assert res_list.status_code == 200
    artifacts_data = res_list.json()
    assert artifacts_data["project_id"] == project_id
    paths = [a["path"] for a in artifacts_data["artifacts"]]
    assert "index.html" in paths
    assert "styles.css" in paths

    # Get artifact content
    res_content = client.get(f"/api/tasks/{task['id']}/artifacts/index.html")
    assert res_content.status_code == 200
    assert res_content.json()["content"] == "<h1>Hello</h1>"

    # Attempt path traversal
    res_traversal = client.get(f"/api/tasks/{task['id']}/artifacts/../outside.txt")
    assert res_traversal.status_code in (400, 404)

    # Missing file
    res_missing = client.get(f"/api/tasks/{task['id']}/artifacts/missing.js")
    assert res_missing.status_code == 404
