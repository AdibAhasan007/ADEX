"""Synthetic owner and browser boundaries; public catalog only, no real execution."""

import asyncio
from dataclasses import replace
import json
from pathlib import Path

import pytest

from adix.build_worker.browser_adapter import BrowserAuditAdapter
from adix.build_worker.browser_contracts import CHECK_FIELDS, catalog_snapshot, load_catalog
from adix.build_worker.task_adapter import SourceAuditError
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import scoped_authority


CATALOG = load_catalog((Path(__file__).parents[1] / "adix/build_worker/browser_image/templates.json").read_bytes())


class Session:
    catalog = CATALOG

    def __init__(self, change=None, patch=None):
        self.change, self.patch = change, patch
        self.request = None
        self.closed = False

    async def audit(self, request, *, validate_context):
        self.request = request
        validate_context()
        await asyncio.sleep(0)
        if self.change:
            self.change()
        validate_context()
        value = {"schema_version": 1, "kind": "template_browser_result", "run_id": request.run_id,
                 "binding": request.audit.to_dict()["binding"], "profile": request.profile, "variant": request.variant,
                 "snapshot_sha256": request.snapshot.sha256,
                 "artifact_digests": {item.path: item.sha256 for item in request.snapshot.files},
                 "checks": dict.fromkeys(CHECK_FIELDS, True), "browser_version": "146.0.0.0", "verified": True,
                 "verification_level": "browser_template_v1", "runtime_exercised": True}
        if self.patch:
            self.patch(value)
        return value

    async def close(self):
        self.closed = True


@pytest.fixture
def setup(tmp_path):
    workspace = WorkspaceManager(tmp_path / "workspace")
    registry, authority = scoped_authority(workspace, allowed_tools={"verify_template_behavior"})
    authority.claim()
    authority.increment_step()
    for item in catalog_snapshot(CATALOG, "showcase_v1").files:
        workspace.write_file(authority.project_id, item.path, item.data())
    return workspace, registry, authority


@pytest.mark.anyio
async def test_browser_report_binds_scope_attempt_hashes_and_actual_level(setup):
    workspace, registry, authority = setup
    session = Session()
    result = await BrowserAuditAdapter(workspace, session_factory=lambda: session).verify(authority, "showcase_v1")
    assert result["verified"] and result["runtime_exercised"]
    assert result["verification_level"] == "browser_template_v1" and session.closed
    assert result["browser_audit"]["cleanup_verified"]
    binding = session.request.audit.to_dict()["binding"]
    assert binding["attempt_id"] == authority.source_request_id
    assert binding["source_request_id"] == registry.specification(authority).source_request_id
    raw = workspace.read_file(authority.project_id, result["report_path"])
    assert "<!DOCTYPE" not in raw and "addEventListener" not in raw
    assert json.loads(raw)["result"]["profile"] == "showcase_v1"


@pytest.mark.parametrize("mode", ["copied", "revoked"])
@pytest.mark.anyio
async def test_untrusted_browser_scope_cannot_construct_session_or_read_source(setup, mode):
    workspace, registry, authority = setup
    if mode == "copied":
        authority = replace(authority)
    else:
        registry.revoke(authority)
    calls = []
    adapter = BrowserAuditAdapter(workspace, session_factory=lambda: calls.append(True))
    with pytest.raises((PermissionError, SourceAuditError)):
        await adapter.verify(authority, "showcase_v1")
    assert calls == []


@pytest.mark.anyio
async def test_unknown_modified_template_is_never_transferred(setup):
    workspace, _, authority = setup
    workspace.write_file(authority.project_id, "app.js", b"// Unapproved custom source")
    session = Session()
    with pytest.raises(SourceAuditError):
        await BrowserAuditAdapter(workspace, session_factory=lambda: session).verify(authority, "showcase_v1")
    assert session.request is None and session.closed


@pytest.mark.parametrize("mode", ["source", "scope"])
@pytest.mark.anyio
async def test_stale_source_or_revoked_scope_never_publishes_browser_report(setup, mode):
    workspace, registry, authority = setup

    def change():
        if mode == "scope":
            registry.revoke(authority)
        else:
            workspace.write_file(authority.project_id, "styles.css", b"body {color: red}")

    session = Session(change=change)
    with pytest.raises((PermissionError, SourceAuditError)):
        await BrowserAuditAdapter(workspace, session_factory=lambda: session).verify(authority, "showcase_v1")
    assert session.closed and not (workspace.base_dir / authority.project_id / "reports").exists()


@pytest.mark.parametrize("mode", ["run", "runtime", "attempt", "level"])
@pytest.mark.anyio
async def test_browser_result_cannot_change_binding_or_runtime_contract(setup, mode):
    workspace, _, authority = setup

    def patch(value):
        if mode == "run":
            value["run_id"] = "00000000-0000-0000-0000-000000000000"
        if mode == "runtime":
            value["runtime_exercised"] = False
        if mode == "attempt":
            value["binding"]["attempt_id"] = "00000000-0000-0000-0000-000000000000"
        if mode == "level":
            value["verification_level"] = "structural"

    with pytest.raises(SourceAuditError):
        await BrowserAuditAdapter(workspace, session_factory=lambda: Session(patch=patch)).verify(authority, "showcase_v1")
    assert not (workspace.base_dir / authority.project_id / "reports").exists()


@pytest.mark.anyio
async def test_failed_behavior_remains_false_in_parent_report(setup):
    workspace, _, authority = setup

    def patch(value):
        value["checks"]["primary_action"] = value["verified"] = False

    value = await BrowserAuditAdapter(workspace, session_factory=lambda: Session(patch=patch)).verify(authority, "showcase_v1")
    assert value["verified"] is False and value["runtime_exercised"] is True


@pytest.mark.anyio
async def test_unavailable_selected_browser_never_falls_back_to_static_or_host(setup):
    workspace, _, authority = setup
    adapter = BrowserAuditAdapter(workspace, pin_loader=lambda: None)
    with pytest.raises(SourceAuditError) as error:
        await adapter.verify(authority, "showcase_v1")
    assert error.value.code == "browser_profile_unavailable"


def test_app_stop_reports_browser_cleanup_failure_and_mutes(tmp_path):
    from unittest.mock import AsyncMock

    from fastapi.testclient import TestClient

    from adix.app import create_app

    app = create_app(tmp_path / "public-fixture.db", manage_runtime=False)
    with TestClient(app) as client:
        app.state.browser_auditor.cancel = AsyncMock(side_effect=SourceAuditError("source_cleanup_required"))
        app.state.capture.capturing = True
        token = client.get("/api/session").json()["token"]
        result = client.post("/api/control", headers={"X-Adix-Token": token}, json={"action": "stop_all"})
        assert result.status_code == 503 and "browser_auditor" in result.json()["detail"]
        assert app.state.capture.capturing is False
