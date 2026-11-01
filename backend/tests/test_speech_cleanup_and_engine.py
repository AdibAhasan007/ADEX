"""Bounded cancellation and honest local-engine selection; no inference runs."""

import asyncio
import time
import uuid

import pytest

from test_conversation_speech import fixture_wav
from test_speech_provider_policy import CloudFixture, LocalFixture, configured


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["stop", "parent", "persona"])
async def test_uncooperative_speech_retains_ownership_but_cannot_hold_stop(tmp_path, operation):
    from adix.personas import PersonaCoordinator
    from adix.speech.router import SpeechRouter, SpeechRouterError

    settings, _, _ = configured()
    entered, release = asyncio.Event(), asyncio.Event()
    cloud = CloudFixture()

    async def uncooperative(*_args, **_kwargs):
        entered.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            await release.wait()
            return fixture_wav()

    cloud.synthesize = uncooperative
    router = SpeechRouter(settings, LocalFixture(), cloud_client=cloud)
    target = tmp_path / "reply.wav"
    coordinator = PersonaCoordinator(router, tmp_path)
    if operation == "persona":
        task = asyncio.create_task(coordinator.switch("mimi", "bn", str(uuid.uuid4())))
    else:
        task = asyncio.create_task(router.synthesize(
            "Public fixture", router.select("en", "male"), target,
            deadline=time.monotonic() + 15,
        ))
    await entered.wait()
    underlying = router._active
    if operation == "parent":
        task.cancel()
        cleanup = task
    else:
        cleanup = asyncio.create_task(coordinator.cancel() if operation == "persona" else router.cancel())
    try:
        done, _ = await asyncio.wait({cleanup}, timeout=2.75)
        assert cleanup in done, "Stop waited for an uncooperative client beyond its cleanup bound"
        if operation == "parent":
            assert task.cancelled()
        else:
            assert cleanup.result() is True
        assert router._active is underlying and not underlying.done()
        with pytest.raises(SpeechRouterError, match="speech_busy_or_closed"):
            await router.synthesize("Other public fixture", router.select("en", "male"),
                                    tmp_path / "second.wav", deadline=time.monotonic() + 5)
        assert coordinator.active == "adex"
    finally:
        release.set()
        await asyncio.gather(cleanup, task, underlying, return_exceptions=True)
        await router.close()
    assert not list(tmp_path.glob("*.wav"))
    assert not list(tmp_path.glob("*.pending"))


def test_routine_bengali_synthesis_cannot_silently_activate_parler(tmp_path, monkeypatch):
    from adix.speech import conversation_worker, selected
    from adix.speech.conversation_service import prepare_request

    calls = []
    monkeypatch.setattr(selected, "validate_fast_assets", lambda: False)
    monkeypatch.setattr(selected, "synthesize_bengali", lambda *_a, **_k: (
        calls.append("Parler fallback"), fixture_wav())[1])
    target = tmp_path / "speech.pending"
    with pytest.raises(ValueError, match="VITS"):
        conversation_worker.synthesize_request(prepare_request("একটি প্রকাশ্য বাক্য", "bn", "male"), target)
    assert calls == [] and not target.exists()


@pytest.mark.parametrize("gender,speaker", [("male", "Tapan"), ("female", "Rashmi")])
def test_routine_bengali_selects_the_declared_vits_engine(tmp_path, monkeypatch, gender, speaker):
    from adix.speech import bengali, conversation_worker, selected
    from adix.speech.conversation_service import prepare_request

    calls = []
    monkeypatch.setattr(selected, "validate_fast_assets", lambda: True)
    monkeypatch.setattr(bengali, "synthesize_bengali_fast", lambda text, *, speaker: (
        calls.append((text, speaker)), fixture_wav())[1])
    monkeypatch.setattr(selected, "synthesize_bengali", lambda *_a, **_k: pytest.fail("Routine voice used unpinned fallback"))
    target = tmp_path / "speech.pending"
    result = conversation_worker.synthesize_request(prepare_request("একটি প্রকাশ্য বাক্য", "bn", gender), target)
    assert calls == [("একটি প্রকাশ্য বাক্য", speaker)]
    assert result["voice"] == speaker
    assert target.read_bytes() == fixture_wav()
