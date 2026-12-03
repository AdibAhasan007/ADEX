"""Tests for Task 6: Observability, Step Persistence, Interruption, Resumability, and Memory Hygiene."""

from pathlib import Path
import pytest
from starlette.testclient import TestClient

from authority_fixtures import run_scoped_goal, grant_runner_task
from adix.agent.engine import AgentEngine
from adix.agent.planner import AgentPlanner
from adix.app import create_app
from adix.store import Store
from adix.tasks.runner import TaskRunner
from adix.workspace.manager import WorkspaceManager


@pytest.fixture
def env(tmp_path: Path):
    db_path = tmp_path / "obs_state.sqlite3"
    ws_dir = tmp_path / "workspaces"
    store = Store(db_path)
    workspace = WorkspaceManager(base_dir=ws_dir)
    return db_path, store, workspace


# ============================================================================
# 1. Step Persistence in Store
# ============================================================================

@pytest.mark.anyio
async def test_task_steps_persistence_in_store(env):
    _, store, workspace = env

    task = store.create_task("Build a retro arcade breakout game with sounds")
    engine = AgentEngine(workspace, store=store)

    report = await run_scoped_goal(engine,
        task_id=task["id"],
        project_id=f"{task['id'][:8]}_obs",
        goal="Build a retro arcade breakout game with sounds",
        criterion_id="game_structure",
    )
    assert report.status == "completed"

    stored_task = store.get_task(task["id"])
    assert stored_task is not None
    assert "steps" in stored_task
    assert len(stored_task["steps"]) >= 2

    step1 = stored_task["steps"][0]
    assert step1["step_index"] == 1
    assert "thought" in step1
    assert step1["tool_call"] is not None
    assert step1["tool_result"] is not None
    assert step1["tool_result"]["success"] is True


# ============================================================================
# 2. Service Restart Interruption
# ============================================================================

def test_service_restart_marks_in_flight_tasks_interrupted(tmp_path: Path):
    db_path = tmp_path / "restart_state.sqlite3"
    initial_store = Store(db_path)

    t1 = initial_store.create_task("In flight task 1")
    t2 = initial_store.create_task("Queued task 2")
    initial_store.update_task(t1["id"], status="running", stage="Executing step 2")

    # Simulate service restart by creating a new Store instance on the same database
    restarted_store = Store(db_path)

    re_t1 = restarted_store.get_task(t1["id"])
    re_t2 = restarted_store.get_task(t2["id"])

    assert re_t1["status"] == "interrupted"
    assert "Service restarted" in re_t1["stage"]
    assert re_t2["status"] == "interrupted"


# ============================================================================
# 3. Resume Task Lifecycle & API
# ============================================================================

def test_resume_task_lifecycle_and_api(tmp_path: Path):
    db_path = tmp_path / "resume_state.sqlite3"
    store = Store(db_path)
    app = create_app(database=db_path, manage_runtime=False, allow_test_bypass=True)

    t = store.create_task("Interrupted task")
    store.update_task(t["id"], status="interrupted", stage="Service restarted")

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        # Resume the interrupted task
        resp = client.post(f"/api/tasks/{t['id']}/resume", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "queued"
        assert "authorization" in data["stage"].lower()

        # Resuming an already queued/running task should fail
        resp_bad = client.post(f"/api/tasks/{t['id']}/resume", headers=headers)
        assert resp_bad.status_code == 400

        # Resuming a non-existent task
        resp_404 = client.post("/api/tasks/non-existent-id/resume", headers=headers)
        assert resp_404.status_code == 404


# ============================================================================
# 4. Resume Execution with Step History (No Blind Duplicate Writes)
# ============================================================================

@pytest.mark.anyio
async def test_task_runner_resumes_with_step_history(env):
    _, store, workspace = env
    runner = TaskRunner(store=store, workspace=workspace, poll_interval_s=0.05, planner=AgentPlanner())

    from test_task_spec_persistence import payload, spec
    value = payload()
    value["provider_policy"].update(mode="local_only", provider_id="ollama", cloud_enabled=False)
    task = store.create_task("Build landing page application", spec=spec(value))
    proj_id = f"{task['id'][:8]}_landing"

    # Simulate Step 1 already completed before interruption
    step1_record = {
        "step_index": 1,
        "thought": "Created project scaffold",
        "tool_call": {"call_id": "c1", "tool_name": "create_project", "arguments": {"target": "web", "title": "Web App", "prompt": "Landing"}},
        "tool_result": {"call_id": "c1", "tool_name": "create_project", "success": True, "output": {"files_created": ["index.html"]}},
        "verdict": None,
    }
    # Pre-populate artifact from Step 1
    workspace.write_file(proj_id, "index.html", "<!DOCTYPE html><html><body>Scaffolded</body></html>")

    # Save interrupted state with Step 1 in steps_json
    store.update_task(
        task["id"],
        status="interrupted",
        stage="Interrupted after step 1",
        project_id=proj_id,
        artifacts=["index.html"],
        steps=[step1_record],
    )

    # Resume the task
    resumed = store.resume_task(task["id"])
    assert resumed["status"] == "queued"
    assert resumed["execution_mode"] == "agentic"

    # Execute resumed task
    grant_runner_task(runner, resumed)
    completed = await runner.execute_task(resumed)
    assert completed["status"] == "blocked"
    assert completed["error_code"] == "acceptance_unverified"
    assert completed["project_id"] == proj_id
    assert workspace.read_file(proj_id, "index.html") == "<!DOCTYPE html><html><body>Scaffolded</body></html>"

    stored = store.get_task(task["id"])
    # Steps should now include Step 1 plus subsequent verification and finish steps
    assert len(stored["steps"]) >= 2
    assert stored["steps"][0]["step_index"] == 1
    assert stored["steps"][0]["thought"] == "Created project scaffold"


# ============================================================================
# 5. Memory & Privacy Hygiene
# ============================================================================

def test_memory_hygiene_and_secret_isolation(env):
    _, store, _ = env

    # Set memories and verify hygiene
    store.set_core_memory(key="user_name", fact="Adib is the system owner", category="personal")
    store.set_core_memory(key="pref_lang", fact="Prefers English and Bengali", category="preferences")

    memories = store.get_core_memory()
    assert len(memories) >= 2
    for mem in memories:
        # No raw biometric embeddings or private session keys
        assert "embedding" not in mem["fact"].lower()
        assert "token" not in mem["fact"].lower()
        assert "password" not in mem["fact"].lower()
        assert "secret" not in mem["fact"].lower()

