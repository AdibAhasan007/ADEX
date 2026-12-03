"""Controlled backend enrollment fixtures; no microphone or identity acceptance."""

import asyncio
import base64
import hashlib
import io
import uuid
import wave
from unittest.mock import AsyncMock

import pytest
import numpy as np

from adix.owner.model_service import SpeakerEvidence, canonical_provenance
from adix.owner.pinned_profile import PinnedOwnerProfile
from test_pinned_speaker_engine import audio_fixture


def recordings():
    # Distinct generated waveforms, never real speaker-acceptance evidence.
    result = []
    for index, language in enumerate(("bn", "en", "bn")):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(16000)
            audio.writeframes((np.sin(np.arange(16000) * (0.1 + index * 0.003)) * 5000).astype("<i2").tobytes())
        result.append((language, buffer.getvalue()))
    return result


class Identity:
    state = "verified"
    checked_at = "fixed-setup-attempt"

    def snapshot(self):
        return {"state": self.state, "checked_at": self.checked_at, "expires_at": "fixture-expiry"}


@pytest.fixture
def fixture(tmp_path):
    from adix.owner.enrollment_service import PinnedEnrollmentService
    profile = PinnedOwnerProfile(tmp_path / "pinned.enc")
    identity = Identity()
    speaker = AsyncMock()

    async def extract(data):
        return SpeakerEvidence(tuple([0.0625] * 256), hashlib.sha256(data).hexdigest(), canonical_provenance())

    speaker.extract.side_effect = extract
    account = ["S-1-5-21-1001"]
    ready = {"model_valid": True, "runtime_pinned": True}
    service = PinnedEnrollmentService(profile, speaker, identity, account_sid=lambda: account[0], readiness=lambda: ready)
    return service, profile, speaker, identity, account, ready


@pytest.mark.anyio
async def test_real_backend_evidence_is_encrypted_without_authority(fixture):
    service, profile, speaker, *_ = fixture
    result = await service.enroll(str(uuid.uuid4()), recordings())
    assert result["pinned_enrolled"] and result["sample_count"] == 3
    assert result["authorization_ready"] is False
    assert result["acceptance"] == "not_run"
    assert speaker.extract.await_args_list[0].args == (recordings()[0][1],)
    assert b"S-1-5-21-1001" not in profile.path.read_bytes()
    assert not list(profile.path.parent.glob("*.wav"))


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["unverified", "stamp_missing", "sid_missing", "model", "runtime", "duplicates", "language", "count", "bad_wav", "request_id"])
async def test_invalid_setup_never_starts_worker_or_saves(fixture, defect):
    service, profile, speaker, identity, account, ready = fixture
    data, request_id = recordings(), str(uuid.uuid4())
    if defect == "unverified":
        identity.state = "expired"
    elif defect == "stamp_missing":
        identity.checked_at = None
    elif defect == "sid_missing":
        account[0] = None
    elif defect in ("model", "runtime"):
        ready["model_valid" if defect == "model" else "runtime_pinned"] = False
    elif defect == "duplicates":
        data[1] = ("en", data[0][1])
    elif defect == "language":
        data[0] = ("hi", data[0][1])
    elif defect == "count":
        data = data[:2]
    elif defect == "bad_wav":
        data[2] = ("bn", b"not audio")
    else:
        request_id = "client-score-is-not-identity"
    with pytest.raises(ValueError):
        await service.enroll(request_id, data)
    speaker.extract.assert_not_awaited()
    assert not profile.path.exists()


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["expired", "new_check", "account_changed", "wrong_digest", "wrong_model", "profile_replaced"])
async def test_changed_identity_or_evidence_preserves_previous_profile(fixture, defect):
    service, profile, speaker, identity, account, _ = fixture
    await service.enroll(str(uuid.uuid4()), recordings())
    previous = profile.path.read_bytes()
    original = speaker.extract.side_effect

    async def changed(data):
        result = await original(data)
        if defect == "expired":
            identity.state = "expired"
        elif defect == "new_check":
            identity.checked_at = "replacement-check"
        elif defect == "account_changed":
            account[0] = "S-1-5-21-1002"
        elif defect == "wrong_digest":
            return SpeakerEvidence(result.embedding, "0" * 64, result.provenance_json)
        elif defect == "wrong_model":
            return SpeakerEvidence(result.embedding, result.audio_sha256, "other-model")
        else:
            profile.path.write_bytes(b"external replacement")
        return result

    speaker.extract.side_effect = changed
    with pytest.raises(ValueError):
        await service.enroll(str(uuid.uuid4()), recordings())
    assert profile.path.read_bytes() == (b"external replacement" if defect == "profile_replaced" else previous)


@pytest.mark.anyio
async def test_matching_cancel_joins_work_and_does_not_publish(fixture):
    service, profile, speaker, *_ = fixture
    started = asyncio.Event()
    cleaned = asyncio.Event()

    async def slow(data):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cleaned.set()

    speaker.extract.side_effect = slow
    request_id = str(uuid.uuid4())
    task = asyncio.create_task(service.enroll(request_id, recordings()))
    await started.wait()
    assert await service.cancel(str(uuid.uuid4())) is False
    assert not task.done()
    assert await service.cancel(request_id) is True
    with pytest.raises(asyncio.CancelledError):
        await task
    assert cleaned.is_set()
    assert not profile.path.exists()


@pytest.mark.anyio
async def test_cancel_before_delayed_request_cannot_start_enrollment(fixture):
    service, profile, speaker, *_ = fixture
    request_id = str(uuid.uuid4())
    assert await service.cancel(request_id) is False
    with pytest.raises(ValueError):
        await service.enroll(request_id, recordings())
    speaker.extract.assert_not_awaited()
    assert not profile.path.exists()


@pytest.mark.anyio
async def test_parent_cancellation_and_total_deadline_join_child(fixture):
    service, profile, speaker, *_ = fixture
    service.timeout_s = 0.05
    speaker.extract.side_effect = lambda data: None

    async def hanging(data):
        await asyncio.Event().wait()

    speaker.extract.side_effect = hanging
    with pytest.raises(ValueError, match="deadline"):
        await service.enroll(str(uuid.uuid4()), recordings())
    assert not profile.path.exists()
    service.timeout_s = 150
    task = asyncio.create_task(service.enroll(str(uuid.uuid4()), recordings()))
    await asyncio.sleep(0.02)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert service.running is False


@pytest.mark.anyio
async def test_closed_service_and_used_attempt_cannot_write_again(fixture):
    service, profile, *_ = fixture
    request_id = str(uuid.uuid4())
    await service.enroll(request_id, recordings())
    previous = profile.path.read_bytes()
    with pytest.raises(ValueError):
        await service.enroll(request_id, recordings())
    await service.close()
    with pytest.raises(ValueError):
        await service.enroll(str(uuid.uuid4()), recordings())
    assert profile.path.read_bytes() == previous


def test_strict_base64_decoder_rejects_whitespace_oversize_and_empty():
    from adix.owner.enrollment_service import decode_enrollment_audio
    data = audio_fixture()
    assert decode_enrollment_audio(base64.b64encode(data).decode()) == data
    for invalid in ("", "!!!", "YQ==\n", "A" * 2_666_669):
        with pytest.raises(ValueError):
            decode_enrollment_audio(invalid)


def test_profile_reset_removes_only_pinned_file(fixture):
    _, profile, *_ = fixture
    other = profile.path.parent / "legacy.enc"
    other.write_bytes(b"preserved")
    profile.reset()
    assert not profile.path.exists()
    assert other.read_bytes() == b"preserved"


def test_oversized_profile_read_is_bounded(fixture, monkeypatch):
    _, profile, *_ = fixture
    original = type(profile.path).open

    class Oversized(io.BytesIO):
        def read(self, size=-1):
            assert size == 200_001, "Profile status must not read an unbounded file"
            return b"X" * size

    monkeypatch.setattr(type(profile.path), "open", lambda path, *args, **kwargs: Oversized() if path == profile.path else original(path, *args, **kwargs))
    assert profile.snapshot() is None


@pytest.mark.anyio
async def test_same_pcm_in_different_container_is_still_a_duplicate(fixture):
    service, profile, speaker, *_ = fixture
    data = recordings()
    data[1] = ("en", data[0][1] + b"changed WAV metadata")
    with pytest.raises(ValueError, match="separately"):
        await service.enroll(str(uuid.uuid4()), data)
    speaker.extract.assert_not_awaited()
    assert not profile.path.exists()


@pytest.mark.anyio
async def test_cancellation_after_publication_reports_completed_enrollment(fixture):
    service, profile, speaker, *_ = fixture
    original = speaker.extract.side_effect
    calls = 0

    async def near_publication(data):
        nonlocal calls
        calls += 1
        if calls == 3:
            asyncio.get_running_loop().call_soon(task.cancel)
        return await original(data)

    speaker.extract.side_effect = near_publication
    task = asyncio.create_task(service.enroll(str(uuid.uuid4()), recordings()))
    result = await task
    assert result["pinned_enrolled"] is True
    assert profile.snapshot() is not None
