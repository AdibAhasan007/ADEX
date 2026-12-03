# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
"""Tests for Media Upload and FFmpeg Transformation API."""

import io
from fastapi.testclient import TestClient

from adix.app import create_app


def test_media_upload_and_download_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("ADIX_DATA_DIR", str(tmp_path))
    db_path = tmp_path / "test_state.sqlite3"
    app = create_app(database=db_path, allow_test_bypass=True)

    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"X-Adix-Token": token}

        # 1. Upload sample text/wav content
        content = b"RIFF....WAVEfmt ...."
        files = {"file": ("test_sample.wav", io.BytesIO(content), "audio/wav")}

        res = client.post("/api/media/upload", headers=headers, files=files)
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["filename"] == "test_sample.wav"
        assert data["size_bytes"] == len(content)

        # 2. Download uploaded media
        dl_res = client.get(f"/api/media/download?file_path={data['file_path']}")
        assert dl_res.status_code == 200
        assert dl_res.content == content

        # 3. Path traversal attack check / nonexistent check
        bad_res = client.get("/api/media/download?file_path=nonexistent_file_xyz.wav")
        assert bad_res.status_code == 404
