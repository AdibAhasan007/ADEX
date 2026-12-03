"""Only fresh observed acceptance criteria can complete an engine task."""

from unittest.mock import AsyncMock

import pytest

from adix.agent.contracts import BlockDecision, FinishDecision
from adix.agent.engine import AgentEngine
from adix.agent.planner import AgentPlanner
from adix.store import Store
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import scoped_authority
from test_agent_loop import MockModelAdapter
from test_task_spec_persistence import payload, spec


def execution(tmp_path, responses=None):
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    value = payload()
    value["acceptance_criteria"] = [{"id": "web_structure", "description": "Check the created draft's local HTML and assets."}]
    task = store.create_task("Build a public web draft", spec=spec(value))
    _, authority = scoped_authority(workspace, task_id=task["id"], project_id="project_fixture",
                                    goal=task["title"], task_spec=task["spec"], store=store)
    engine = AgentEngine(workspace, store=store, planner=AgentPlanner(model_adapter=MockModelAdapter(responses)) if responses else None)
    return store, workspace, task, authority, engine


@pytest.mark.anyio
async def test_planner_block_remains_blocked_even_when_a_file_exists(tmp_path):
    store, workspace, task, authority, engine = execution(tmp_path)
    workspace.write_file(authority.project_id, "existing.html", "Unrelated")
    engine.planner.plan_next_step = AsyncMock(return_value=BlockDecision("No browser verifier is available."))
    report = await engine.run_goal(task["id"], authority.project_id, task["title"], authority=authority)
    assert report.status == "blocked" and report.error_code == "planner_blocked"
    assert store.get_task(task["id"])["status"] == "blocked"
    assert report.verification_records == []


@pytest.mark.anyio
async def test_finish_and_existing_file_without_owned_checks_cannot_complete(tmp_path):
    store, workspace, task, authority, engine = execution(tmp_path)
    workspace.write_file(authority.project_id, "index.html", "<!doctype html><html><head><title>Other</title></head><body>Old</body></html>")
    engine.planner.plan_next_step = AsyncMock(return_value=FinishDecision("I claim success"))
    report = await engine.run_goal(task["id"], authority.project_id, task["title"], authority=authority)
    assert report.status == "blocked" and report.error_code == "acceptance_unverified"
    assert report.verification_records and not any(record.passed for record in report.verification_records)
    assert store.get_task(task["id"])["verification_records"][0]["passed"] is False


@pytest.mark.anyio
async def test_current_gateway_effect_and_structural_check_persist_honest_evidence(tmp_path):
    store, workspace, task, authority, engine = execution(tmp_path, [
        {"thought": "Draft", "tool": "create_project", "arguments": {"target": "web", "title": "Public draft", "prompt": "Build a public web draft"}},
        {"thought": "Check local structure", "tool": "verify_project", "arguments": {"target": "web"}},
        {"action": "finish", "verdict": "Draft structure checked", "evidence": ["invented proof"]},
    ])
    report = await engine.run_goal(task["id"], authority.project_id, task["title"], authority=authority)
    assert report.status == "completed" and all(record.passed for record in report.verification_records)
    assert "invented proof" not in report.evidence
    saved = store.get_task(task["id"])
    assert saved["verification_records"][0]["attempt_id"] == authority.source_request_id
    summary = saved["verification_records"][0]["summary"]
    assert "runtime" in summary and "untested" in summary
    assert "index.html" in saved["verification_records"][0]["artifact_digests"]


@pytest.mark.anyio
async def test_lease_loss_at_final_commit_cannot_return_completed_report(tmp_path, monkeypatch):
    import time
    store, workspace, task, authority, engine = execution(tmp_path, [
        {"tool": "create_project", "arguments": {"target": "web", "title": "Public draft", "prompt": "Build public draft"}},
        {"tool": "verify_project", "arguments": {"target": "web"}},
        {"action": "finish", "verdict": "Structure checked"},
    ])
    original_update = store.update_task
    def expire_at_commit(task_id, **updates):
        if updates["status"] == "completed":
            store.expire_task_leases(now=time.time() + 1000)
        return original_update(task_id, **updates)
    monkeypatch.setattr(store, "update_task", expire_at_commit)
    report = await engine.run_goal(task["id"], authority.project_id, task["title"], authority=authority)
    assert store.get_task(task["id"])["status"] == "interrupted"
    assert report.status == "interrupted" and report.error_code == "lease_expired"
