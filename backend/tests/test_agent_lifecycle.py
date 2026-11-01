"""Controlled leases/races; no model, external app, or generated-code execution."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import time
import uuid

import pytest

from adix.store import Store
from adix.tasks.runner import TaskRunner
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import create_authorized_task


def test_only_one_worker_can_claim_a_queued_task(tmp_path):
    store = Store(tmp_path / "state.db")
    task = store.create_task("Build public web draft")
    attempts = [str(uuid.uuid4()), str(uuid.uuid4())]
    def claim(attempt):
        return store.claim_task(task["id"], attempt, "project_fixture", expected_generation=task["authority_generation"],
                                lease_expires_at=time.time() + 30)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, attempts))
    assert sum(bool(result) for result in results) == 1
    current = store.get_task(task["id"])
    assert current["status"] == "running" and current["attempt_id"] in attempts


@pytest.mark.anyio
async def test_duplicate_runner_dispatch_does_not_cancel_the_existing_attempt(tmp_path):
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    task = create_authorized_task(runner, "Build public web draft")
    entered, release = asyncio.Event(), asyncio.Event()
    original = runner._generate_project_files
    async def generate(project, title):
        entered.set()
        await release.wait()
        return await original(project, title)
    runner._generate_project_files = generate
    first = asyncio.create_task(runner.execute_task(task))
    await asyncio.wait_for(entered.wait(), 1)
    duplicate = await runner.execute_task(task)
    assert duplicate["status"] == "running"
    release.set()
    result = await first
    assert result["status"] == "completed"
    assert result["attempt_id"]


@pytest.mark.anyio
async def test_expired_lease_interrupts_without_late_completion_or_manifest(tmp_path):
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    task = create_authorized_task(runner, "Build public web draft")
    entered, release = asyncio.Event(), asyncio.Event()
    before = []
    async def verify(project):
        before.append(workspace.read_file(project, "manifest.json"))
        entered.set()
        await release.wait()
        return True, "Late verifier"
    runner._verify_project = verify
    running = asyncio.create_task(runner.execute_task(task))
    await asyncio.wait_for(entered.wait(), 1)
    expired = store.expire_task_leases(now=time.time() + 1000)
    release.set()
    result = await running
    assert task["id"] in expired and result["status"] == "interrupted"
    assert result["error_code"] == "lease_expired"
    assert workspace.read_file(result["project_id"], "manifest.json") == before[0]


@pytest.mark.anyio
async def test_generated_python_is_blocked_before_model_or_process_without_sandbox(tmp_path):
    from unittest.mock import AsyncMock
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    runner.local_model.generate = AsyncMock(side_effect=AssertionError("Unapproved generation/execution"))
    task = create_authorized_task(runner, "Create Python inventory script")
    result = await runner.execute_task(task)
    assert result["status"] == "blocked" and result["error_code"] == "execution_sandbox_required"
    assert not list(workspace.base_dir.iterdir())
    runner.local_model.generate.assert_not_awaited()


@pytest.mark.anyio
@pytest.mark.parametrize("title,poison", [("Build Android template", False), ("Build public web draft", True)])
async def test_legacy_template_cannot_escalate_into_native_or_embedded_code_verification(tmp_path, title, poison):
    from unittest.mock import AsyncMock
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    task = create_authorized_task(runner, title)
    project = runner.project_id_for(task)
    if poison:
        workspace.write_file(project, "test_main.py", "raise RuntimeError('must never execute')")
    else:
        async def scaffold(project, _title):
            workspace.write_file(project, "pubspec.yaml", "name: bounded_template")
            return ["pubspec.yaml"]
        runner._generate_project_files = scaffold
    runner._verify_project = AsyncMock(side_effect=AssertionError("Unapproved code/build verifier"))
    result = await runner.execute_task(task)
    assert result["status"] == "blocked" and result["error_code"] == "execution_sandbox_required"
    runner._verify_project.assert_not_awaited()


@pytest.mark.anyio
async def test_legacy_template_completion_discloses_structural_scope_and_current_hashes(tmp_path):
    import hashlib
    import json
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    task = create_authorized_task(runner, "Build public web draft")
    result = await runner.execute_task(task)
    assert result["status"] == "completed"
    record = result["verification_records"][0]
    assert record["passed"] and "runtime" in record["summary"] and "untested" in record["summary"]
    assert "index.html" in record["artifact_digests"]
    for path, digest in record["artifact_digests"].items():
        assert hashlib.sha256(workspace.resolve_safe_path(result["project_id"], path).read_bytes()).hexdigest() == digest
    manifest = json.loads(workspace.read_file(result["project_id"], "manifest.json"))
    assert manifest["verification_records"] == result["verification_records"]
    assert manifest["runtime_tested"] is False


def test_restart_retires_attempt_and_preserves_artifacts_without_replay(tmp_path):
    path = tmp_path / "state.db"
    store = Store(path)
    task = store.create_task("Build public web draft")
    attempt = str(uuid.uuid4())
    assert store.claim_task(task["id"], attempt, "project_fixture", expected_generation=0,
                            lease_expires_at=time.time() + 30)
    store.update_task(task["id"], status="running", stage="Recorded first step", artifacts=["kept.html"])
    restarted = Store(path)
    current = restarted.get_task(task["id"])
    assert current["status"] == "interrupted" and current["artifacts"] == ["kept.html"]
    assert current["authority_generation"] > task["authority_generation"]
    assert restarted.get_next_queued_task() is None
    assert not restarted.claim_task(task["id"], attempt, "project_fixture", expected_generation=0,
                                     lease_expires_at=time.time() + 30)


def test_resume_rejects_a_concurrent_stop_instead_of_reporting_success(tmp_path, monkeypatch):
    store = Store(tmp_path / "state.db")
    task = store.create_task("Build public web draft")
    store.update_task(task["id"], status="failed", stage="Controlled failure")
    original_get, raced = store.get_task, []
    def stop_after_read(task_id):
        saved = original_get(task_id)
        if not raced:
            raced.append(True)
            store.update_task(task_id, status="cancelled", stage="Physical Stop")
        return saved
    monkeypatch.setattr(store, "get_task", stop_after_read)
    with pytest.raises(ValueError, match="changed"):
        store.resume_task(task["id"])
    assert original_get(task["id"])["status"] == "cancelled"


@pytest.mark.anyio
async def test_legacy_revocation_before_replace_preserves_existing_draft(tmp_path, monkeypatch):
    import os
    from authority_fixtures import grant_runner_task
    store, workspace = Store(tmp_path / "state.db"), WorkspaceManager(tmp_path / "work")
    runner = TaskRunner(store, workspace)
    task = store.create_task("Build public web draft")
    project = runner.project_id_for(task)
    target = workspace.write_file(project, "index.html", "original draft")
    _registry, authority = grant_runner_task(runner, task)
    original_fsync = os.fsync
    def revoke(fd):
        original_fsync(fd)
        authority.revoke()
    monkeypatch.setattr(os, "fsync", revoke)
    result = await runner.execute_task(task)
    assert result["status"] == "blocked" and result["error_code"] == "owner_authority_revoked"
    assert target.read_text(encoding="utf-8") == "original draft"
