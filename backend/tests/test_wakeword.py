"""Unit tests for offline wake word detector and acoustic activation."""

from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.capture import CaptureController
from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import SpeakerVerifier
from adix.speech.wakeword import WakeWordDetector


def test_positive_english_and_bengali_wake_phrases():
    """Verify that authorized wake words trigger positive detection in both languages."""
    detector = WakeWordDetector()

    # English phrases
    assert detector.detect_phrase("Hey ADIX")["detected"] is True
    assert detector.detect_phrase("adix")["detected"] is True
    assert detector.detect_phrase("OK ADIX, please listen")["detected"] is True
    assert detector.detect_phrase("Hey ADIX assistant")["detected"] is True

    # Bengali phrases
    assert detector.detect_phrase("এই এডিক্স")["detected"] is True
    assert detector.detect_phrase("এডিক্স")["detected"] is True
    assert detector.detect_phrase("শুনুন এডিক্স")["detected"] is True
    assert detector.detect_phrase("হ্যালো এডিক্স, শুনছেন?")["detected"] is True


def test_negative_non_trigger_phrases_fail_closed():
    """Verify that non-trigger phrases and third-party wake words produce zero false wakes."""
    detector = WakeWordDetector()

    negatives = [
        "Hey Siri",
        "OK Google",
        "Alexa",
        "Hello Cortana",
        "Just a random conversation with someone else",
        "We are running python pytest tests",
        "The weather is nice today",
        "",
        "   ",
    ]

    for phrase in negatives:
        res = detector.detect_phrase(phrase)
        assert res["detected"] is False, f"False wake triggered on: '{phrase}'"
        assert res["matched_phrase"] is None


def test_physical_mute_interlock_blocks_wake_detection(tmp_path):
    """Verify that when microphone capture is muted or stopped, wake detection is disabled."""
    store = OwnerProfileStore(path=tmp_path / "owner.enc")
    store.enroll(owner_sid="S-OWNER", embeddings=[[0.1] * 192], languages=["bn", "en"], sample_count=1)
    verifier = SpeakerVerifier(profile_store=store)
    controller = CaptureController(profile_store=store, verifier=verifier)

    detector = WakeWordDetector(capture_controller=controller)

    # Initial state is mic_off / uncapturing
    assert controller.capturing is False
    res = detector.detect_phrase("Hey ADIX")
    assert res["detected"] is False
    assert "muted" in res["reason"] or "disabled" in res["reason"]

    # Unmute and arm capture
    controller.unmute()
    assert controller.capturing is True
    res_armed = detector.detect_phrase("Hey ADIX")
    assert res_armed["detected"] is True

    # Acoustic event should transition armed state to listening
    event_res = detector.process_acoustic_event("এই এডিক্স")
    assert event_res["detected"] is True
    assert controller.state == "listening"

    # Emergency physical Stop
    controller.stop()
    assert controller.capturing is False
    assert detector.detect_phrase("Hey ADIX")["detected"] is False


def test_wakeword_detect_api_endpoint(tmp_path):
    """Verify POST /api/speech/wakeword/detect endpoint with session authentication."""
    with TestClient(create_app(tmp_path / "wake_state.sqlite3", manage_runtime=False)) as client:
        sess_resp = client.get("/api/session")
        token = sess_resp.json()["token"]
        headers = {"x-adix-token": token}

        # Send positive wake word
        resp = client.post("/api/speech/wakeword/detect", json={"phrase": "Hey ADIX"}, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "detected" in data
        assert "confidence" in data
