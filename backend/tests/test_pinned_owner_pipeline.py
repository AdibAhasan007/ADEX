"""Synthetic enrollment/evidence composition tests never enable command intake."""

import hashlib
from unittest.mock import AsyncMock

import pytest

from adix.owner.model_service import SpeakerEvidence, canonical_provenance
from adix.speech.config import REVISION
from adix.speech.recognition_service import RecognitionResult
from test_pinned_speaker_engine import audio_fixture


def evidence(key):
    return SpeakerEvidence(tuple([0.0625] * 256), hashlib.sha256(key.encode()).hexdigest(), canonical_provenance())


def samples():
    return [("bn", evidence("bn-1")), ("en", evidence("en-1")), ("bn", evidence("bn-2"))]


def test_pinned_profile_is_separate_encrypted_and_not_command_acceptance(tmp_path):
    from adix.owner.pinned_profile import PinnedOwnerProfile
    store = PinnedOwnerProfile(tmp_path / "pinned.enc")
    status = store.enroll("fixture-owner-sid", samples())
    assert status["pinned_enrolled"]
    assert status["authorization_ready"] is False
    assert status["acceptance"] == "not_run"
    assert b"fixture-owner-sid" not in store.path.read_bytes()
    assert not list(tmp_path.glob("*.wav"))
    assert "embedding" not in str(status)


@pytest.mark.parametrize("bad_samples", [
    [("bn", evidence("one"))] * 3,
    [("en", evidence("one")), ("en", evidence("two")), ("en", evidence("three"))],
    [("hi", evidence("one")), ("en", evidence("two")), ("bn", evidence("three"))],
    [("bn", SpeakerEvidence(tuple([0.1] * 192), "0" * 64, canonical_provenance())), *samples()[1:]],
    [("bn", SpeakerEvidence(tuple([0.0625] * 256), "0" * 64, "diagnostic")), *samples()[1:]],
])
def test_invalid_pinned_enrollment_does_not_replace_saved_profile(tmp_path, bad_samples):
    from adix.owner.pinned_profile import PinnedOwnerProfile
    store = PinnedOwnerProfile(tmp_path / "pinned.enc")
    store.enroll("fixture-owner", samples())
    original = store.path.read_bytes()
    with pytest.raises(ValueError):
        store.enroll("fixture-owner", bad_samples)
    assert store.path.read_bytes() == original


@pytest.mark.anyio
async def test_backend_text_and_action_integrity_are_composed_without_unlocking(tmp_path):
    from adix.owner.pinned_profile import PinnedOwnerProfile
    from adix.owner.evidence_pipeline import OwnerEvidencePipeline
    data = audio_fixture()
    digest = hashlib.sha256(data).hexdigest()
    store = PinnedOwnerProfile(tmp_path / "pinned.enc")
    store.enroll("fixture-owner", samples())
    speaker = AsyncMock()
    speaker.extract.return_value = SpeakerEvidence(tuple([0.0625] * 256), digest, canonical_provenance())
    recognizer = AsyncMock()
    recognizer.transcribe.return_value = RecognitionResult("backend fixture text", "en", digest, REVISION, 0.1)
    pipeline = OwnerEvidencePipeline(store, speaker, recognizer)
    result = await pipeline.review(data, "auto", "/api/requests", {"text": "forged client text", "input_source": "voice"})
    assert result.text == "backend fixture text"
    assert result.score == pytest.approx(1.0)
    assert result.authorization_ready is False
    from adix.owner.action_binding import ActionBinding
    assert result.action == ActionBinding.for_request("POST", "/api/requests", {"text": result.text, "input_source": "voice"})
    with pytest.raises(PermissionError, match="accepted"):
        pipeline.consume_authorized_review(result, result.action)
    speaker.extract.assert_awaited_once_with(data)
    recognizer.transcribe.assert_awaited_once_with(data, "auto")


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["speaker_audio", "asr_audio", "asr_revision", "speaker_model", "profile_changed"])
async def test_unbound_pipeline_evidence_is_rejected(tmp_path, defect):
    from adix.owner.pinned_profile import PinnedOwnerProfile
    from adix.owner.evidence_pipeline import OwnerEvidencePipeline
    data = audio_fixture()
    digest = hashlib.sha256(data).hexdigest()
    store = PinnedOwnerProfile(tmp_path / "pinned.enc")
    store.enroll("fixture-owner", samples())
    speaker, recognizer = AsyncMock(), AsyncMock()
    speaker.extract.return_value = SpeakerEvidence(tuple([0.0625] * 256), "0" * 64 if defect == "speaker_audio" else digest, "wrong" if defect == "speaker_model" else canonical_provenance())
    recognizer.transcribe.return_value = RecognitionResult("backend fixture", "en", "0" * 64 if defect == "asr_audio" else digest, "wrong" if defect == "asr_revision" else REVISION, 0.1)
    if defect == "profile_changed":
        async def changed(*args):
            store.enroll("replacement", samples())
            return recognizer.transcribe.return_value
        recognizer.transcribe.side_effect = changed
    with pytest.raises(ValueError):
        await OwnerEvidencePipeline(store, speaker, recognizer).review(data, "en", "/api/requests", {})
