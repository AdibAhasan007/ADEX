"""The optional source worker inherits the existing gateway, never its own grant."""

import pytest

from adix.agent.contracts import ToolCall
from adix.agent.tools import ToolGateway, gateway_attestation
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import scoped_authority


@pytest.mark.anyio
async def test_selected_source_auditor_uses_existing_scoped_tool_and_result_seal(tmp_path):
    workspace = WorkspaceManager(tmp_path / "workspace")
    calls = []

    class Auditor:
        async def verify(self, authority, target):
            calls.append((authority, target))
            return {
                "target": target,
                "verified": False,
                "verification_level": "structural",
                "artifact_digests": {},
            }

    gateway = ToolGateway(workspace, source_auditor=Auditor())
    _, authority = scoped_authority(workspace, allowed_tools={"verify_project"})
    authority.claim()
    call = ToolCall("public-call", "verify_project", {"target": "web"})
    result = await gateway.dispatch(call, authority)
    assert result.success and result.output["verified"] is False
    assert calls == [(authority, "web")] and authority.steps_executed == 1
    assert gateway_attestation(result, call).attempt_id == authority.source_request_id


@pytest.mark.anyio
async def test_revocation_after_audit_cannot_seal_a_successful_tool_result(tmp_path):
    workspace = WorkspaceManager(tmp_path / "workspace")
    registry, authority = scoped_authority(workspace, allowed_tools={"verify_project"})
    authority.claim()

    class Auditor:
        async def verify(self, active, target):
            registry.revoke(active)
            return {"target": target, "verified": True, "artifact_digests": {}}

    gateway = ToolGateway(workspace, source_auditor=Auditor())
    call = ToolCall("public-revoked", "verify_project", {"target": "web"})
    result = await gateway.dispatch(call, authority)
    assert not result.success and gateway_attestation(result, call) is None


def test_physical_stop_reports_source_cleanup_failure_and_still_mutes(tmp_path):
    from unittest.mock import AsyncMock

    from fastapi.testclient import TestClient

    from adix.app import create_app
    from adix.build_worker.task_adapter import SourceAuditError

    app = create_app(tmp_path / "public-fixture.db", manage_runtime=False)
    with TestClient(app) as client:
        app.state.source_auditor.cancel = AsyncMock(
            side_effect=SourceAuditError("source_cleanup_required")
        )
        app.state.capture.capturing = True
        token = client.get("/api/session").json()["token"]
        result = client.post(
            "/api/control", headers={"X-Adix-Token": token}, json={"action": "stop_all"}
        )
        assert result.status_code == 503
        assert "source_auditor" in result.json()["detail"]
        assert app.state.capture.capturing is False
        app.state.source_auditor.cancel.assert_awaited_once()
