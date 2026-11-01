"""A mobile worker can stage a draft, never publish after lost authority."""

import asyncio
import os
from pathlib import Path

import pytest

from adix.store import Store
from adix.tasks.runner import TaskRunner
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import grant_runner_task


@pytest.mark.anyio
@pytest.mark.parametrize("target,entry", [("android", "pubspec.yaml"), ("ios", "Package.swift")])
async def test_mobile_worker_revocation_preserves_accepted_project(tmp_path, monkeypatch, target, entry):
    workspace = WorkspaceManager(tmp_path / "accepted")
    runner = TaskRunner(Store(tmp_path / "state.db"), workspace)
    task = runner.store.create_task(f"Build {target} public draft")
    project = runner.project_id_for(task)
    existing = workspace.write_file(project, entry, "original accepted draft")
    _registry, authority = grant_runner_task(runner, task)
    roots = []

    async def staged_worker(root, project_id, _target, phase, _title):
        assert phase == "scaffold"
        roots.append(Path(root))
        # A real subprocess has a new WorkspaceManager, so the parent ContextVar
        # cannot guard these writes. Its root must be an unaccepted staging area.
        WorkspaceManager(Path(root)).write_file(project_id, entry, "late worker draft")
        authority.revoke()
        return [entry]

    monkeypatch.setattr("adix.tasks.runner.run_mobile_worker", staged_worker)
    result = await runner.execute_task(task)
    assert result["status"] == "blocked" and result["error_code"] == "owner_authority_revoked"
    assert existing.read_text(encoding="utf-8") == "original accepted draft"
    assert roots and all(root != workspace.base_dir and not root.exists() for root in roots)


@pytest.mark.anyio
async def test_cancelled_mobile_draft_cleans_staging_without_publishing(tmp_path, monkeypatch):
    workspace = WorkspaceManager(tmp_path / "accepted")
    runner = TaskRunner(Store(tmp_path / "state.db"), workspace)
    entered = asyncio.Event()
    roots = []

    async def pending_worker(root, project, *_args):
        roots.append(Path(root))
        WorkspaceManager(Path(root)).write_file(project, "pubspec.yaml", "unaccepted draft")
        entered.set()
        await asyncio.Event().wait()

    monkeypatch.setattr("adix.tasks.runner.run_mobile_worker", pending_worker)
    operation = asyncio.create_task(runner._generate_project_files("mobile", "Build Android public draft"))
    await asyncio.wait_for(entered.wait(), 1)
    operation.cancel()
    with pytest.raises(asyncio.CancelledError):
        await operation
    assert not (workspace.base_dir / "mobile").exists()
    assert roots and all(root != workspace.base_dir and not root.exists() for root in roots)


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["missing", "oversized", "hard_link"])
async def test_complete_staged_snapshot_is_checked_before_any_publication(tmp_path, monkeypatch, defect):
    workspace = WorkspaceManager(tmp_path / "accepted")
    runner = TaskRunner(Store(tmp_path / "state.db"), workspace)
    roots = []

    async def invalid_worker(root, project, *_args):
        roots.append(Path(root))
        stage = WorkspaceManager(Path(root))
        safe = stage.write_file(project, "safe.txt", "must not publish yet")
        if defect == "missing":
            return ["safe.txt", "missing.txt"]
        if defect == "oversized":
            stage.write_file(project, "large.txt", b"x" * 1_000_001)
            return ["safe.txt", "large.txt"]
        os.link(safe, safe.with_name("linked.txt"))
        return ["safe.txt", "linked.txt"]

    monkeypatch.setattr("adix.tasks.runner.run_mobile_worker", invalid_worker)
    with pytest.raises((ValueError, PermissionError)):
        await runner._generate_project_files("mobile", "Build Android public draft")
    assert not (workspace.base_dir / "mobile" / "safe.txt").exists()
    assert roots and all(not root.exists() for root in roots)
