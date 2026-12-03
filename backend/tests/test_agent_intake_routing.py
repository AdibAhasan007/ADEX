"""Tests for natural language assistant request routing to agentic planning loop."""



from pathlib import Path

import pytest

from fastapi.testclient import TestClient



from adix.app import create_app

from adix.workspace.manager import WorkspaceManager





@pytest.fixture

def intake_client(tmp_path: Path):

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

        # Configure owner profile as enrolled and allow typed commands

        app.state.store.settings = lambda: {"owner_only": True, "typed_commands": True}

        # Mock enrollment so intake passes check 1

        app.state.owner_profile.get_embeddings = lambda: [b"fake_embedding"]

        app.state.owner_profile.is_enrolled = lambda: True



        token = client.get("/api/session").json()["token"]

        yield client, app.state.store, token





def test_agentic_keyword_request_routes_to_agentic_mode(intake_client):

    client, store, token = intake_client



    # Send a request with "Build" keyword

    # Use valid fake utterance receipt to satisfy verifier

    app = client.app

    from unittest.mock import MagicMock

    mock_val = MagicMock()

    mock_val.valid = True

    mock_val.reason = ""

    mock_val.receipt = MagicMock(transcript="Build enterprise analytics dashboard")

    app.state.verifier.validate_receipt = MagicMock(return_value=mock_val)



    res = client.post(

        "/api/requests",

        json={

            "text": "Build enterprise analytics dashboard",

            "input_source": "typed",

            "request_id": "11111111-2222-3333-4444-555555555555",

        },

        headers={"X-Adix-Token": token},

    )

    assert res.status_code == 200, res.text

    data = res.json()

    assert data["accepted"] is True

    assert data["execution_mode"] == "agentic"

    

    # Verify persisted task in store

    task_id = data["task"]["id"]

    task = store.get_task(task_id)

    assert task["execution_mode"] == "agentic"

    assert task["spec"]["execution_mode"] == "agentic"

    assert task["spec"]["acceptance_criteria"][0]["id"] == "goal_completion"





def test_routine_command_routes_to_legacy_mode(intake_client):

    client, store, token = intake_client



    app = client.app

    from unittest.mock import MagicMock

    mock_val = MagicMock()

    mock_val.valid = True

    mock_val.reason = ""

    mock_val.receipt = MagicMock(transcript="volume up")

    app.state.verifier.validate_receipt = MagicMock(return_value=mock_val)



    res = client.post(

        "/api/requests",

        json={

            "text": "volume up",

            "input_source": "typed",

            "request_id": "22222222-3333-4444-5555-666666666666",

        },

        headers={"X-Adix-Token": token},

    )

    assert res.status_code == 200, res.text

    data = res.json()

    assert data["accepted"] is True

    assert data["execution_mode"] == "legacy"



    task_id = data["task"]["id"]

    task = store.get_task(task_id)

    assert task["execution_mode"] == "legacy"

    assert task["spec"]["acceptance_criteria"][0]["id"] == "legacy_result"





def test_client_cannot_force_agentic_on_routine_command(intake_client):

    client, store, token = intake_client



    app = client.app

    from unittest.mock import MagicMock

    mock_val = MagicMock()

    mock_val.valid = True

    mock_val.reason = ""

    mock_val.receipt = MagicMock(transcript="mute audio")

    app.state.verifier.validate_receipt = MagicMock(return_value=mock_val)



    res = client.post(

        "/api/requests",

        json={

            "text": "mute audio",

            "input_source": "typed",

            "request_id": "33333333-4444-5555-6666-777777777777",

            "execution_mode": "agentic",

        },

        headers={"X-Adix-Token": token},

    )

    assert res.status_code == 200, res.text

    data = res.json()

    assert data["execution_mode"] == "legacy"

    task = store.get_task(data["task"]["id"])

    assert task["execution_mode"] == "legacy"



def test_bengali_agentic_keyword_request_routes_to_agentic_mode(intake_client):
    client, store, token = intake_client

    app = client.app
    from unittest.mock import MagicMock
    mock_val = MagicMock()
    mock_val.valid = True
    mock_val.reason = ""
    mock_val.receipt = MagicMock(transcript="একটি ড্যাশবোর্ড বানিয়ে দাও")
    app.state.verifier.validate_receipt = MagicMock(return_value=mock_val)

    res = client.post(
        "/api/requests",
        json={
            "text": "একটি ড্যাশবোর্ড বানিয়ে দাও",
            "input_source": "typed",
            "request_id": "44444444-5555-6666-7777-888888888888",
        },
        headers={"X-Adix-Token": token},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["accepted"] is True
    assert data["execution_mode"] == "agentic"

    task_id = data["task"]["id"]
    task = store.get_task(task_id)
    assert task["execution_mode"] == "agentic"
    assert task["spec"]["execution_mode"] == "agentic"
    assert task["spec"]["acceptance_criteria"][0]["id"] == "goal_completion"
