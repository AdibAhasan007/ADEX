from pathlib import Path

path = Path("backend/tests/test_agent_intake_routing.py")
content = path.read_text(encoding="utf-8")

old_fn = """def test_explicit_execution_mode_parameter(intake_client):
    client, store, token = intake_client

    app = client.app
    from unittest.mock import MagicMock
    mock_val = MagicMock()
    mock_val.valid = True
    mock_val.reason = ""
    mock_val.receipt = MagicMock(transcript="Custom explicit task")
    app.state.verifier.validate_receipt = MagicMock(return_value=mock_val)

    res = client.post(
        "/api/requests",
        json={
            "text": "Custom explicit task",
            "input_source": "typed",
            "request_id": "33333333-4444-5555-6666-777777777777",
            "execution_mode": "agentic",
        },
        headers={"X-Adix-Token": token},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["execution_mode"] == "agentic"
    task = store.get_task(data["task"]["id"])
    assert task["execution_mode"] == "agentic" """

new_fn = """def test_client_cannot_force_agentic_on_routine_command(intake_client):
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
    assert task["execution_mode"] == "legacy" """

norm_content = content.replace("\r\n", "\n")
norm_old = old_fn.strip().replace("\r\n", "\n")
norm_new = new_fn.strip().replace("\r\n", "\n")

if norm_old in norm_content:
    norm_content = norm_content.replace(norm_old, norm_new, 1)
    path.write_text(norm_content.replace("\n", "\r\n"), encoding="utf-8")
    print("Updated test_agent_intake_routing.py successfully!")
else:
    print("Old function not found!")

