"""Unit and integration tests for Zero-Trust CEO Cryptographic Approvals."""

import time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.approvals import ApprovalManager
from adix.workspace.manager import WorkspaceManager


def test_approval_manager_unit_lifecycle():
    mgr = ApprovalManager(default_ttl_seconds=60.0)
    payload = {"to": "client@enterprise.com", "subject": "Contract", "amount": 5000}

    # 1. Create ticket
    ticket = mgr.create_request("payment", payload, "Approve $5,000 contractor payment")
    assert ticket.status == "pending"
    assert len(ticket.token) == 48  # 24 bytes hex
    assert ticket.payload_digest == mgr.compute_digest(payload)

    # 2. List pending
    pending = mgr.list_pending()
    assert len(pending) == 1
    assert pending[0]["id"] == ticket.id

    # 3. Wrong token rejection
    with pytest.raises(PermissionError, match="Invalid cryptographic approval token"):
        mgr.approve(ticket.id, "wrong_token_1234567890abcdef")

    # 4. Successful approval
    res = mgr.approve(ticket.id, ticket.token)
    assert res["status"] == "approved"

    # 5. Payload tampering detection
    tampered_payload = {"to": "client@enterprise.com", "subject": "Contract", "amount": 99999}
    with pytest.raises(PermissionError, match="Action payload has been altered"):
        mgr.consume_approved(ticket.id, "payment", tampered_payload)

    # 6. Valid single-use consumption
    consumed = mgr.consume_approved(ticket.id, "payment", payload)
    assert consumed == payload

    # 7. Replay attack rejection
    with pytest.raises(PermissionError, match="is not approved"):
        mgr.consume_approved(ticket.id, "payment", payload)


def test_approval_manager_expiration():
    mgr = ApprovalManager(default_ttl_seconds=0.05)
    ticket = mgr.create_request("action", {"data": 1}, "Expiring request")
    time.sleep(0.06)

    # Expired approval rejection
    with pytest.raises(PermissionError, match="expired"):
        mgr.approve(ticket.id, ticket.token)


@pytest.fixture
def approval_client(tmp_path: Path):
    db_path = tmp_path / "state.sqlite3"
    workspace_dir = tmp_path / "workspace"
    workspace = WorkspaceManager(base_dir=workspace_dir)

    app = create_app(
        db_path,
        manage_runtime=False,
        workspace_manager=workspace,
        allow_test_bypass=True,
    )
    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        yield client, token


def test_smtp_email_zero_trust_approval_flow(approval_client):
    client, session_token = approval_client
    auth_headers = {"X-Adix-Token": session_token}

    email_payload = {
        "to": "client@acme.corp",
        "subject": "Statement of Work",
        "body": "Here is the proposal.",
        "method": "smtp",
        "smtp_host": "smtp.example.com",
        "smtp_port": 587,
        "smtp_user": "billing@adex.ai",
        "smtp_password": "secret_password",
    }

    # Step 1: Attempt dispatch without approval -> Requires approval
    res1 = client.post("/api/documents/email/dispatch", json=email_payload, headers=auth_headers)
    assert res1.status_code == 200
    data1 = res1.json()
    assert data1["requires_approval"] is True
    assert data1["sent"] is False
    approval_id = data1["approval_id"]
    approval_token = data1["token"]

    # Step 2: Check pending approvals list
    res_list = client.get("/api/approvals/pending", headers=auth_headers)
    assert res_list.status_code == 200
    pending_items = res_list.json()["pending"]
    assert any(item["id"] == approval_id for item in pending_items)

    # Step 3: CEO approves the action via 1-click token
    res_approve = client.post(
        "/api/approvals/approve",
        json={"approval_id": approval_id, "token": approval_token},
        headers=auth_headers,
    )
    assert res_approve.status_code == 200
    assert res_approve.json()["approval"]["status"] == "approved"

    # Step 4: Dispatch with approved ticket ID -> Consumes approval
    # Mock EmailDispatcher.send_smtp to prevent actual network attempt in test
    from unittest.mock import patch
    with patch("adix.specialists.EmailDispatcher.send_smtp", return_value={"sent": True, "to": email_payload["to"]}):
        approved_payload = {**email_payload, "approval_id": approval_id}
        res_send = client.post("/api/documents/email/dispatch", json=approved_payload, headers=auth_headers)
        assert res_send.status_code == 200
        assert res_send.json()["sent"] is True

        # Step 5: Replay attempt with consumed approval fails
        res_replay = client.post("/api/documents/email/dispatch", json=approved_payload, headers=auth_headers)
        assert res_replay.status_code == 403

