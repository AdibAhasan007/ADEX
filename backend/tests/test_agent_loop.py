"""Tests for the ADIX bounded agent planning/execution loop."""

import asyncio
import pytest

from authority_fixtures import run_scoped_goal, grant_runner_task
from adix.agent.engine import AgentEngine
from adix.agent.planner import AgentPlanner
from adix.workspace.manager import WorkspaceManager


class MockModelAdapter:
    """Mock model adapter providing controlled sequences of JSON model outputs."""

    def __init__(self, responses: list[dict]):
        self.responses = list(responses)
        self.call_count = 0

    async def generate(self, messages: list[dict]) -> dict:
        if self.call_count < len(self.responses):
            resp = self.responses[self.call_count]
            self.call_count += 1
            import json
            return {"text": json.dumps(resp)}
        # Default fallback
        return {
            "text": '{"thought": "Done", "action": "finish", "verdict": "Completed", "evidence": ["mock.txt"]}'
        }


@pytest.fixture
def workspace_mgr(tmp_path):
    return WorkspaceManager(base_dir=tmp_path / "workspaces")


@pytest.mark.anyio
async def test_agent_loop_executes_goal_to_verified_completion(workspace_mgr):
    engine = AgentEngine(workspace_mgr)
    report = await run_scoped_goal(engine,
        task_id="task_game_001",
        project_id="proj_game_001",
        goal="Build a retro Snake arcade game with sounds",
        criterion_id="game_structure",
    )
    assert report.status == "completed"
    assert len(report.steps) >= 2
    assert "index.html" in report.evidence
    # Verify files exist physically in the workspace
    project_files = [f.path for f in workspace_mgr.list_files("proj_game_001")]
    assert "index.html" in project_files
    assert any("game" in f for f in project_files)


@pytest.mark.anyio
async def test_agent_loop_recovers_from_single_tool_failure(workspace_mgr):
    # Step 1: fails (read non-existent file)
    # Step 2: repairs and writes file
    # Step 3: finishes
    mock_responses = [
        {
            "thought": "Trying to read config file",
            "tool": "read_file",
            "arguments": {"rel_path": "non_existent.json"},
        },
        {
            "thought": "File missing, creating initial configuration",
            "tool": "write_file",
            "arguments": {"rel_path": "config.json", "content": '{"initialized": true}'},
        },
        {
            "thought": "Verified configuration written",
            "action": "finish",
            "verdict": "Configuration initialized successfully",
            "evidence": ["config.json"],
        },
    ]
    planner = AgentPlanner(model_adapter=MockModelAdapter(mock_responses))
    engine = AgentEngine(workspace_mgr, planner=planner)

    report = await run_scoped_goal(engine,
        task_id="task_repair_001",
        project_id="proj_repair_001",
        goal="Initialize configuration file",
    )
    assert report.status == "completed"
    assert len(report.steps) == 3
    # Step 1 was a failure
    assert report.steps[0].tool_result.success is False
    # Step 2 succeeded
    assert report.steps[1].tool_result.success is True
    assert "config.json" in report.evidence


@pytest.mark.anyio
async def test_agent_loop_stops_on_repeated_failures(workspace_mgr):
    # Repeatedly fails on reading non-existent file
    mock_responses = [
        {"thought": "Read 1", "tool": "read_file", "arguments": {"rel_path": "missing1.txt"}},
        {"thought": "Read 2", "tool": "read_file", "arguments": {"rel_path": "missing2.txt"}},
        {"thought": "Read 3", "tool": "read_file", "arguments": {"rel_path": "missing3.txt"}},
    ]
    planner = AgentPlanner(model_adapter=MockModelAdapter(mock_responses))
    engine = AgentEngine(workspace_mgr, planner=planner)

    report = await run_scoped_goal(engine,
        task_id="task_fail_001",
        project_id="proj_fail_001",
        goal="Inspect missing assets",
        max_repairs=2,
    )
    assert report.status == "blocked"
    assert "failed after 2 repair attempts" in report.error


@pytest.mark.anyio
async def test_agent_loop_refuses_fake_completion_without_evidence(workspace_mgr):
    # Model claims completion immediately without writing any files
    mock_responses = [
        {
            "thought": "I am finished without doing any work",
            "action": "finish",
            "verdict": "I claim it is all done!",
            "evidence": [],
        },
        {
            "thought": "Still doing no work",
            "action": "finish",
            "verdict": "Trust me it is done!",
            "evidence": [],
        },
        {
            "thought": "Third attempt with no work",
            "action": "finish",
            "verdict": "Done done done!",
            "evidence": [],
        },
    ]
    planner = AgentPlanner(model_adapter=MockModelAdapter(mock_responses))
    engine = AgentEngine(workspace_mgr, planner=planner)

    report = await run_scoped_goal(engine,
        task_id="task_fake_001",
        project_id="proj_fake_001",
        goal="Do not produce any files but claim success",
        max_repairs=2,
    )
    assert report.status == "blocked"
    assert report.error_code == "acceptance_unverified"
    assert report.verification_records and not any(record.passed for record in report.verification_records)


@pytest.mark.anyio
async def test_agent_loop_respects_cancellation(workspace_mgr):
    cancel_evt = asyncio.Event()
    cancel_evt.set()  # Cancelled before start

    engine = AgentEngine(workspace_mgr)
    report = await run_scoped_goal(engine,
        task_id="task_cancel_001",
        project_id="proj_cancel_001",
        goal="Long-running task",
        cancel_event=cancel_evt,
    )
    assert report.status == "cancelled"
    assert "cancelled by physical control" in report.error


@pytest.mark.anyio
async def test_agent_loop_respects_max_steps_limit(workspace_mgr):
    # Loop of 5 steps with max_steps=2
    mock_responses = [
        {"thought": f"Step {i}", "tool": "list_files", "arguments": {}}
        for i in range(5)
    ]
    planner = AgentPlanner(model_adapter=MockModelAdapter(mock_responses))
    engine = AgentEngine(workspace_mgr, planner=planner)

    report = await run_scoped_goal(engine,
        task_id="task_limit_001",
        project_id="proj_limit_001",
        goal="Endless file listing",
        max_steps=2,
    )
    assert report.status == "blocked"
    assert "maximum permitted step limit" in report.error


@pytest.mark.anyio
async def test_agent_loop_handles_invalid_or_unpermitted_tool_selection(workspace_mgr):
    # Model selects an invented tool that is not in the allowed schema
    mock_responses = [
        {"thought": "Run bash script", "tool": "execute_arbitrary_shell", "arguments": {"cmd": "ls"}},
        {"thought": "Try another fake tool", "tool": "download_random_url", "arguments": {}},
        {"thought": "Third attempt", "tool": "delete_all", "arguments": {}},
    ]
    planner = AgentPlanner(model_adapter=MockModelAdapter(mock_responses))
    engine = AgentEngine(workspace_mgr, planner=planner)

    report = await run_scoped_goal(engine,
        task_id="task_invalid_tool_001",
        project_id="proj_invalid_tool_001",
        goal="Attempt unauthorized tool call",
        max_repairs=2,
    )
    assert report.status == "failed"
    assert "Planner failed repeatedly" in report.error


@pytest.mark.anyio
async def test_agent_loop_updates_store_state_and_artifacts(workspace_mgr, tmp_path):
    from adix.store import Store

    db_path = tmp_path / "agent_state.sqlite3"
    store = Store(db_path)
    task = store.create_task("Build a modern landing page for an AI assistant")

    engine = AgentEngine(workspace_mgr, store=store)
    report = await run_scoped_goal(engine,
        task_id=task["id"],
        project_id=f"{task['id'][:8]}_agent_web",
        goal="Build a modern landing page for an AI assistant",
        criterion_id="web_structure",
    )
    assert report.status == "completed"

    stored_task = store.get_task(task["id"])
    assert stored_task is not None
    assert stored_task["status"] == "completed"
    assert stored_task["verification_records"][0]["passed"] is True
    assert "index.html" in stored_task["artifacts"]
    assert stored_task["project_id"] == f"{task['id'][:8]}_agent_web"


@pytest.mark.anyio
async def test_task_runner_executes_agentic_task(workspace_mgr, tmp_path):
    from adix.store import Store
    from adix.tasks.runner import TaskRunner

    db_path = tmp_path / "runner_state.sqlite3"
    store = Store(db_path)
    runner = TaskRunner(store=store, workspace=workspace_mgr, poll_interval_s=0.05, planner=AgentPlanner())

    from test_task_spec_persistence import payload, spec
    value = payload()
    value["workflow_kind"] = "game_draft"
    value["acceptance_criteria"] = [{"id": "game_structure", "description": "Check created game HTML/canvas/local asset structure."}]
    value["provider_policy"].update(mode="local_only", provider_id="ollama", cloud_enabled=False)
    task = store.create_task("Build interactive retro snake game", spec=spec(value))
    task = store.get_task(task["id"])
    assert task["execution_mode"] == "agentic"

    grant_runner_task(runner, task)
    completed = await runner.execute_task(task)
    assert completed["status"] == "completed"
    assert completed["verification_records"][0]["passed"] is True
    assert "index.html" in completed["artifacts"]

    project_id = completed["project_id"]
    assert project_id is not None
    files = [f.path for f in workspace_mgr.list_files(project_id)]
    assert "index.html" in files

