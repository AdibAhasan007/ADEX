# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
import base64
import io
import wave
import numpy as np
from starlette.testclient import TestClient

from adix.app import create_app
from adix.desktop import GlobalHotkeyManager, OverlayManager


def make_test_wav(signal: np.ndarray, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        pcm16 = (signal * 32767).astype(np.int16)
        wf.writeframes(pcm16.tobytes())
    return buf.getvalue()


def test_hotkey_manager_registration_and_trigger():
    mgr = GlobalHotkeyManager(enabled=True)
    status = mgr.get_status()
    assert status["enabled"] is True
    assert len(status["shortcuts"]) >= 4

    # Trigger custom shortcut
    triggered = []
    mgr.register_hotkey(
        shortcut_id="custom_test",
        label="Custom Test Shortcut",
        modifiers=["CTRL", "ALT"],
        key="T",
        action="test_action",
        callback=lambda: triggered.append(True),
    )

    res = mgr.trigger("custom_test")
    assert res["success"] is True
    assert res["action"] == "test_action"
    assert len(triggered) == 1

    # Check invalid shortcut
    err = mgr.trigger("non_existent_key")
    assert err["success"] is False


def test_overlay_manager_state_and_toggle():
    om = OverlayManager(visible=False, mode="compact_orb")
    state = om.get_state()
    assert state["visible"] is False
    assert state["mode"] == "compact_orb"

    vis = om.toggle()
    assert vis is True
    assert om.visible is True

    om.set_mode("voice_hud")
    assert om.mode == "voice_hud"

    om.set_position(120, 240)
    assert om.position == {"x": 120, "y": 240}


def test_desktop_hotkey_and_overlay_api(tmp_path):
    db_file = tmp_path / "test.sqlite3"
    app = create_app(database=db_file, manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        # 1. Fetch token
        s_res = client.get("/api/session")
        token = s_res.json()["token"]
        headers = {"x-adix-token": token}

        # 2. Get hotkeys
        hk_res = client.get("/api/desktop/hotkeys")
        assert hk_res.status_code == 200
        hk_data = hk_res.json()
        assert "shortcuts" in hk_data
        assert any(s["id"] == "toggle_overlay" for s in hk_data["shortcuts"])

        # 3. Trigger hotkey via API
        trig_res = client.post("/api/desktop/hotkeys/trigger", json={"shortcut_id": "toggle_overlay"}, headers=headers)
        assert trig_res.status_code == 200
        assert trig_res.json()["action"] == "overlay_toggle"

        # Overlay should now be toggled to visible
        ov_res = client.get("/api/desktop/overlay")
        assert ov_res.status_code == 200
        assert ov_res.json()["visible"] is True

        # 4. Update overlay properties
        up_res = client.post(
            "/api/desktop/overlay",
            json={"mode": "voice_hud", "position": {"x": 200, "y": 300}, "pin_to_top": True},
            headers=headers,
        )
        assert up_res.status_code == 200
        updated = up_res.json()
        assert updated["mode"] == "voice_hud"
        assert updated["position"] == {"x": 200, "y": 300}


def test_audio_calibrate_api(tmp_path):
    db_file = tmp_path / "test.sqlite3"
    app = create_app(database=db_file, manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        # Fetch token
        token = client.get("/api/session").json()["token"]
        headers = {"x-adix-token": token}

        # Generate synthetic 16kHz sine audio (1.2s)
        t = np.linspace(0, 1.2, int(16000 * 1.2), endpoint=False)
        signal = (0.2 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
        wav_bytes = make_test_wav(signal, 16000)
        b64 = base64.b64encode(wav_bytes).decode("ascii")

        cal_res = client.post(
            "/api/audio/calibrate",
            json={"audio_base64": b64, "check_profile": False},
            headers=headers,
        )
        assert cal_res.status_code == 200
        cal_data = cal_res.json()
        assert "signal_quality" in cal_data
        assert cal_data["signal_quality"]["duration_s"] > 0.4
        assert cal_data["signal_quality"]["rms"] > 0.05
        assert "clipped" in cal_data["signal_quality"]
        assert cal_data["signal_quality"]["quality_verdict"] == "Optimal / Clean"
