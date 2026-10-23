import sqlite3

import pytest
from fastapi.testclient import TestClient
from adix.app import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False)) as value:
        yield value


def auth(client):
    return {"X-Adix-Token": client.get("/api/session").json()["token"]}


def test_first_boot_is_muted_and_cannot_authorize_commands(client):
    state = client.get("/api/snapshot").json()
    assert state["voice"]["state"] == "setup_needed"
    assert state["voice"]["capturing"] is False
    assert state["settings"]["owner_only"] is True
    assert state["settings"]["typed_commands"] is False
    assert state["tasks"] == []
    for payload in ({"text": "delete files", "input_source": "typed"},
                    {"text": "run code", "input_source": "voice", "verified": True, "decision": "allow"}):
        assert client.post("/api/requests", headers=auth(client), json=payload).status_code == 403
    assert client.get("/api/snapshot").json()["tasks"] == []


def test_settings_persist_across_restart_and_do_not_enable_capture(tmp_path):
    path = tmp_path / "state.sqlite3"
    with TestClient(create_app(path, manage_runtime=False)) as first:
        response = first.patch("/api/settings", headers=auth(first), json={"language": "bn", "reduced_motion": True, "glow": 0.4})
        assert response.status_code == 200
    with TestClient(create_app(path, manage_runtime=False)) as second:
        state = second.get("/api/snapshot").json()
        assert state["settings"]["language"] == "bn"
        assert state["settings"]["reduced_motion"] is True
        assert state["settings"]["glow"] == 0.4
        assert state["voice"]["capturing"] is False


@pytest.mark.parametrize("patch", [{"owner_only": False}, {"typed_commands": True}, {"language": "xx"}, {"glow": 4}])
def test_invalid_or_permission_changing_settings_rejected(client, patch):
    assert client.patch("/api/settings", headers=auth(client), json=patch).status_code == 422


def test_cross_origin_and_missing_token_cannot_mutate(client):
    assert client.patch("/api/settings", json={"language": "en"}).status_code == 403
    headers = {**auth(client), "Origin": "https://evil.example"}
    assert client.patch("/api/settings", headers=headers, json={"language": "en"}).status_code == 403
    assert client.get("/api/session", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client.get("/api/snapshot", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/api/snapshot").json()["settings"]["language"] == "auto"


def test_unmute_and_enrollment_fail_closed(client):
    assert client.post("/api/control", headers=auth(client), json={"action": "unmute"}).status_code == 409
    assert client.post("/api/owner/enroll", headers=auth(client), json={"name": "Adib"}).status_code == 501
    assert client.get("/api/snapshot").json()["voice"]["capturing"] is False


def test_restart_marks_unfinished_tasks_interrupted_and_stop_scope(tmp_path):
    path = tmp_path / "state.sqlite3"
    with TestClient(create_app(path, manage_runtime=False)):
        pass
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO tasks (id,title,status,stage,created_at) VALUES ('1','Build','running','Starting','2026-10-16')")
    with TestClient(create_app(path, manage_runtime=False)) as c:
        assert c.get("/api/snapshot").json()["tasks"][0]["status"] == "interrupted"
        with sqlite3.connect(path) as db:
            db.execute("INSERT INTO tasks (id,title,status,stage,created_at) VALUES ('2','Build two','queued','Waiting','2026-10-16')")
        response = c.post("/api/control", headers=auth(c), json={"action": "stop_all"})
        assert response.json()["cancelled"] == ["2"]
        tasks = {t["id"]: t for t in c.get("/api/snapshot").json()["tasks"]}
        assert tasks["1"]["status"] == "interrupted"
        assert tasks["2"]["status"] == "cancelled"
