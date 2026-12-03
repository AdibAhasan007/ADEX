"""A saved task or client-provided fields cannot authorize workspace effects."""

import asyncio
from dataclasses import FrozenInstanceError, replace
from unittest.mock import AsyncMock

import pytest

from adix.agent.contracts import AgentAuthority, FinishDecision, ToolCall, ToolDecision
from adix.agent.engine import AgentEngine
from adix.agent.tools import ToolGateway
from adix.store import Store
from adix.tasks.runner import TaskRunner
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import scoped_authority, grant_runner_task
from test_task_spec_persistence import spec


@pytest.mark.anyio
@pytest.mark.parametrize("agentic", [False, True])
async def test_runner_denies_missing_authority_before_model_or_workspace(tmp_path, agentic):
    store = Store(tmp_path / "state.db")
    workspace = WorkspaceManager(tmp_path / "work")
    task = store.create_task("Build a public web draft", spec=spec() if agentic else None)
    runner = TaskRunner(store, workspace)
    runner.agent_engine.run_goal = AsyncMock(side_effect=AssertionError("No model dispatch"))
    result = await runner.execute_task({**task, "owner_score": 1, "verified": True, "authority": {"token": "fixture"}})
    assert result["status"] == "blocked"
    assert not list(workspace.base_dir.iterdir())
    runner.agent_engine.run_goal.assert_not_awaited()


@pytest.mark.anyio
async def test_engine_cannot_self_grant_authority(tmp_path):
    workspace = WorkspaceManager(tmp_path / "work")
    engine = AgentEngine(workspace)
    engine.planner.plan_next_step = AsyncMock(side_effect=AssertionError("No planner dispatch"))
    report = await engine.run_goal(task_id="task", project_id="project", goal="Build a web draft")
    assert report.status == "blocked"
    assert not list(workspace.base_dir.iterdir())
    engine.planner.plan_next_step.assert_not_awaited()


@pytest.mark.anyio
async def test_hand_constructed_fields_cannot_create_gateway_authority(tmp_path):
    workspace = WorkspaceManager(tmp_path / "work")
    forged = AgentAuthority(task_id="task", project_id="project", allowed_tools={"write_file"})
    result = await ToolGateway(workspace).dispatch(ToolCall("c", "write_file", {"rel_path": "a.txt", "content": "denied"}), forged)
    assert not result.success
    assert not list(workspace.base_dir.iterdir())


@pytest.mark.anyio
@pytest.mark.parametrize("limits", [{"allowed_tools": {"get_task_status"}}, {"max_steps": 2}])
async def test_legacy_template_cannot_expand_read_only_or_insufficient_grant(tmp_path, limits):
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    task = store.create_task("Build a public web draft")
    grant_runner_task(runner, task, **limits)
    result = await runner.execute_task(task)
    assert result["status"] == "blocked"
    assert not list(workspace.base_dir.iterdir())


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["task", "goal", "project", "scope", "root", "expired", "profile", "stop", "copy"])
async def test_bound_authority_denies_changed_context_before_planner(tmp_path, defect):
    workspace = WorkspaceManager(tmp_path / "work")
    state, now = {"profile": "synthetic-profile", "generation": 0}, [10.0]
    registry, authority = scoped_authority(workspace, state=state, clock=lambda: now[0])
    args = dict(task_id="task_fixture", project_id="project_fixture", goal="Fixture goal", authority=authority)
    if defect in {"task", "goal", "project"}:
        args[{"task": "task_id", "goal": "goal", "project": "project_id"}[defect]] = "changed"
    elif defect == "scope":
        args["authority"] = replace(authority, scope_id="changed")
    elif defect == "root":
        workspace.base_dir = tmp_path / "changed"
    elif defect == "expired":
        now[0] = 1000.0
    elif defect == "profile":
        state["profile"] = "replacement"
    elif defect == "stop":
        state["generation"] += 1
    elif defect == "copy":
        args["authority"] = replace(authority)
    engine = AgentEngine(workspace)
    engine.planner.plan_next_step = AsyncMock(side_effect=AssertionError("No planner dispatch"))
    report = await engine.run_goal(**args)
    assert report.status == "blocked"
    engine.planner.plan_next_step.assert_not_awaited()
    assert not list((tmp_path / "work").iterdir())


@pytest.mark.anyio
async def test_one_grant_cannot_be_replayed_or_expand_tool_scope(tmp_path):
    workspace = WorkspaceManager(tmp_path / "work")
    _, authority = scoped_authority(workspace, allowed_tools={"write_file"}, max_steps=1)
    with pytest.raises((FrozenInstanceError, AttributeError)):
        authority.allowed_tools = frozenset({"open_workspace_folder"})
    authority.claim()
    gateway = ToolGateway(workspace)
    denied = await gateway.dispatch(ToolCall("x", "open_workspace_folder", {}), authority)
    assert not denied.success
    written = await gateway.dispatch(ToolCall("a", "write_file", {"rel_path": "ok.txt", "content": "approved"}), authority)
    assert written.success and (workspace.base_dir / "project_fixture" / "ok.txt").read_text() == "approved"
    extra = await gateway.dispatch(ToolCall("b", "write_file", {"rel_path": "extra.txt", "content": "denied"}), authority)
    assert not extra.success and not (workspace.base_dir / "project_fixture" / "extra.txt").exists()
    with pytest.raises(PermissionError):
        authority.claim()


@pytest.mark.anyio
@pytest.mark.parametrize("change", ["profile", "stop", "revoke"])
async def test_revocation_during_planner_await_prevents_write_and_finish(tmp_path, change):
    workspace = WorkspaceManager(tmp_path / "work")
    state = {"profile": "synthetic-profile", "generation": 0}
    registry, authority = scoped_authority(workspace, state=state)
    engine = AgentEngine(workspace)
    async def plan(**_kwargs):
        if change == "profile":
            state["profile"] = "replacement"
        elif change == "stop":
            state["generation"] += 1
        else:
            registry.revoke(authority)
        await asyncio.sleep(0)
        return ToolDecision("Write", ToolCall("a", "write_file", {"rel_path": "late.txt", "content": "denied"}))
    engine.planner.plan_next_step = plan
    report = await engine.run_goal(task_id="task_fixture", project_id="project_fixture", goal="Fixture goal", authority=authority)
    assert report.status == "blocked"
    assert report.error_code == "owner_authority_revoked"
    assert not (workspace.base_dir / "project_fixture" / "late.txt").exists()


@pytest.mark.anyio
async def test_task_cancel_and_resume_require_fresh_authority(tmp_path):
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    task = store.create_task("Build a public web draft", spec=spec())
    _, old = grant_runner_task(runner, task)
    runner.cancel_active()
    # Revocation applies to queued grants as well as active execution.
    result = await runner.execute_task(task)
    assert result["status"] == "blocked" and not list(workspace.base_dir.iterdir())
    store.update_task(task["id"], status="interrupted", stage="Simulated restart")
    resumed = store.resume_task(task["id"])
    result = await runner.execute_task(resumed, authority=old)
    assert result["status"] == "blocked" and not list(workspace.base_dir.iterdir())


@pytest.mark.anyio
async def test_interrupted_grant_cannot_resurrect_when_task_returns_to_queued(tmp_path):
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    task = store.create_task("Build a public web draft", spec=spec())
    _, old = grant_runner_task(runner, task)
    store.update_task(task["id"], status="interrupted", stage="Interrupted before dispatch")
    await runner.execute_task(task)
    resumed = store.resume_task(task["id"])
    runner.agent_engine.planner.plan_next_step = AsyncMock(side_effect=AssertionError("Old grant must not dispatch"))
    result = await runner.execute_task(resumed, authority=old)
    assert result["status"] == "blocked"
    assert not list(workspace.base_dir.iterdir())
    runner.agent_engine.planner.plan_next_step.assert_not_awaited()


@pytest.mark.anyio
async def test_revoked_old_planner_cannot_overwrite_resumed_task(tmp_path):
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    task = store.create_task("Build a public web draft", spec=spec())
    project_id = "project_fixture"
    _, authority = scoped_authority(workspace, task_id=task["id"], project_id=project_id,
                                    goal=task["title"], task_spec=task["spec"], store=store)
    entered, release = asyncio.Event(), asyncio.Event()
    engine = AgentEngine(workspace, store=store)
    async def plan(**_kwargs):
        entered.set()
        await release.wait()
        return FinishDecision("Old completion claim", thought="Old attempt")
    engine.planner.plan_next_step = plan
    running = asyncio.create_task(engine.run_goal(task["id"], project_id, task["title"], authority=authority))
    await asyncio.wait_for(entered.wait(), 1)
    store.update_task(task["id"], status="interrupted", stage="Restarted")
    resumed = store.resume_task(task["id"])
    release.set()
    report = await running
    assert report.status == "blocked"
    assert report.error_code == "owner_authority_revoked"
    current = store.get_task(task["id"])
    assert current["status"] == "queued" and current["stage"] == resumed["stage"]
    assert current["steps"] == resumed["steps"] and current["artifacts"] == resumed["artifacts"]


def test_project_alias_cannot_redirect_authorized_identity_to_a_sibling(tmp_path, monkeypatch):
    from pathlib import Path
    from adix.agent.authority import project_root
    workspace = WorkspaceManager(tmp_path / "work")
    original = Path.resolve
    alias = workspace.base_dir / "project_fixture"
    sibling = workspace.base_dir / "sibling"
    # Emulate the filesystem resolution boundary; no link privileges are needed.
    monkeypatch.setattr(Path, "resolve", lambda self, *args, **kwargs:
                        sibling if self == alias else original(self, *args, **kwargs))
    with pytest.raises(PermissionError):
        project_root(workspace, "project_fixture")
