"""Integration tests for audio hardware and adversarial trials API."""

import base64
import io
import wave

from fastapi.testclient import TestClient
import numpy as np

from backend.adix.app import create_app


def _make_sample_wav(duration_s: float = 1.0, freq: float = 440.0) -> str:
    n_samples = int(duration_s * 16000)
    t = np.arange(n_samples) / 16000.0
    sig = (0.3 * np.sin(2 * np.pi * freq * t) * 32767).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(sig.tobytes())
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_audio_devices_endpoint(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False)
    with TestClient(app) as client:
        res = client.get("/api/audio/devices")
        assert res.status_code == 200
        data = res.json()
        assert "devices" in data
        assert "total_devices" in data
        assert "default_device" in data
        assert "hardware_status" in data
        assert data["total_devices"] > 0


def test_audio_diagnostics_endpoint(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False)
    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"x-adix-token": token}

        audio_b64 = _make_sample_wav(duration_s=1.0)
        res = client.post("/api/audio/diagnostics", json={"audio_base64": audio_b64}, headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert "rms" in data
        assert "snr_db" in data
        assert "quality_verdict" in data
        assert data["quality_verdict"] == "Optimal / Clean"


def test_owner_adversarial_trials_endpoints(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False)
    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"x-adix-token": token}

        # POST run trials
        run_res = client.post("/api/owner/trials/run", headers=headers)
        assert run_res.status_code == 200
        report = run_res.json()
        assert report["total_trials"] == 8
        assert report["owner_trials_count"] == 3
        assert report["impostor_trials_count"] == 4
        assert report["far_percent"] == 0.0
        assert report["frr_percent"] == 0.0
        assert report["overall_status"] == "PASSED"
        assert len(report["cases"]) == 8

        # GET latest trials
        latest_res = client.get("/api/owner/trials/latest")
        assert latest_res.status_code == 200
        latest_report = latest_res.json()
        assert latest_report["total_trials"] == 8
        assert latest_report["far_percent"] == 0.0
