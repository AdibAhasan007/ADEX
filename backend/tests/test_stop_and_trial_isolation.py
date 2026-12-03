from unittest.mock import AsyncMock, Mock, patch

from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.profile import OwnerProfileStore
from adix.owner.trials import AdversarialTrialsEngine
from adix.owner.verifier import SpeakerVerifier


def test_synthetic_trials_never_use_live_verifier_or_issue_live_receipts(tmp_path):
    profile = OwnerProfileStore(tmp_path / "owner.enc")
    verifier = SpeakerVerifier(profile)
    original = profile._cached
    verifier.verify_utterance = Mock(wraps=verifier.verify_utterance)
    AdversarialTrialsEngine(verifier).run_trials()
    assert verifier.verify_utterance.call_count == 0
    assert profile._cached is original
    assert verifier.verified_receipts == {}


def test_reading_trial_status_does_not_run_or_write_benchmarks(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False)
    with TestClient(app) as client, patch("adix.app.AdversarialTrialsEngine.run_trials") as run:
        response = client.get("/api/owner/trials/latest")
        run.assert_not_called()
        assert response.status_code == 200
        assert response.json()["overall_status"] == "NOT_RUN"


def test_native_emergency_shortcut_stops_tasks_and_mutes_capture(tmp_path):
    app = create_app(tmp_path / "state.sqlite3", manage_runtime=False)
    with TestClient(app) as client:
        task = app.state.store.create_task("Never execute emergency fixture")
        app.state.store.update_task(task["id"], status="running", stage="fixture")
        app.state.capture.capturing = True
        app.state.hotkey.trigger("emergency_stop")
        # The hotkey worker schedules the shared control on the application loop.
        for _ in range(30):
            state = client.get("/api/snapshot").json()
            if not state["voice"]["capturing"] and state["tasks"][0]["status"] == "cancelled":
                break
        assert state["voice"]["capturing"] is False
        assert app.state.store.get_task(task["id"])["status"] == "cancelled"


def test_physical_stop_closes_existing_warm_speech_worker(tmp_path):
    app = create_app(tmp_path / "state.db", manage_runtime=False)
    worker = Mock()
    with TestClient(app) as client, patch("adix.speech.bengali_service.BengaliSpeechService._instance", worker):
        token = client.get("/api/session").json()["token"]
        response = client.post("/api/control", headers={"X-Adix-Token": token}, json={"action": "stop_all"})
        assert response.status_code == 200
        worker.close.assert_called_once()


def test_physical_stop_cancels_backend_recognition_and_shutdown_closes_it(tmp_path):
    app = create_app(tmp_path / "state.db", manage_runtime=False)
    with TestClient(app) as client:
        cancel = app.state.recognition.cancel = AsyncMock(return_value=True)
        close = app.state.recognition.close = AsyncMock()
        token = client.get("/api/session").json()["token"]
        result = client.post("/api/control", headers={"X-Adix-Token": token}, json={"action": "stop_all"})
        assert result.status_code == 200
        assert result.json()["message"] == "Stopped offline recognition"
        cancel.assert_awaited_once()
        assert client.get("/api/snapshot").json()["voice"]["capturing"] is False
    close.assert_awaited_once()


def test_stop_attempts_all_owned_components_even_if_one_cleanup_fails(tmp_path):
    app = create_app(tmp_path / "state.db", manage_runtime=False)
    with TestClient(app) as client:
        original_cancel = app.state.speech.cancel
        app.state.speech.cancel = AsyncMock(side_effect=RuntimeError("fixture cleanup failed"))
        components = [app.state.recognition, app.state.conversation_speech, app.state.builder_operations, app.state.speaker_model, app.state.owner_identity]
        for component in components:
            component.cancel = AsyncMock(return_value=False)
        token = client.get("/api/session").json()["token"]
        response = client.post("/api/control", headers={"X-Adix-Token": token}, json={"action": "stop_all"})
        assert response.status_code == 503
        assert "speech" in response.json()["detail"]
        for component in components:
            component.cancel.assert_awaited_once()
        assert not app.state.capture.capturing
        app.state.speech.cancel = original_cancel
