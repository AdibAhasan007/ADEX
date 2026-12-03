"""Synthetic owner scopes only; source/results cannot mint authority."""

import asyncio
import os
from dataclasses import replace
import json

import pytest

from adix.agent.contracts import AgentAuthority
from adix.build_worker.task_adapter import SourceAuditAdapter, SourceAuditError
from adix.build_worker.source_contracts import audit_snapshot
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import scoped_authority


HTML = b'<!doctype html><html><head><title>Public fixture</title><link rel="stylesheet" href="styles.css"></head><body><script src="app.js"></script></body></html>'


class Session:
    def __init__(self, change=None, mutate_result=None):
        self.change, self.mutate_result = change, mutate_result
        self.request = None
        self.closed = False

    async def audit(self, request, *, validate_context):
        self.request = request
        validate_context()
        await asyncio.sleep(0)
        if self.change:
            self.change()
        validate_context()
        value = request.to_dict()
        checks = audit_snapshot(request.snapshot, request.target)
        result = {
            "schema_version": 1,
            "kind": "source_audit_result",
            "run_id": request.run_id,
            "binding": value["binding"],
            "target": request.target,
            "snapshot_sha256": request.snapshot.sha256,
            "artifact_digests": {item.path: item.sha256 for item in request.snapshot.files},
            "checks": checks,
            "verified": checks["valid_document"]
            and checks["local_assets"]
            and (request.target == "web" or checks["has_canvas"] and checks["has_javascript"]),
            "verification_level": "structural",
            "runtime_exercised": False,
        }
        if self.mutate_result:
            self.mutate_result(result)
        return result

    async def close(self):
        self.closed = True


@pytest.fixture
def setup(tmp_path):
    workspace = WorkspaceManager(tmp_path / "workspace")
    registry, authority = scoped_authority(workspace, allowed_tools={"verify_project"})
    authority.claim()
    authority.increment_step()
    for name, raw in {
        "index.html": HTML,
        "styles.css": b"body { color: blue; }",
        "app.js": b"window.publicFixture = true;",
    }.items():
        workspace.write_file(authority.project_id, name, raw)
    return workspace, registry, authority


@pytest.mark.anyio
async def test_authorized_snapshot_binds_original_and_current_attempt_and_parent_report(setup):
    workspace, registry, authority = setup
    session = Session()
    result = await SourceAuditAdapter(workspace, session_factory=lambda: session).verify(
        authority, "web"
    )
    assert result["verified"] and result["verification_level"] == "structural"
    binding = session.request.to_dict()["binding"]
    assert binding["attempt_id"] == authority.source_request_id
    assert binding["source_request_id"] == registry.specification(authority).source_request_id
    assert binding["attempt_id"] != binding["source_request_id"]
    assert session.closed and len(result["artifact_digests"]) == 3
    report = workspace.read_file(authority.project_id, result["report_path"])
    assert "window.publicFixture" not in report and "<html>" not in report
    assert json.loads(report)["result"]["runtime_exercised"] is False


@pytest.mark.parametrize("mode", ["forged", "copied", "revoked", "no_tool"])
@pytest.mark.anyio
async def test_untrusted_scope_rejects_before_session_or_source_read(setup, monkeypatch, mode):
    workspace, registry, authority = setup
    if mode == "forged":
        authority = AgentAuthority("task_fixture", "project_fixture", frozenset({"verify_project"}))
    if mode == "copied":
        authority = replace(authority)
    if mode == "revoked":
        registry.revoke(authority)
    if mode == "no_tool":
        authority = replace(authority, allowed_tools=frozenset())
    factory_calls = []
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: factory_calls.append(True))
    monkeypatch.setattr(
        adapter, "_snapshot", lambda *_args: pytest.fail("No source read before authorization")
    )
    with pytest.raises((PermissionError, SourceAuditError)):
        await adapter.verify(authority, "web")
    assert factory_calls == []


@pytest.mark.parametrize("change", ["source", "revoke", "generation"])
@pytest.mark.anyio
async def test_change_during_await_never_publishes_a_late_report(setup, change):
    workspace, registry, authority = setup

    def alter():
        if change == "source":
            workspace.write_file(authority.project_id, "app.js", b"Changed public fixture")
        else:
            registry.revoke(authority)

    session = Session(change=alter)
    with pytest.raises((PermissionError, SourceAuditError)):
        await SourceAuditAdapter(workspace, session_factory=lambda: session).verify(
            authority, "web"
        )
    assert session.closed
    assert not (workspace.base_dir / authority.project_id / "reports").exists()


@pytest.mark.parametrize("patch", ["run", "attempt", "hash", "runtime"])
@pytest.mark.anyio
async def test_worker_result_cannot_change_request_or_runtime_claim(setup, patch):
    workspace, _, authority = setup

    def mutate(value):
        if patch == "run":
            value["run_id"] = "00000000-0000-0000-0000-000000000000"
        if patch == "attempt":
            value["binding"]["attempt_id"] = "00000000-0000-0000-0000-000000000000"
        if patch == "hash":
            value["snapshot_sha256"] = "0" * 64
        if patch == "runtime":
            value["runtime_exercised"] = True

    with pytest.raises(SourceAuditError):
        await SourceAuditAdapter(
            workspace, session_factory=lambda: Session(mutate_result=mutate)
        ).verify(authority, "web")
    assert not (workspace.base_dir / authority.project_id / "reports").exists()


@pytest.mark.anyio
async def test_unqualified_selected_worker_has_no_parent_fallback(setup):
    workspace, _, authority = setup
    adapter = SourceAuditAdapter(workspace, pin_loader=lambda: None)
    with pytest.raises(SourceAuditError) as error:
        await adapter.verify(authority, "web")
    assert error.value.code == "source_profile_unavailable"


@pytest.mark.anyio
async def test_hardlink_alias_cannot_export_even_public_fixture_bytes(setup, tmp_path):
    workspace, _, authority = setup
    outside = tmp_path / "outside.js"
    outside.write_bytes(b"Public fixture outside authorized root")
    target = workspace.base_dir / authority.project_id / "app.js"
    target.unlink()
    os.link(outside, target)
    session = Session()
    with pytest.raises(SourceAuditError):
        await SourceAuditAdapter(workspace, session_factory=lambda: session).verify(
            authority, "web"
        )
    assert session.request is None
    assert not (target.parent / "reports").exists()


@pytest.mark.anyio
async def test_source_symlink_is_not_followed(setup, tmp_path):
    workspace, _, authority = setup
    outside = tmp_path / "outside.css"
    outside.write_bytes(b"Public fixture outside scope")
    target = workspace.base_dir / authority.project_id / "styles.css"
    target.unlink()
    try:
        target.symlink_to(outside)
    except OSError:
        pytest.skip(
            "Windows symlink privilege unavailable; hardlink/reparse guards separately tested."
        )
    session = Session()
    with pytest.raises(SourceAuditError):
        await SourceAuditAdapter(workspace, session_factory=lambda: session).verify(
            authority, "web"
        )
    assert session.request is None


@pytest.mark.anyio
async def test_revocation_during_session_creation_prevents_even_snapshot_read(setup, monkeypatch):
    workspace, registry, authority = setup
    session = Session()

    def create():
        registry.revoke(authority)
        return session

    adapter = SourceAuditAdapter(workspace, session_factory=create)
    reads = []
    monkeypatch.setattr(adapter, "_snapshot", lambda *_args, **_kwargs: reads.append(True))
    with pytest.raises((PermissionError, SourceAuditError)):
        await adapter.verify(authority, "web")
    assert reads == [] and session.request is None


@pytest.mark.anyio
async def test_revocation_after_first_source_read_blocks_remaining_files(setup, monkeypatch):
    workspace, registry, authority = setup
    session = Session()
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: session)
    original = adapter._read_one
    reads = []

    def read(*args, **kwargs):
        raw = original(*args, **kwargs)
        reads.append(args[1])
        if len(reads) == 1:
            registry.revoke(authority)
        return raw

    monkeypatch.setattr(adapter, "_read_one", read)
    with pytest.raises((PermissionError, SourceAuditError)):
        await adapter.verify(authority, "web")
    assert reads == ["index.html"] and session.request is None


@pytest.mark.anyio
async def test_parent_structural_check_uses_the_guarded_snapshot_reader(setup, monkeypatch):
    from adix.agent import verification

    workspace, _, authority = setup
    monkeypatch.setattr(
        verification,
        "read_artifacts",
        lambda *_args: pytest.fail("Selected audit must not reread source outside its guards"),
    )
    result = await SourceAuditAdapter(workspace, session_factory=Session).verify(authority, "web")
    assert result["verified"] and len(result["artifact_digests"]) == 3
