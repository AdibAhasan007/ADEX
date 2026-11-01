"""Selected recognizer provenance composes with diagnostics without authorizing commands."""

import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from adix.owner.evidence_pipeline import OwnerEvidencePipeline
from adix.owner.model_service import SpeakerEvidence, canonical_provenance
from adix.speech.cloud_recognition import TranscriptionEvidence, cloud_revision, cloud_policy_digest
from adix.speech.recognition_router import RecognitionRouter
from adix.speech.config import REVISION
from test_owner_validation_service import fixture as fixture, audio


def routed_recognition(text):
    routes = {"speech_recognition": {"provider": "gemini", "model": "gemini-3.8-flash"}}
    settings = SimpleNamespace(mode="cloud_only", cloud_enabled=True, get_routing=lambda: routes,
        get_provider_config=lambda _: {"enabled": True, "provider_type": "gemini", "supported_capabilities": ["audio"]})
    async def transcribe(data, language, model, *, deadline):
        return TranscriptionEvidence(text(), language, hashlib.sha256(data).hexdigest(), "gemini", model,
                                     cloud_revision(model), cloud_policy_digest(model), 0.1)
    return RecognitionRouter(settings, AsyncMock(), cloud_client=SimpleNamespace(transcribe=transcribe)), settings


@pytest.mark.anyio
async def test_owned_review_accepts_bound_cloud_transcript_without_calling_it_local_or_authorized():
    data = audio(9)
    digest = hashlib.sha256(data).hexdigest()
    snapshot = SimpleNamespace(revision="synthetic-profile", enrollment_audio_sha256=(), embeddings=((0.0625,) * 256,))
    profile = SimpleNamespace(snapshot=lambda: snapshot)
    speaker = AsyncMock()
    speaker.extract.return_value = SpeakerEvidence(tuple([0.0625] * 256), digest, canonical_provenance())
    recognizer, _ = routed_recognition(lambda: "Raw audible fixture words")
    pipeline = OwnerEvidencePipeline(profile, speaker, recognizer)
    result = await pipeline.review(data, "en", "/api/requests", {"text": "client replacement"})
    assert result.text == "Raw audible fixture words" and result.audio_sha256 == digest
    assert result.authorization_ready is False
    with pytest.raises(PermissionError):
        pipeline.consume_authorized_review(result, result.action)


@pytest.mark.anyio
async def test_comparison_round_is_bound_to_recognizer_and_archives_instead_of_resetting_enrollment(fixture):
    service, profile, *_, state = fixture
    recognizer, settings = routed_recognition(lambda: state["prompt"])
    service.recognizer = recognizer
    original_profile = profile.path.read_bytes()
    challenge = service.challenge("owner", "en", True)
    state["prompt"] = challenge["prompt"]
    result = await service.submit(challenge["challenge_id"], audio(8))
    assert result["trial"]["phrase_match"] is True
    previous_report = service.report_path.read_bytes()
    settings.mode = "local_only"
    assert service.status()["state"] == "stale"
    with pytest.raises(ValueError, match="Archive"):
        service.challenge("owner", "en", True)
    assert service.report_path.read_bytes() == previous_report
    assert profile.path.read_bytes() == original_profile
    assert recognizer.policy_snapshot("en")["model_revision"] == REVISION


def test_misheard_persona_word_is_not_rewritten_to_pass_phrase_scoring():
    from adix.owner.validation_service import _wer
    assert _wer("Hey ADIX play music", "Hey addicts play music") == 0.25
    assert _wer("হে এডিক্স গান চালাও", "হে এডিকস গান চালাও") == 0.25
