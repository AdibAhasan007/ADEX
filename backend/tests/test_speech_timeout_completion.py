"""An expired asyncio deadline cannot be undone by a cancellation-swallowing worker."""

import asyncio
import time

import pytest


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["recognition", "speech"])
async def test_expired_timeout_rejects_even_if_monotonic_deadline_is_still_ahead(tmp_path, monkeypatch, kind):
    from test_recognition_provider_policy import audio_fixture, router_fixture
    from test_speech_provider_policy import CloudFixture, LocalFixture, configured
    from adix.speech.recognition_router import RecognitionRouterError
    from adix.speech.router import SpeechRouter, SpeechRouterError

    if kind == "recognition":
        router, _, _, _, _, client = router_fixture()
        original = client.transcribe
    else:
        settings, _, _ = configured()
        client = CloudFixture()
        router = SpeechRouter(settings, LocalFixture(), cloud_client=client)
        original = client.synthesize

    async def swallow_timeout(*args, **kwargs):
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            pass
        return await original(*args, **kwargs)

    setattr(client, "transcribe" if kind == "recognition" else "synthesize", swallow_timeout)
    actual_timeout = asyncio.timeout
    # Model a timer firing before a coarse host monotonic clock observes its
    # boundary. The context's expired state is authoritative on every platform.
    monkeypatch.setattr(asyncio, "timeout", lambda _seconds: actual_timeout(0))
    deadline = time.monotonic() + 5
    output = tmp_path / "reply.wav"
    with pytest.raises((RecognitionRouterError, SpeechRouterError)) as error:
        if kind == "recognition":
            await router.transcribe(audio_fixture(), "en", deadline=deadline)
        else:
            await router.synthesize("Public fixture", router.select("en", "male"), output, deadline=deadline)
    assert error.value.code in {"deadline_exceeded", "speech_deadline_exceeded"}
    assert not output.exists()
