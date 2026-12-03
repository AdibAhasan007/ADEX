"""Production task planning uses saved routes; diagnostic planners are injected explicitly."""

from dataclasses import asdict
from unittest.mock import AsyncMock
import json

import pytest

from adix.agent.task_spec import parse_task_spec
from adix.ai.provider_interface import ProviderResponse
from adix.store import Store
from adix.tasks.runner import TaskRunner
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import grant_runner_task
from test_agent_provider_policy import routed as routed, planner
from test_task_spec_persistence import payload


@pytest.mark.anyio
async def test_saved_cloud_task_uses_configured_router_instead_of_direct_local_model(tmp_path, routed):
    router, local, cloud = routed
    value = payload()
    value["provider_policy"] = asdict(planner(router).policy)
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    task = store.create_task("Build a public web draft", spec=parse_task_spec(value))
    direct_local = AsyncMock()
    runner = TaskRunner(store, workspace, model_router=router, local_model=direct_local)
    grant_runner_task(runner, task)
    cloud.response = ProviderResponse(json.dumps({"action": "block", "verdict": "Fixture stops here"}),
                                      "cloud-fixture", "openai", "cloud")
    result = await runner.execute_task(task)
    assert result["status"] in {"blocked", "failed"}
    assert len(cloud.calls) >= 1 and local.calls == []
    direct_local.generate.assert_not_awaited()


@pytest.mark.anyio
async def test_provider_revocation_while_planning_cannot_write_or_retry_http(tmp_path, routed):
    router, local, cloud = routed
    value = payload()
    value["provider_policy"] = asdict(planner(router).policy)
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    task = store.create_task("Build a public web draft", spec=parse_task_spec(value))
    runner = TaskRunner(store, workspace, model_router=router)
    grant_runner_task(runner, task)
    async def revoked(**kwargs):
        cloud.calls.append(kwargs)
        router.settings.cloud_enabled = False
        return ProviderResponse(json.dumps({"tool": "write_file", "arguments": {"rel_path": "late.txt", "content": "denied"}}),
                                "cloud-fixture", "openai", "cloud")
    cloud.generate = revoked
    result = await runner.execute_task(task)
    assert result["status"] == "blocked"
    assert "policy_changed" in result["stage"]
    assert len(cloud.calls) == 1 and local.calls == []
    assert not list(workspace.base_dir.glob("**/late.txt"))


@pytest.mark.anyio
async def test_missing_production_router_cannot_use_a_heuristic_or_local_model(tmp_path):
    from test_task_spec_persistence import spec
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    task = store.create_task("Build a public web draft", spec=spec())
    runner = TaskRunner(store, workspace)
    grant_runner_task(runner, task)
    result = await runner.execute_task(task)
    assert result["status"] == "blocked"
    assert not list(workspace.base_dir.iterdir())
