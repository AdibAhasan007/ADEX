"""Speech routing evidence is independent of microphone/owner/voice-quality acceptance."""

import asyncio
import hashlib
from pathlib import Path
from types import SimpleNamespace
import time

import pytest

from adix.ai.provider_interface import OperationMode
from test_conversation_speech import fixture_wav


class LocalFixture:
    def __init__(self):
        self.calls = []
    async def synthesize_to_file(self, text, language, gender, output):
        self.calls.append((text, language, gender))
        output.write_bytes(fixture_wav())
        return output


class CloudFixture:
    def __init__(self):
        self.calls = []
        self.failure = None
    async def synthesize(self, text, language, gender, model_id, *, deadline):
        self.calls.append((text, language, gender, model_id))
        if self.failure:
            raise self.failure
        return fixture_wav()


def configured(mode="cloud_only"):
    route = {"speech_synthesis": {"provider": "gemini", "model": "gemini-3.8-flash-lite-tts"}}
    provider = {"enabled": True, "provider_type": "gemini"}
    settings = SimpleNamespace(mode=OperationMode(mode), cloud_enabled=True,
                               get_routing=lambda: route, get_provider_config=lambda _: provider)
    return settings, route, provider


@pytest.fixture
def speech(tmp_path):
    from adix.speech.router import SpeechRouter
    settings, route, provider = configured()
    local, cloud = LocalFixture(), CloudFixture()
    router = SpeechRouter(settings, local, cloud_client=cloud)
    return router, settings, route, provider, local, cloud, tmp_path / "reply.wav"


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["local_only", "cloud_only"])
@pytest.mark.parametrize("language,gender,cloud_voice,local_voice", [
    ("en", "male", "Puck", "am_puck"), ("bn", "male", "Puck", "Tapan"),
    ("en", "female", "Aoede", "af_heart"), ("bn", "female", "Aoede", "Rashmi"),
])
async def test_all_persona_language_pairs_use_only_the_selected_mode(speech, mode, language, gender, cloud_voice, local_voice):
    router, settings, _, _, local, cloud, output = speech
    settings.mode = OperationMode(mode)
    selection = router.select(language, gender)
    evidence = await router.synthesize("Public fixture phrase", selection, output, deadline=time.monotonic() + 2)
    assert evidence.selection.voice_id == (cloud_voice if mode == "cloud_only" else local_voice)
    assert evidence.path == output and evidence.audio_sha256 == hashlib.sha256(output.read_bytes()).hexdigest()
    assert len(cloud.calls) == (1 if mode == "cloud_only" else 0)
    assert len(local.calls) == (1 if mode == "local_only" else 0)
    assert evidence.request_sha256 == router.request_digest("Public fixture phrase", selection)


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["route", "disabled", "consent", "model", "wrong_provider"])
async def test_unconfigured_cloud_voice_blocks_without_local_or_network(speech, defect):
    from adix.speech.router import SpeechRouterError
    router, settings, routes, provider, local, cloud, output = speech
    if defect == "route":
        routes.clear()
    elif defect == "disabled":
        provider["enabled"] = False
    elif defect == "consent":
        settings.cloud_enabled = False
    elif defect == "model":
        routes["speech_synthesis"]["model"] = "unsupported-model"
    else:
        routes["speech_synthesis"]["provider"] = "openai"
    with pytest.raises(SpeechRouterError):
        await router.synthesize("Public fixture", router.select("bn", "female"), output, deadline=time.monotonic() + 2)
    assert not output.exists() and local.calls == [] and cloud.calls == []


@pytest.mark.anyio
async def test_cloud_failure_preserves_existing_audio_and_never_falls_back(speech):
    from adix.speech.router import SpeechRouterError
    router, _, _, _, local, cloud, output = speech
    output.write_bytes(b"keep existing")
    cloud.failure = RuntimeError("PRIVATE PROVIDER BODY")
    with pytest.raises(SpeechRouterError) as error:
        await router.synthesize("Public fixture", router.select("en", "male"), output, deadline=time.monotonic() + 2)
    assert "PRIVATE" not in str(error.value)
    assert output.read_bytes() == b"keep existing" and local.calls == [] and len(cloud.calls) == 1
    assert not list(output.parent.glob("*.pending"))


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["stop", "parent", "policy"])
async def test_speech_await_cannot_publish_after_stop_or_policy_change(speech, operation):
    from adix.speech.router import SpeechRouterError
    router, settings, _, _, _, cloud, output = speech
    entered = asyncio.Event()
    async def delayed(*_args, **_kwargs):
        entered.set()
        try:
            if operation == "policy":
                settings.cloud_enabled = False
                await asyncio.sleep(0)
            else:
                await asyncio.Event().wait()
        except asyncio.CancelledError:
            # Even a badly behaved client cannot publish late output.
            return fixture_wav()
        return fixture_wav()
    cloud.synthesize = delayed
    task = asyncio.create_task(router.synthesize("Public fixture", router.select("en", "male"), output, deadline=time.monotonic() + 2))
    await entered.wait()
    if operation == "stop":
        await router.cancel()
    elif operation == "parent":
        task.cancel()
    with pytest.raises((asyncio.CancelledError, SpeechRouterError)):
        await task
    assert not output.exists() and not list(output.parent.glob("*.pending"))


@pytest.mark.anyio
async def test_local_worker_cannot_return_a_different_audio_file(speech):
    from adix.speech.router import SpeechRouterError
    router, settings, _, _, local, _, output = speech
    settings.mode = OperationMode.LOCAL_ONLY
    async def unrelated(*args):
        return Path("unrelated.wav")
    local.synthesize_to_file = unrelated
    with pytest.raises(SpeechRouterError):
        await router.synthesize("Public fixture", router.select("bn", "male"), output, deadline=time.monotonic() + 2)
    assert not output.exists()


@pytest.mark.anyio
async def test_persona_activation_uses_the_same_cloud_selection_as_replies(speech):
    import uuid
    from adix.personas import PersonaCoordinator
    router, _, _, _, local, cloud, output = speech
    coordinator = PersonaCoordinator(router, output.parent)
    result = await coordinator.switch("mimi", "bn", str(uuid.uuid4()))
    assert result["persona"]["active"] == "mimi" and result["persona"]["state"] == "ready"
    assert result["persona"]["voice"] == {"en": "Aoede", "bn": "Aoede"}
    assert result["persona"]["engine"]["provider_id"] == "gemini"
    assert result["persona"]["engine"]["voice_id"] == "Aoede"
    reply = await router.synthesize("Public reply", router.select("bn", coordinator.gender), output, deadline=time.monotonic() + 2)
    assert reply.selection.voice_id == result["persona"]["engine"]["voice_id"]
    assert len(cloud.calls) == 2 and local.calls == []


@pytest.mark.anyio
async def test_persona_rejects_mismatched_speech_evidence_before_theme_commit(speech):
    from dataclasses import replace
    import uuid
    from adix.personas import PersonaCoordinator, PersonaSwitchError
    router, _, _, _, _, _, output = speech
    original = router.synthesize
    async def altered(*args, **kwargs):
        return replace(await original(*args, **kwargs), request_sha256="unrelated request")
    router.synthesize = altered
    coordinator = PersonaCoordinator(router, output.parent)
    with pytest.raises(PersonaSwitchError):
        await coordinator.switch("mimi", "bn", str(uuid.uuid4()))
    assert coordinator.status()["active"] == "adex"
    assert not list(output.parent.glob("*.wav"))
