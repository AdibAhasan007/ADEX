"""Durable task metadata is dispatch context, never owner authorization."""

import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi.testclient import TestClient

from adix.store import Store
from adix.agent.planner import AgentPlanner
from adix.tasks.runner import TaskRunner
from adix.workspace.manager import WorkspaceManager


def payload():
    return {
        "schema_version": 1, "execution_mode": "agentic", "workflow_kind": "web_draft",
        "source_request_id": "77db8378-13a9-41cb-8ae0-b0830ec201f2",
        "scope_id": "49e7f913-be24-427a-a723-dfb246dc14b9",
        "acceptance_criteria": [{"id": "preview", "description": "Preview the requested draft."}],
        "provider_policy": {
            "policy_version": 1, "mode": "cloud_only", "provider_id": "gemini",
            "model_id": "configured-fixture-model", "cloud_enabled": True,
            "allow_fallback": False, "max_output_tokens": 512,
        },
    }


def spec(value=None):
    from adix.agent.task_spec import parse_task_spec
    return parse_task_spec(payload() if value is None else value)


def test_old_database_migrates_without_promoting_or_losing_tasks(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE tasks (id TEXT PRIMARY KEY,title TEXT NOT NULL,status TEXT NOT NULL,stage TEXT NOT NULL,created_at TEXT NOT NULL)")
        db.execute("INSERT INTO tasks VALUES ('existing','Keep this task','completed','Checked','2026-10-01')")
    store = Store(path)
    old = store.get_task("existing")
    assert old["title"] == "Keep this task" and old["status"] == "completed"
    assert old["execution_mode"] == "legacy" and old["spec"] is None
    assert old["spec_valid"] is True
    with store.connection() as db:
        assert "spec_json" in [row["name"] for row in db.execute("PRAGMA table_info(tasks)")]


def test_agentic_spec_roundtrips_and_survives_restart(tmp_path):
    path = tmp_path / "state.db"
    store = Store(path)
    created = store.create_task("Public web draft", spec=spec())
    assert created["spec"] == payload() and created["execution_mode"] == "agentic"
    restarted = Store(path)
    restored = restarted.get_task(created["id"])
    assert restored["status"] == "interrupted"
    assert restored["spec"] == created["spec"] and restored["spec_valid"]
    assert restarted.tasks()[0]["spec"] == payload()


def test_spec_and_stored_policy_are_independent_of_input_and_response_mutation(tmp_path):
    original = payload()
    checked = spec(original)
    original["provider_policy"]["provider_id"] = "ollama"
    store = Store(tmp_path / "state.db")
    task = store.create_task("Public draft", spec=checked)
    task["spec"]["provider_policy"]["model_id"] = "client-change"
    task["spec"]["acceptance_criteria"].clear()
    assert store.get_task(task["id"])["spec"] == payload()


@pytest.mark.parametrize("change", [
    {"schema_version": 2}, {"schema_version": True}, {"execution_mode": "unrestricted"},
    {"acceptance_criteria": []}, {"scope_id": ""}, {"source_request_id": "client score"},
    {"api_key": "PRIVATE-FIXTURE"},
])
def test_invalid_spec_is_rejected_before_any_insert(tmp_path, change):
    value = {**payload(), **change}
    store = Store(tmp_path / "state.db")
    with pytest.raises(ValueError) as error:
        store.create_task("Denied", spec=spec(value))
    assert "PRIVATE" not in str(error.value)
    assert store.tasks() == []


@pytest.mark.parametrize("change", [
    {"api_key": "PRIVATE-FIXTURE"}, {"mode": "cloud_only", "provider_id": "ollama"},
    {"mode": "local_only", "provider_id": "gemini"}, {"cloud_enabled": False},
    {"policy_version": True}, {"max_output_tokens": 0}, {"cloud_enabled": "true"},
])
def test_invalid_provider_policy_is_not_saved(tmp_path, change):
    value = payload()
    value["provider_policy"].update(change)
    store = Store(tmp_path / "state.db")
    with pytest.raises(ValueError) as error:
        store.create_task("Denied", spec=spec(value))
    assert "PRIVATE" not in str(error.value)
    assert store.tasks() == []


class NoModelWork:
    async def generate(self, _messages):
        raise RuntimeError("Controlled legacy model is unavailable")


@pytest.mark.anyio
async def test_runner_uses_saved_mode_and_goal_even_if_client_dictionary_is_tampered(tmp_path):
    store = Store(tmp_path / "state.db")
    task = store.create_task("Saved agent goal", spec=spec())
    runner = TaskRunner(store, WorkspaceManager(base_dir=tmp_path / "work"), local_model=NoModelWork(), planner=AgentPlanner())
    runner.agent_engine.run_goal = AsyncMock()
    from authority_fixtures import grant_runner_task
    grant_runner_task(runner, task)
    supplied = {**task, "title": "Changed client goal", "spec": None, "execution_mode": "legacy"}
    await runner.execute_task(supplied)
    runner.agent_engine.run_goal.assert_awaited_once()
    assert runner.agent_engine.run_goal.await_args.kwargs["goal"] == "Saved agent goal"


@pytest.mark.anyio
async def test_transient_agentic_flag_cannot_promote_a_saved_legacy_task(tmp_path):
    store = Store(tmp_path / "state.db")
    task = store.create_task("Calculate a numeric result")
    runner = TaskRunner(store, WorkspaceManager(base_dir=tmp_path / "work"), local_model=NoModelWork())
    runner.agent_engine.run_goal = AsyncMock()
    await runner.execute_task({**task, "agentic": True, "mode": "agentic", "spec": payload()})
    runner.agent_engine.run_goal.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize("corrupt", [
    "{not JSON", "null", json.dumps({**payload(), "schema_version": 99}),
    " " * 32_768 + json.dumps(payload()),
], ids=["malformed", "null", "future_version", "oversized_raw"])
async def test_invalid_stored_spec_blocks_before_workspace_or_model_work(tmp_path, corrupt):
    store = Store(tmp_path / "state.db")
    task = store.create_task("Unsafe metadata must not run")
    with store.connection() as db:
        db.execute("UPDATE tasks SET spec_json=? WHERE id=?", (corrupt, task["id"]))
    current = store.get_task(task["id"])
    assert current["spec_valid"] is False and current["execution_mode"] == "invalid"
    root = tmp_path / "work"
    runner = TaskRunner(store, WorkspaceManager(base_dir=root), local_model=NoModelWork())
    runner.agent_engine.run_goal = AsyncMock()
    result = await runner.execute_task(current)
    assert result["status"] == "blocked"
    runner.agent_engine.run_goal.assert_not_awaited()
    assert not list(root.glob("*"))


@pytest.mark.anyio
async def test_unknown_task_id_cannot_create_workspace_or_dispatch(tmp_path):
    store = Store(tmp_path / "state.db")
    root = tmp_path / "work"
    runner = TaskRunner(store, WorkspaceManager(base_dir=root), local_model=NoModelWork())
    runner.agent_engine.run_goal = AsyncMock()
    with pytest.raises(ValueError, match="Task not found"):
        await runner.execute_task({"id": "missing", "title": "Unregistered task", "agentic": True})
    runner.agent_engine.run_goal.assert_not_awaited()
    assert not list(root.glob("*"))


@pytest.fixture
def request_api(tmp_path):
    from adix.app import create_app
    from adix.ai.provider_interface import OperationMode

    app = create_app(tmp_path / "state.db", manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        app.state.owner_profile.enroll("synthetic fixture", embeddings=[[0.1] * 192], sample_count=3)
        app.state.verifier.validate_receipt = Mock(return_value=SimpleNamespace(
            valid=True, receipt=SimpleNamespace(transcript="Backend-bound public goal"), reason="fixture",
        ))
        app.state.ai_settings.mode = OperationMode.CLOUD_ONLY
        app.state.ai_settings.cloud_enabled = True
        app.state.ai_router.select_route = Mock(return_value=("gemini", "server-selected-model", "cloud"))
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        yield app, client, headers


def test_authorized_legacy_api_records_server_policy_not_client_spec(request_api):
    app, client, headers = request_api
    response = client.post("/api/requests", headers=headers, json={
        "text": "Client title", "input_source": "voice", "request_id": payload()["source_request_id"],
        "execution_mode": "agentic", "spec": payload(),
    })
    assert response.status_code == 200, response.text
    task = response.json()["task"]
    assert task["execution_mode"] == "legacy"
    assert task["title"] == "Backend-bound public goal"
    assert task["spec"]["source_request_id"] == payload()["source_request_id"]
    assert task["spec"]["provider_policy"]["model_id"] == "server-selected-model"
    assert task["spec"]["scope_id"] != payload()["scope_id"]
    assert app.state.store.get_task(task["id"])["spec"] == task["spec"]


def test_denied_api_request_cannot_save_client_task_metadata(request_api):
    app, client, headers = request_api
    app.state.verifier.validate_receipt.return_value = SimpleNamespace(valid=False, reason="denied")
    response = client.post("/api/requests", headers=headers, json={
        "text": "Denied", "input_source": "voice", "request_id": payload()["source_request_id"], "spec": payload(),
    })
    assert response.status_code == 403
    assert app.state.store.tasks() == []
    app.state.ai_router.select_route.assert_not_called()


def test_invalid_server_policy_cannot_create_a_task(request_api):
    app, client, headers = request_api
    app.state.ai_router.select_route.return_value = ("ollama", "wrong-mode-model", "local")
    response = client.post("/api/requests", headers=headers, json={
        "text": "Denied", "input_source": "voice", "request_id": payload()["source_request_id"],
    })
    assert response.status_code == 409
    assert app.state.store.tasks() == []
