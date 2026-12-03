# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
"""Integration tests for specialist API endpoints."""

from fastapi.testclient import TestClient

from backend.adix.app import create_app


def test_specialist_career_api(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)
    client = TestClient(app)

    token = client.get("/api/session").json()["token"]
    headers = {"x-adix-token": token}

    # GET roles
    roles_res = client.get("/api/career/roles")
    assert roles_res.status_code == 200
    roles = roles_res.json()["roles"]
    assert len(roles) > 0

    # POST match
    cv_text = "Experienced software engineer with Python, FastAPI, Docker, and Linux."
    match_res = client.post(
        "/api/career/match",
        json={"cv_text": cv_text, "filter": "OpenAI"},
        headers=headers,
    )
    assert match_res.status_code == 200
    data = match_res.json()
    assert "Python" in data["candidate_skills"]
    assert len(data["matches"]) == 1
    assert data["matches"][0]["company"] == "OpenAI"
    assert data["matches"][0]["score"] >= 50


def test_specialist_media_api(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)
    client = TestClient(app)

    token = client.get("/api/session").json()["token"]
    headers = {"x-adix-token": token}

    # GET status
    status_res = client.get("/api/media/status")
    assert status_res.status_code == 200
    status_data = status_res.json()
    assert "ready" in status_data
    assert "instructions" in status_data

    # POST probe with nonexistent file
    probe_res = client.post(
        "/api/media/probe",
        json={"file_path": str(tmp_path / "missing.mp4")},
        headers=headers,
    )
    assert probe_res.status_code == 404


def test_specialist_documents_api(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)
    client = TestClient(app)

    token = client.get("/api/session").json()["token"]
    headers = {"x-adix-token": token}

    # POST summarize
    doc_text = "ADIX operates offline with zero cloud dependency. Ensure local models are cached. Review tests daily."
    sum_res = client.post("/api/documents/summarize", json={"text": doc_text}, headers=headers)
    assert sum_res.status_code == 200
    sum_data = sum_res.json()
    assert "ADIX operates offline" in sum_data["executive_summary"]
    assert len(sum_data["action_items"]) > 0

    # POST draft-email
    email_res = client.post(
        "/api/documents/draft-email",
        json={
            "intent": "Follow up on Flutter architecture review",
            "recipient": "Sarah",
            "tone": "professional",
            "context": "Reviewed the native platform channel bindings.",
        },
        headers=headers,
    )
    assert email_res.status_code == 200
    email_data = email_res.json()
    assert email_data["to"] == "Sarah"
    assert "flutter architecture review" in email_data["body"].lower()
    assert "Adib Ahasan Chowdhury" in email_data["body"]

    # POST research-brief
    brief_res = client.post(
        "/api/documents/research-brief",
        json={
            "topic": "Zero-Latency Local Whisper Transcriptions",
            "notes": "Testing int8 quantization on RTX 4060 GPU.",
        },
        headers=headers,
    )
    assert brief_res.status_code == 200
    brief_data = brief_res.json()
    assert "Zero-Latency Local Whisper Transcriptions" in brief_data["title"]
    assert len(brief_data["key_findings"]) >= 3
    assert len(brief_data["next_steps"]) > 0
