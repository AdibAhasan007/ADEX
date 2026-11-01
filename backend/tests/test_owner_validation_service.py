"""Controlled held-out trial orchestration; synthetic fixtures are not acceptance."""

import asyncio
import hashlib
import io
import json
import math
import uuid
import wave
from unittest.mock import AsyncMock

import numpy as np
import pytest

from adix.owner import crypto
from adix.owner.model_service import SpeakerEvidence, canonical_provenance
from adix.owner.pinned_profile import PinnedOwnerProfile
from adix.speech.config import REVISION
from adix.speech.recognition_service import RecognitionResult
from test_pinned_enrollment_service import Identity, recordings


def audio(index=0):
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16000)
        writer.writeframes((np.sin(np.arange(16000) * (0.2 + index * 0.001)) * 5000).astype("<i2").tobytes())
    return output.getvalue()


@pytest.fixture
def fixture(tmp_path):
    from adix.owner.validation_service import OwnerValidationService
    profile = PinnedOwnerProfile(tmp_path / "profile.enc")
    profile.enroll("S-1-5-21-1001", [(language, SpeakerEvidence(tuple([0.0625] * 256), hashlib.sha256(data).hexdigest(), canonical_provenance())) for language, data in recordings()])
    identity = Identity()
    speaker, recognizer = AsyncMock(), AsyncMock()
    account = ["S-1-5-21-1001"]
    ready = {"model_valid": True, "runtime_pinned": True}
    service = OwnerValidationService(profile, speaker, recognizer, identity, tmp_path / "trials.enc", account_sid=lambda: account[0], readiness=lambda: ready)
    state = {"prompt": "Hey ADIX", "score": 1.0}

    async def extract(data):
        # A unit vector with specified cosine to the uniform enrolled vector.
        uniform = np.full(256, 0.0625)
        perpendicular = np.zeros(256)
        perpendicular[0], perpendicular[1] = 1 / math.sqrt(2), -1 / math.sqrt(2)
        score = state["score"]
        vector = uniform * score + perpendicular * math.sqrt(1 - score * score)
        return SpeakerEvidence(tuple(vector.tolist()), hashlib.sha256(data).hexdigest(), canonical_provenance())

    async def transcribe(data, language):
        return RecognitionResult(state["prompt"], language, hashlib.sha256(data).hexdigest(), REVISION, 0.1)

    speaker.extract.side_effect, recognizer.transcribe.side_effect = extract, transcribe
    return service, profile, speaker, recognizer, identity, account, ready, state


async def trial(fixture, kind="owner", language="en", index=0, score=0.9):
    service, *_, state = fixture
    challenge = service.challenge(kind, language, True)
    state.update(prompt=challenge["prompt"], score=score)
    return await service.submit(challenge["challenge_id"], audio(index))


@pytest.mark.anyio
async def test_trial_uses_backend_evidence_and_encrypts_only_minimal_metadata(fixture):
    service, profile, speaker, recognizer, *_, state = fixture
    before = profile.path.read_bytes()
    result = await trial(fixture)
    assert result["trial"]["phrase_match"] is True
    assert result["trial"]["word_error_rate"] == 0
    assert result["trial"]["wake_phrase_match"] is True
    assert result["trial"]["score"] == pytest.approx(0.9)
    assert result["summary"]["counts"]["owner"]["en"] == 1
    assert result["summary"]["authorization_ready"] is False
    assert result["summary"]["liveness"] == "not_validated"
    speaker.extract.assert_awaited_once_with(audio())
    recognizer.transcribe.assert_awaited_once_with(audio(), "en")
    from adix.owner.validation_service import ENTROPY
    raw = service.report_path.read_bytes()
    report = json.loads(crypto.unprotect(raw, entropy=ENTROPY))
    assert "transcript" not in json.dumps(report)
    assert '"embedding"' not in json.dumps(report)
    assert "S-1-5-21" not in json.dumps(report)
    assert state["prompt"] not in json.dumps(report, ensure_ascii=False)
    assert b"owner" not in raw
    assert profile.path.read_bytes() == before
    assert not list(service.report_path.parent.glob("*.wav"))


@pytest.mark.parametrize("defect", ["consent", "consent_int", "kind", "language", "identity", "stamp", "account", "model", "profile"])
def test_invalid_challenge_is_rejected_without_starting_workers(fixture, defect):
    service, profile, speaker, recognizer, identity, account, ready, _ = fixture
    kind, language, consent = "owner", "en", True
    if defect == "consent":
        consent = False
    elif defect == "consent_int":
        consent = 1
    elif defect == "kind":
        kind = "synthetic"
    elif defect == "language":
        language = "hi"
    elif defect == "identity":
        identity.state = "expired"
    elif defect == "stamp":
        identity.checked_at = ""
    elif defect == "account":
        account[0] = None
    elif defect == "model":
        ready["model_valid"] = False
    else:
        profile.reset()
    with pytest.raises(ValueError):
        service.challenge(kind, language, consent)
    speaker.extract.assert_not_awaited()
    recognizer.transcribe.assert_not_awaited()


@pytest.mark.anyio
async def test_backend_transcript_is_not_corrected_to_challenge(fixture):
    service, *_, state = fixture
    challenge = service.challenge("owner", "bn", True)
    state["prompt"] = "ভুল শব্দ শনাক্ত হয়েছে"
    result = await service.submit(challenge["challenge_id"], audio())
    assert result["trial"]["transcript"] == state["prompt"]
    assert result["trial"]["phrase_match"] is False
    assert result["trial"]["word_error_rate"] > 0
    assert result["trial"]["wake_phrase_match"] is False


@pytest.mark.anyio
async def test_candidate_requires_both_speakers_in_both_languages_and_never_grants(fixture):
    service, *_ = fixture
    index = 0
    for kind, score in (("owner", 0.9), ("non_owner", 0.2)):
        for language in ("en", "bn"):
            for _ in range(2):
                await trial(fixture, kind, language, index, score)
                index += 1
                if index < 8:
                    assert service.status()["candidate_threshold"] is None
    summary = service.status()
    assert summary["candidate_threshold"] == pytest.approx(0.55)
    assert summary["state"] == "comparison_available"
    assert summary["authorization_ready"] is False
    assert summary["liveness"] == "not_validated"
    result = await trial(fixture, "replay", "en", index, 0.99)
    assert result["trial"]["phrase_match"] is None
    assert result["trial"]["word_error_rate"] is None
    assert result["summary"]["replay_max"] == pytest.approx(0.99)
    assert result["summary"]["authorization_ready"] is False


@pytest.mark.anyio
async def test_duplicate_audio_and_container_changes_do_not_add_trials(fixture):
    service, *_ = fixture
    await trial(fixture)
    for data in (audio(), audio() + b"ignored-container-padding"):
        challenge = service.challenge("non_owner", "en", True)
        with pytest.raises(ValueError, match="distinct|already|duplicate"):
            await service.submit(challenge["challenge_id"], data)
    assert service.status()["counts"]["owner"]["en"] == 1
    assert service.status()["counts"]["non_owner"]["en"] == 0


@pytest.mark.anyio
async def test_enrollment_audio_cannot_be_claimed_as_heldout(fixture):
    service, _, speaker, *_ = fixture
    challenge = service.challenge("owner", "en", True)
    with pytest.raises(ValueError, match="enrollment|Enrollment"):
        await service.submit(challenge["challenge_id"], recordings()[0][1])
    speaker.extract.assert_not_awaited()


@pytest.mark.anyio
async def test_one_shot_expiry_and_cancel_before_submit(fixture, monkeypatch):
    service, *_ = fixture
    from adix.owner import validation_service
    now = [100.0]
    monkeypatch.setattr(validation_service.time, "monotonic", lambda: now[0])
    challenge = service.challenge("owner", "en", True)
    now[0] = 221.0
    with pytest.raises(ValueError):
        await service.submit(challenge["challenge_id"], audio())
    challenge = service.challenge("owner", "en", True)
    await service.cancel(challenge["challenge_id"])
    with pytest.raises(ValueError):
        await service.submit(challenge["challenge_id"], audio())
    challenge = service.challenge("owner", "en", True)
    await service.cancel(str(uuid.uuid4()))
    await service.submit(challenge["challenge_id"], audio())
    with pytest.raises(ValueError):
        await service.submit(challenge["challenge_id"], audio(1))


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["identity", "stamp", "account", "profile", "speaker_digest", "speaker_model", "vector", "asr_digest", "asr_model", "asr_language", "asr_text"])
async def test_changed_identity_or_wrong_evidence_never_publishes(fixture, defect):
    service, profile, speaker, recognizer, identity, account, _, _ = fixture
    challenge = service.challenge("owner", "en", True)
    original = speaker.extract.side_effect
    original_asr = recognizer.transcribe.side_effect

    async def changed(data):
        evidence = await original(data)
        if defect == "identity":
            identity.state = "expired"
        elif defect == "stamp":
            identity.checked_at = "other-check"
        elif defect == "account":
            account[0] = "different-account"
        elif defect == "profile":
            profile.reset()
        elif defect == "speaker_digest":
            return SpeakerEvidence(evidence.embedding, "0" * 64, evidence.provenance_json)
        elif defect == "speaker_model":
            return SpeakerEvidence(evidence.embedding, evidence.audio_sha256, "other-model")
        elif defect == "vector":
            return SpeakerEvidence((float("nan"),) * 256, evidence.audio_sha256, evidence.provenance_json)
        return evidence

    async def wrong_asr(data, language):
        result = await original_asr(data, language)
        return RecognitionResult("" if defect == "asr_text" else result.text,
                                 "bn" if defect == "asr_language" else result.language,
                                 "0" * 64 if defect == "asr_digest" else result.audio_sha256,
                                 "other" if defect == "asr_model" else result.model_revision, 0.1)

    speaker.extract.side_effect, recognizer.transcribe.side_effect = changed, wrong_asr
    with pytest.raises(ValueError):
        await service.submit(challenge["challenge_id"], audio())
    assert not service.report_path.exists()


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["cancel", "stop", "parent", "timeout", "reset", "close"])
async def test_cancellation_joins_both_workers_without_late_result(fixture, operation):
    service, _, speaker, recognizer, *_ = fixture
    started = [asyncio.Event(), asyncio.Event()]
    cleaned = [asyncio.Event(), asyncio.Event()]

    async def slow(index, *args):
        started[index].set()
        try:
            await asyncio.Event().wait()
        finally:
            await asyncio.sleep(0)
            cleaned[index].set()

    speaker.extract.side_effect = lambda data: slow(0, data)
    recognizer.transcribe.side_effect = lambda data, language: slow(1, data)
    # AsyncMock does not await coroutine-returning synchronous side effects.
    async def slow_speaker(data):
        return await slow(0, data)
    async def slow_asr(data, language):
        return await slow(1, data)
    speaker.extract.side_effect, recognizer.transcribe.side_effect = slow_speaker, slow_asr
    challenge = service.challenge("owner", "en", True)
    if operation == "timeout":
        service.timeout_s = 0.03
    active = asyncio.create_task(service.submit(challenge["challenge_id"], audio()))
    await asyncio.gather(*(event.wait() for event in started))
    assert service.running
    with pytest.raises(ValueError):
        service.challenge("owner", "en", True)
    if operation == "parent":
        active.cancel()
    elif operation == "cancel":
        assert not await service.cancel(str(uuid.uuid4()))
        assert await service.cancel(challenge["challenge_id"])
    elif operation == "stop":
        await service.cancel()
    elif operation in ("reset", "close"):
        await getattr(service, operation)()
    with pytest.raises((asyncio.CancelledError, ValueError)):
        await active
    assert all(event.is_set() for event in cleaned)
    assert not service.running
    assert not service.report_path.exists()


@pytest.mark.anyio
async def test_report_stales_on_profile_change_and_reset_preserves_enrollment(fixture):
    service, profile, *_ = fixture
    await trial(fixture)
    before = profile.path.read_bytes()
    assert service.status()["state"] == "collecting"
    service.report_path.write_bytes(b"corrupt report")
    assert service.status()["state"] == "stale"
    assert service.status()["candidate_threshold"] is None
    await service.reset()
    assert service.status()["state"] == "not_run"
    assert profile.path.read_bytes() == before
    await trial(fixture, index=1)
    profile.reset()
    assert service.status()["state"] == "stale"


@pytest.mark.anyio
async def test_new_comparison_round_archives_stale_bytes_and_preserves_enrollment(fixture):
    service, profile, *_ = fixture
    before = profile.path.read_bytes()
    previous = b"old encrypted comparison fixture"
    service.report_path.parent.mkdir(parents=True, exist_ok=True)
    service.report_path.write_bytes(previous)
    assert service.status()["state"] == "stale"
    result = await service.reset()
    archives = list(service.report_path.parent.glob(f"{service.report_path.stem}.archived-*{service.report_path.suffix}"))
    assert len(archives) == 1
    assert archives[0].read_bytes() == previous
    assert not service.report_path.exists()
    assert profile.path.read_bytes() == before
    assert result["state"] == "not_run"
    assert service.challenge("owner", "en", True)["prompt"]


@pytest.mark.anyio
async def test_archive_failure_does_not_remove_existing_comparisons(fixture, monkeypatch):
    service, *_ = fixture
    service.report_path.parent.mkdir(parents=True, exist_ok=True)
    service.report_path.write_bytes(b"retained comparison fixture")

    def fail_rename(*_args, **_kwargs):
        raise PermissionError("fixture archive unavailable")

    monkeypatch.setattr(type(service.report_path), "rename", fail_rename)
    with pytest.raises(PermissionError, match="archive unavailable"):
        await service.reset()
    assert service.report_path.read_bytes() == b"retained comparison fixture"


@pytest.mark.anyio
async def test_archive_refuses_existing_destination_without_overwrite(fixture, monkeypatch):
    service, *_ = fixture
    service.report_path.write_bytes(b"current fixture")
    identifier = uuid.UUID("d4795cd9-6fea-43a6-8447-dc8a3431289f")
    archive = service.report_path.with_name(f"{service.report_path.stem}.archived-{identifier.hex}{service.report_path.suffix}")
    archive.write_bytes(b"existing history")
    monkeypatch.setattr("adix.owner.validation_service.uuid.uuid4", lambda: identifier)
    with pytest.raises(FileExistsError):
        await service.reset()
    assert service.report_path.read_bytes() == b"current fixture"
    assert archive.read_bytes() == b"existing history"


def test_invalid_audio_or_id_is_bounded_before_workers(fixture):
    service, *_ = fixture
    assert service.status()["state"] == "not_run"
    assert service.status()["authorization_ready"] is False
