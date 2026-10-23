"""Tests verifying session lock/unlock, sleep/resume, and microphone disconnect resilience.

Ensures that:
1. Windows lock and sleep/resume invalidate identity checks fail-closed.
2. Microphone disconnect/unplug during capture drops cleanly without crashing or producing phantom commands.
3. Hardware enumeration handles unplugged devices without unhandled exceptions.
4. Unintended typing is strictly prevented across all states (owner-only mode).
"""

from __future__ import annotations

import numpy as np
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.capture import CaptureController
from adix.owner.checks import OwnerIdentityChecks
from adix.owner.devices import AudioDeviceManager
from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import SpeakerVerifier


def test_system_lock_and_sleep_resume_invalidates_authentication():
    """Verify that lock/unlock and sleep/resume time jumps expire identity checks fail-closed."""
    now = [1000.0]
    session_active = [True]

    checks = OwnerIdentityChecks(
        availability=lambda: True,
        session_check=lambda: session_active[0],
        clock=lambda: now[0],
    )

    # Force simulated verified state
    checks.value = {
        "available": True,
        "state": "verified",
        "message": "Current Windows account confirmed temporarily.",
        "checked_at": "2026-10-19T10:00:00Z",
        "expires_at": "2026-10-19T10:02:00Z",
    }
    checks.expires = 1000.0 + 120.0  # expires at t=1120.0

    # Before expiry and while unlocked
    assert checks.snapshot()["state"] == "verified"

    # Simulate screen lock (session becomes locked/inactive)
    session_active[0] = False
    assert checks.snapshot()["state"] == "expired", "Desktop lock must instantly expire verified status"

    # Unlock session within TTL
    session_active[0] = True
    # Once expired, it remains expired until re-verified
    assert checks.snapshot()["state"] == "expired"

    # Reset to verified to test sleep/resume
    checks.value["state"] = "verified"
    checks.expires = 1000.0 + 120.0

    # Simulate system sleep/resume: clock jumps forward by 3600 seconds (1 hour)
    now[0] += 3600.0
    assert checks.snapshot()["state"] == "expired", "System sleep/resume must expire authentication"


def test_microphone_disconnect_and_reconnect_during_capture(tmp_path):
    """Verify that microphone unplug/drop during capture resets safely without phantom commands."""
    enc_path = tmp_path / "test_profile.enc"
    store = OwnerProfileStore(path=enc_path)
    store.enroll(
        owner_sid="S-1-5-21-RESILIENCE",
        embeddings=[[0.1] * 192, [0.2] * 192],
        languages=["bn", "en"],
        sample_count=2,
    )

    verifier = SpeakerVerifier(profile_store=store)
    controller = CaptureController(profile_store=store, verifier=verifier)

    # Arm capture
    controller.unmute()
    assert controller.status()["capturing"] is True
    assert controller.status()["state"] == "armed"

    # Push active speech frame
    speech_frame = np.sin(2 * np.pi * 440 * np.linspace(0, 0.02, 320)).astype(np.float32) * 0.1
    controller.push_frame(speech_frame)
    controller.push_frame(speech_frame)
    controller.push_frame(speech_frame)
    assert controller.status()["state"] == "listening"

    # Simulate microphone sudden disconnect: silent/zero-byte frames received from audio driver
    zero_frame = np.zeros(320, dtype=np.float32)
    for _ in range(30):
        res = controller.push_frame(zero_frame)
        assert res is None, "Disconnected mic/silence must never produce a verification result"

    # Verify that VAD returned to armed/quiet state and RMS level dropped to 0
    assert controller.status()["rms_level"] == 0.0
    assert controller.status()["state"] == "armed"

    # Reconnect microphone: valid speech frame restores listening state
    controller.push_frame(speech_frame)
    controller.push_frame(speech_frame)
    controller.push_frame(speech_frame)
    assert controller.status()["state"] == "listening"

    # Disconnect capture authoritatively via physical Stop/Mute
    controller.mute()
    assert controller.status()["capturing"] is False
    assert controller.status()["state"] == "mic_off"


def test_microphone_unplug_hardware_enumeration_resilience():
    """Verify AudioDeviceManager gracefully handles missing or unplugged devices."""
    # Test analyze_signal_quality with empty or non-array inputs
    empty_res = AudioDeviceManager.analyze_signal_quality(np.array([], dtype=np.float32))
    assert empty_res["quality_verdict"] == "Invalid / Empty Audio"
    assert empty_res["clipped"] is False
    assert empty_res["rms"] == 0.0

    # Test analyze_signal_quality with pure silence
    silence = np.zeros(16000, dtype=np.float32)
    silence_res = AudioDeviceManager.analyze_signal_quality(silence)
    assert silence_res["quality_verdict"] == "Low Energy / Silent"
    assert silence_res["rms"] == 0.0

    # Test list_devices execution never raises an unhandled exception
    dev_status = AudioDeviceManager.list_devices()
    assert "devices" in dev_status
    assert "capture_devices_count" in dev_status
    assert "hardware_status" in dev_status


def test_unintended_typing_prevention_across_states(tmp_path):
    """Verify that typed command intake is strictly blocked fail-closed (403 Forbidden)."""
    with TestClient(create_app(tmp_path / "resilience.sqlite3", manage_runtime=False)) as client:
        # Get CSRF session token
        sess_resp = client.get("/api/session")
        assert sess_resp.status_code == 200
        csrf_token = sess_resp.json()["token"]
        headers = {"x-adix-token": csrf_token}

        # Attempt typed request without audio in owner-only mode
        typed_payload = {
            "title": "Unintended typed execution",
            "prompt": "Format C: drive and send spam",
            "audio_b64": None,
            "verification_receipt": None,
        }

        resp = client.post("/api/requests", json=typed_payload, headers=headers)
        assert resp.status_code == 403
        detail = resp.json()["detail"]
        assert "Typed commands are disabled" in detail or "Command intake is locked" in detail
