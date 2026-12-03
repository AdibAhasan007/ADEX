"""Tests for B2B Proposal & Deal Dispatch to Backend Task Queue & Store."""

import pytest
from fastapi.testclient import TestClient

from adix.app import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False)) as value:
        yield value


def auth(client):
    return {"X-Adix-Token": client.get("/api/session").json()["token"]}


def test_career_dispatch_and_active_lead(client):
    # 1. Initially active lead should be None
    res = client.get("/api/career/active-lead", headers=auth(client))
    assert res.status_code == 200
    assert res.json()["lead"] is None

    # 2. Dispatch a full proposal
    deal_payload = {
        "job_title": "Enterprise Cloud Architecture",
        "company_name": "Starlight Corp",
        "quote": "$15,000",
        "timeline": "3 Weeks",
        "status": "Proposal Active · Swarm Engaging",
        "proposal_markdown": "# Winning Proposal for Starlight Corp\n\nHigh-availability cloud microservices.",
        "match_score": 95,
        "raw_proposal": {
            "job_title": "Enterprise Cloud Architecture",
            "company_name": "Starlight Corp",
            "proposal_markdown": "# Winning Proposal for Starlight Corp\n\nHigh-availability cloud microservices.",
            "match_score": 95,
        },
    }
    dispatch_res = client.post("/api/career/dispatch", json=deal_payload, headers=auth(client))
    assert dispatch_res.status_code == 200
    data = dispatch_res.json()
    assert data["success"] is True
    assert data["worker"] == "Sales Swarm"
    assert data["deal"]["company_name"] == "Starlight Corp"
    assert data["task_id"] is not None

    # 3. Verify task exists in task queue
    task_res = client.get("/api/tasks", headers=auth(client))
    assert task_res.status_code == 200
    tasks = task_res.json()
    assert any("Starlight Corp" in t["title"] for t in tasks)

    # 4. Verify GET /api/career/active-lead returns durable deal with full proposal
    active_res = client.get("/api/career/active-lead", headers=auth(client))
    assert active_res.status_code == 200
    active_data = active_res.json()["lead"]
    assert active_data["company_name"] == "Starlight Corp"
    assert active_data["quote"] == "$15,000"
    assert "proposal" in active_data
    assert active_data["proposal"]["proposal_markdown"].startswith("# Winning Proposal")

