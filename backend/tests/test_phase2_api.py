# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
import base64
import tempfile
from pathlib import Path
from unittest.mock import patch
import pytest
from starlette.testclient import TestClient
from PIL import Image

from adix.app import create_app


@pytest.fixture
def client(tmp_path: Path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False, allow_test_bypass=True)
    app.state.allow_test_bypass = True
    with TestClient(app) as c:
        token = c.get("/api/session").json()["token"]
        c.headers["x-adix-token"] = token
        yield c


def test_api_system_dependencies(client: TestClient):
    res = client.get("/api/system/dependencies")
    assert res.status_code == 200
    data = res.json()
    assert "python" in data
    assert "rust" in data
    assert "tesseract" in data
    assert "ollama" in data


def test_api_system_startup(client: TestClient):
    # GET
    res = client.get("/api/system/startup")
    assert res.status_code == 200
    data = res.json()
    assert "start_on_boot" in data
    assert "start_minimized" in data

    # POST
    post_res = client.post("/api/system/startup", json={
        "start_on_boot": True,
        "start_minimized": True,
        "show_notification": True,
    })
    assert post_res.status_code == 200
    assert post_res.json()["start_on_boot"] is True


def test_api_ocr_extract(client: TestClient):
    with tempfile.TemporaryDirectory() as tmp_dir:
        img_path = Path(tmp_dir) / "test_ocr.png"
        img = Image.new("RGB", (100, 50), color=(255, 255, 255))
        img.save(img_path)
        b64_data = base64.b64encode(img_path.read_bytes()).decode("utf-8")

        with patch("adix.app.perform_document_ocr", return_value={
            "success": True,
            "filename": "test_ocr.png",
            "combined_text": "Extracted invoice content 2026",
            "total_words": 4,
            "engine": "Tesseract OCR",
        }):
            res = client.post("/api/ocr/extract", json={
                "file_base64": b64_data,
                "filename": "test_ocr.png",
                "language": "eng+ben",
            })
            assert res.status_code == 200
            data = res.json()
            assert data["success"] is True
            assert "invoice content" in data["combined_text"]


def test_api_email_config_and_security_gate(client: TestClient):
    # 1. Config
    res = client.post("/api/email/config", json={
        "smtp_host": "smtp.office365.com",
        "smtp_port": 587,
        "username": "adix@example.com",
        "password": "SecretPassword123",
    })
    assert res.status_code == 200
    assert res.json()["configured"] is True
    assert res.json()["password"] == "••••••••"

    # 2. Draft
    draft_res = client.post("/api/email/draft", json={
        "recipients": ["client@example.com"],
        "subject": "Project Proposal",
        "body": "Here is the proposal.",
    })
    assert draft_res.status_code == 200
    assert draft_res.json()["status"] == "draft_ready"

    # 3. Send without explicit confirmation -> MUST BE REJECTED 403
    unconfirmed = client.post("/api/email/send", json={
        "recipients": ["client@example.com"],
        "subject": "Project Proposal",
        "body": "Here is the proposal.",
        "confirmed": False,
    })
    assert unconfirmed.status_code == 403
    assert "Security Gate" in unconfirmed.json()["detail"]

    # 4. Send with explicit confirmation -> Success
    with patch("adix.app.send_email_with_confirmation", return_value={"success": True, "status": "delivered_to_smtp"}):
        confirmed = client.post("/api/email/send", json={
            "recipients": ["client@example.com"],
            "subject": "Project Proposal",
            "body": "Here is the proposal.",
            "confirmed": True,
        })
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "delivered_to_smtp"


def test_api_owner_verify_test(client: TestClient):
    import io
    import wave
    import numpy as np

    buf = io.BytesIO()
    rate = 16000
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        t = np.linspace(0, 1.2, int(rate * 1.2), endpoint=False)
        sig = (0.2 * np.sin(2 * np.pi * 440.0 * t) * 32767).astype("<i2")
        w.writeframes(sig.tobytes())

    b64_audio = base64.b64encode(buf.getvalue()).decode("utf-8")

    res = client.post("/api/owner/verify-test", json={"audio_base64": b64_audio})
    assert res.status_code == 200
    data = res.json()
    assert "decision" in data
    assert "score" in data
    assert "threshold" in data
    assert "owner_enrolled" in data
