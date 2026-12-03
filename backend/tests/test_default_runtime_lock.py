"""Exercise the real default-path factory and open local voice policy."""

from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np

from fastapi.testclient import TestClient
import pytest

from adix.app import create_app
from adix.owner.action_binding import ActionBinding
from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import SpeakerVerifier
from test_owner_validation_service import audio


@pytest.mark.parametrize("profile_kind", ["pinned", "legacy"])
@pytest.mark.parametrize("inherited_bypass", ["0", "1"])
def test_normal_source_factory_keeps_voice_open_without_enrollment_gate(tmp_path, monkeypatch, profile_kind, inherited_bypass):
    monkeypatch.setenv("ADIX_ALLOW_TEST_BYPASS", inherited_bypass)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("ADIX_DATA_DIR", str(tmp_path / "ADIX"))
    monkeypatch.setattr("adix.app.inspect_model", lambda: {"model_valid": True, "runtime_pinned": True})
    # The production launcher uses database=None. Older boundary tests only used
    # an explicit database path, which concealed the default-runtime exception.
    app = create_app(manage_runtime=False)
    with TestClient(app) as client:
        if profile_kind == "legacy":
            app.state.owner_profile.enroll("fixture", embeddings=[[0.1] * 192], sample_count=3)
        else:
            monkeypatch.setattr(app.state.pinned_profile, "snapshot", lambda: SimpleNamespace(embeddings=((0.1,) * 256,)))
            monkeypatch.setattr(app.state.pinned_profile, "status", lambda: {"pinned_enrolled": True, "sample_count": 3, "authorization_ready": False})
        verifier = app.state.verifier.verify_utterance = Mock(side_effect=AssertionError("Legacy verification must not dispatch"))
        token = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        state = client.get("/api/snapshot").json()
        assert state["voice"]["command_authorization_ready"] is True
        assert state["voice"]["capturing"] is False
        assert state["voice"]["state"] == "ready"
        assert client.post("/api/control", json={"action": "unmute"}, headers=token).status_code == 200
        assert client.post("/api/control", json={"action": "mute"}, headers=token).status_code == 200
        # Attacker may replay owner audio but substitute a different typed action.
        assert client.post("/api/voice/interaction", json={"audio_base64": "UklGRg==", "text": "type unrelated content"}, headers=token).status_code != 403
        verifier.assert_not_called()
        assert client.get("/api/tasks").json() == []


def test_legacy_facade_cannot_mint_pinned_model_receipts(tmp_path, monkeypatch):
    profile = OwnerProfileStore(tmp_path / "legacy.enc")
    profile.enroll("fixture", embeddings=[[0.1] * 192], sample_count=3)
    pinned = SimpleNamespace(snapshot=lambda: SimpleNamespace(embeddings=((0.0625,) * 256,), revision="fixture-revision"))
    native = Mock(return_value={"embedding": [0.0625] * 256})
    monkeypatch.setattr("adix.owner.pinned_engine.extract_embedding", native)
    verifier = SpeakerVerifier(profile, pinned_profile=pinned)
    binding = ActionBinding.for_request("POST", "/api/voice/interaction", {"text": "client supplied command"})
    result = verifier.verify_utterance(audio(), transcript="client supplied command", bind_action=binding)
    assert result.decision == "reject"
    assert verifier.verified_receipts == {}
    native.assert_not_called()


def test_pinned_enrollment_cannot_be_authorized_by_an_injected_diagnostic_extractor(tmp_path, monkeypatch):
    profile = OwnerProfileStore(tmp_path / "legacy.enc")
    profile.enroll("fixture", embeddings=[[0.1] * 192], sample_count=3)
    pinned = SimpleNamespace(snapshot=lambda: SimpleNamespace(embeddings=((0.0625,) * 256,), revision="pinned"))
    extractor = Mock()
    extractor.extract.return_value = np.full(256, 0.0625)
    native = Mock(return_value={"embedding": [0.0625] * 256})
    monkeypatch.setattr("adix.owner.pinned_engine.extract_embedding", native)
    verifier = SpeakerVerifier(profile, pinned_profile=pinned, extractor=extractor)
    result = verifier.verify_utterance(audio(), transcript="client command")
    assert result.decision == "reject"
    assert verifier.verified_receipts == {}
    extractor.extract.assert_not_called()
    native.assert_not_called()


def test_new_pinned_enrollment_during_legacy_match_cannot_publish_receipt(tmp_path):
    profile = OwnerProfileStore(tmp_path / "legacy.enc")
    reference = np.full(192, 1 / np.sqrt(192))
    profile.enroll("fixture", embeddings=[reference.tolist()], sample_count=3)
    state = {"pinned": None}
    pinned = SimpleNamespace(snapshot=lambda: state["pinned"])

    def extract(_samples):
        state["pinned"] = SimpleNamespace(embeddings=((0.0625,) * 256,), revision="replacement")
        return reference

    verifier = SpeakerVerifier(profile, pinned_profile=pinned, extractor=SimpleNamespace(extract=extract))
    result = verifier.verify_utterance(audio(), transcript="diagnostic phrase")
    assert result.decision == "reject"
    assert verifier.verified_receipts == {}


def test_pinned_enrollment_invalidates_previously_issued_legacy_receipt(tmp_path):
    profile = OwnerProfileStore(tmp_path / "legacy.enc")
    reference = np.full(192, 1 / np.sqrt(192))
    profile.enroll("fixture", embeddings=[reference.tolist()], sample_count=3)
    state = {"pinned": None}
    pinned = SimpleNamespace(snapshot=lambda: state["pinned"])
    verifier = SpeakerVerifier(profile, pinned_profile=pinned, extractor=SimpleNamespace(extract=lambda _: reference))
    result = verifier.verify_utterance(audio(), transcript="diagnostic phrase")
    assert result.decision == "allow"
    state["pinned"] = SimpleNamespace(embeddings=((0.0625,) * 256,), revision="replacement")
    validation = verifier.validate_receipt(result.request_id, expected_text="diagnostic phrase")
    assert not validation.valid
    assert result.request_id not in verifier.verified_receipts
