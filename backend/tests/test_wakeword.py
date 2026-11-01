# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
"""Wake phrase parsing is diagnostic evidence, never acoustic detection or identity."""

import pytest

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

    # Client-provided text is diagnostic only and cannot change capture state.
    event_res = detector.process_acoustic_event("এই এডিক্স")
    assert event_res["detected"] is True
    assert controller.state == "armed"
    assert event_res["authorization_ready"] is False

    # Emergency physical Stop
    controller.stop()
    assert controller.capturing is False
    assert detector.detect_phrase("Hey ADIX")["detected"] is False


def test_wakeword_detect_api_endpoint(tmp_path):
    """Verify POST /api/speech/wakeword/detect endpoint with session authentication."""
    with TestClient(create_app(tmp_path / "wake_state.sqlite3", manage_runtime=False, allow_test_bypass=True)) as client:
        sess_resp = client.get("/api/session")
        token = sess_resp.json()["token"]
        headers = {"x-adix-token": token}

        # Send positive wake word
        resp = client.post("/api/speech/wakeword/detect", json={"phrase": "Hey ADIX"}, headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "detected" in data
        assert "confidence" in data


@pytest.mark.parametrize("phrase", [
    "radix", "radixes", "adixify", "Hey ADIXation", "myadix", "hey adix2",
    "এডিক্সের", "এডিক্সকে", "এইএডিক্স", "হ্যালোএডিক্স", "এডিক্স‍এর",
    "Tell me about adix", "This quote says hey adix", "আমার এডিক্স কেমন আছে",
    "edix", "adex", "addix",
])
def test_only_complete_prefix_tokens_match(phrase):
    assert WakeWordDetector().detect_phrase(phrase)["detected"] is False


@pytest.mark.parametrize("phrase,expected,language", [
    ("  HEY, ADIX! Start now.", "hey adix", "en"),
    ("Hey ADIX assistant, listen", "hey adix assistant", "en"),
    ("এই এডিক্স। শোনো", "এই এডিক্স", "bn"),
    ("হ্যালো এডিক্স, শুনছেন?", "হ্যালো এডিক্স", "bn"),
])
def test_exact_transcript_prefix_has_no_acoustic_or_identity_claim(phrase, expected, language):
    result = WakeWordDetector().detect_phrase(phrase)
    assert result["detected"] is True
    assert result["matched_phrase"] == expected
    assert result["language"] == language
    assert result["evidence"] == "transcript_only"
    assert result["authorization_ready"] is False


@pytest.mark.parametrize("phrase", [None, 42, ["hey adix"], "adix\x00anything", "adix " + "x" * 4000])
def test_invalid_or_oversized_transcripts_fail_closed(phrase):
    result = WakeWordDetector().detect_phrase(phrase)
    assert result["detected"] is False
    assert result["authorization_ready"] is False


def test_audio_detector_reports_unavailable_without_loading_native_engine(monkeypatch):
    import builtins

    original_import = builtins.__import__
    native_imports = []

    def guarded_import(name, *args, **kwargs):
        if name in {"numpy", "engines", "adix.speech.engines"}:
            native_imports.append(name)
            raise AssertionError("Raw wake detection must not load an unowned inference engine.")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    result = WakeWordDetector().detect_audio(b"not-an-audio-file", sample_rate=0)
    assert native_imports == []
    assert result["detected"] is False
    assert result["state"] == "unavailable"
    assert result["matched_phrase"] is None
    assert result["authorization_ready"] is False


def test_half_duplex_and_stop_block_even_diagnostic_matching():
    class Capture:
        capturing = True
        half_duplex_muted = True
        state = "speaking_muted"

    capture = Capture()
    detector = WakeWordDetector(capture_controller=capture)
    assert detector.process_acoustic_event("Hey ADIX")["detected"] is False
    assert capture.state == "speaking_muted"
    capture.half_duplex_muted = False
    capture.capturing = False
    capture.state = "mic_off"
    assert detector.process_acoustic_event("Hey ADIX")["detected"] is False
    assert capture.state == "mic_off"


def test_acoustic_spotter_delegation_when_provided():
    class DummySpotter:
        def detect(self, audio, sample_rate):
            return {
                "detected": True,
                "matched_phrase": "hey adix",
                "confidence": 1.0,
                "language": "en",
                "state": "acoustic_detected",
                "evidence": "acoustic_spotter",
                "authorization_ready": False,
            }

    detector = WakeWordDetector(acoustic_spotter=DummySpotter())
    res = detector.detect_audio(b"dummy_pcm", sample_rate=16000)
    assert res["detected"] is True
    assert res["matched_phrase"] == "hey adix"
    assert res["state"] == "acoustic_detected"
    assert res["authorization_ready"] is False


def test_acoustic_spotter_blocked_by_physical_mute():
    class Capture:
        capturing = False
        half_duplex_muted = False

    class DummySpotter:
        def detect(self, audio, sample_rate):
            raise AssertionError("Spotter must not be invoked when capture is disabled.")

    detector = WakeWordDetector(capture_controller=Capture(), acoustic_spotter=DummySpotter())
    res = detector.detect_audio(b"dummy_pcm", sample_rate=16000)
    assert res["detected"] is False
    assert res["state"] == "disabled"
    assert res["authorization_ready"] is False


def test_sherpa_acoustic_spotter_input_validation(tmp_path):
    import numpy as np
    from adix.speech.acoustic_spotter import SherpaAcousticWakeSpotter

    spotter = SherpaAcousticWakeSpotter(assets_dir=tmp_path / "models")

    # Sample rate must be 16000 Hz
    res_rate = spotter.detect(np.zeros(3200, dtype=np.float32), sample_rate=44100)
    assert res_rate["detected"] is False
    assert res_rate["state"] == "unsupported_sample_rate"

    # Too short (<100ms)
    res_short = spotter.detect(np.zeros(500, dtype=np.float32), sample_rate=16000)
    assert res_short["detected"] is False
    assert res_short["state"] == "audio_too_short"

    # Too long (>10s)
    res_long = spotter.detect(np.zeros(16000 * 11, dtype=np.float32), sample_rate=16000)
    assert res_long["detected"] is False
    assert res_long["state"] == "audio_too_long"

    # Non-finite values (NaN / inf)
    bad_samples = np.zeros(3200, dtype=np.float32)
    bad_samples[10] = float("nan")
    res_nan = spotter.detect(bad_samples, sample_rate=16000)
    assert res_nan["detected"] is False
    assert res_nan["state"] == "invalid_samples"

    # Missing model files fail closed
    res_missing = spotter.detect(np.zeros(3200, dtype=np.float32), sample_rate=16000)
    assert res_missing["detected"] is False
    assert res_missing["state"] == "unavailable"
    assert res_missing["authorization_ready"] is False
