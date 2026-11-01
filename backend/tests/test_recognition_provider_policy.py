"""Synthetic boundaries only; no microphone, account, or owner acceptance."""

import asyncio
import base64
from dataclasses import replace
import hashlib
import importlib
import io
import json
import struct
import time
from types import SimpleNamespace
from unittest.mock import Mock
import wave

import httpx
import pytest

from adix.speech.config import REVISION
from adix.speech.recognition_service import RecognitionResult


@pytest.fixture
def anyio_backend():
    return "asyncio"


def modules():
    return (importlib.import_module("adix.speech.cloud_recognition"),
            importlib.import_module("adix.speech.recognition_router"))


def audio_fixture(*, rate=16000, seconds=1, active=None, amplitude=2000):
    frames = int(rate * seconds)
    active_frames = frames if active is None else int(rate * active)
    pcm = struct.pack("<h", amplitude) * active_frames + bytes((frames - active_frames) * 2)
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(pcm)
    return output.getvalue()


def response(text="  Hey MIMI, misheard raw words!  ", language="en"):
    return {
        "id": "public-fixture", "object": "interaction", "status": "completed",
        "model": "gemini-3.8-flash", "steps": [{"type": "model_output", "content": [{
            "type": "text", "text": json.dumps({"text": text, "language": language}),
        }]}],
    }


def configured(mode="cloud_only"):
    route = {"speech_recognition": {"provider": "gemini", "model": "gemini-3.8-flash"}}
    provider = {"enabled": True, "provider_type": "gemini", "supported_capabilities": ["audio"]}
    settings = SimpleNamespace(mode=mode, cloud_enabled=True, get_routing=lambda: route,
                               get_provider_config=lambda _: provider)
    return settings, route, provider


class LocalFixture:
    def __init__(self):
        self.calls = []
        self.change = None
        self.error = None
        self.timeout_s = 120.0

    async def transcribe(self, data, language):
        self.calls.append((data, language))
        if self.error:
            raise self.error
        result = RecognitionResult("Local raw words.", "bn" if language == "bn" else "en",
                                   hashlib.sha256(data).hexdigest(), REVISION, 0.01)
        return self.change(result) if self.change else result


class CloudFixture:
    def __init__(self):
        self.calls = []
        self.change = None
        self.error = None

    async def transcribe(self, data, language, model_id, *, deadline):
        self.calls.append((data, language, model_id))
        if self.error:
            raise self.error
        cloud, _ = modules()
        result = cloud.TranscriptionEvidence(
            "  Raw original words.  ", "bn" if language == "bn" else "en",
            hashlib.sha256(data).hexdigest(), "gemini", model_id, cloud.cloud_revision(model_id),
            cloud.cloud_policy_digest(model_id), 0.01,
        )
        return self.change(result) if self.change else result


def router_fixture(mode="cloud_only", **kwargs):
    _, routing = modules()
    settings, route, provider = configured(mode)
    local, cloud = LocalFixture(), CloudFixture()
    router = routing.RecognitionRouter(settings, local, cloud_client=cloud, **kwargs)
    return router, settings, route, provider, local, cloud


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["local_only", "cloud_only", "hybrid"])
@pytest.mark.parametrize("language", ["en", "bn", "auto"])
async def test_modes_use_only_explicit_worker_and_preserve_transcript(mode, language):
    router, _, _, _, local, cloud = router_fixture(mode)
    audio = audio_fixture()
    evidence = await router.transcribe(audio, language)
    assert evidence.audio_sha256 == hashlib.sha256(audio).hexdigest()
    assert evidence.language == ("bn" if language == "bn" else "en")
    assert evidence.provider_id == ("local" if mode == "local_only" else "gemini")
    assert evidence.model_revision == (REVISION if mode == "local_only" else modules()[0].cloud_revision("gemini-3.8-flash"))
    assert evidence.text == ("Local raw words." if mode == "local_only" else "  Raw original words.  ")
    router.validate_evidence(evidence, audio, language)
    assert len(local.calls) == (1 if mode == "local_only" else 0)
    assert len(cloud.calls) == (0 if mode == "local_only" else 1)


@pytest.mark.anyio
async def test_local_default_deadline_uses_worker_timeout_not_cloud_budget():
    _, routing = modules()
    router, _, _, _, local, _ = router_fixture("local_only")
    local.timeout_s = 0.01

    async def slow_transcribe(data, language):
        await asyncio.sleep(0.05)
        return RecognitionResult(
            "Local raw words.", "en", hashlib.sha256(data).hexdigest(), REVISION, 0.05,
        )

    local.transcribe = slow_transcribe
    with pytest.raises(routing.RecognitionRouterError) as failure:
        await router.transcribe(audio_fixture(), "en")
    assert failure.value.code == "deadline_exceeded"


@pytest.mark.anyio
async def test_hybrid_local_route_never_uploads():
    router, _, routes, _, local, cloud = router_fixture("hybrid")
    routes["speech_recognition"] = {"provider": "local", "model": "pinned-whisper-v1"}
    evidence = await router.transcribe(audio_fixture(), "en")
    assert evidence.provider_id == "local" and evidence.model_id == "pinned-whisper-v1"
    assert len(local.calls) == 1 and cloud.calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["route", "model", "provider", "disabled", "capability", "consent"])
async def test_cloud_policy_blocks_before_any_worker(defect):
    _, routing = modules()
    router, settings, routes, provider, local, cloud = router_fixture()
    if defect == "route":
        routes.clear()
    elif defect == "model":
        routes["speech_recognition"]["model"] = "gemini-3.8-flash-tts"
    elif defect == "provider":
        routes["speech_recognition"]["provider"] = "openai"
    elif defect == "disabled":
        provider["enabled"] = False
    elif defect == "capability":
        provider["supported_capabilities"] = ["text"]
    else:
        settings.cloud_enabled = False
    with pytest.raises(routing.RecognitionRouterError):
        await router.transcribe(audio_fixture(), "en")
    assert local.calls == cloud.calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["local_only", "cloud_only"])
async def test_worker_failure_has_no_opposite_fallback_or_private_error(mode):
    _, routing = modules()
    router, _, _, _, local, cloud = router_fixture(mode)
    worker = local if mode == "local_only" else cloud
    worker.error = RuntimeError("private-provider-message")
    with pytest.raises(routing.RecognitionRouterError) as failure:
        await router.transcribe(audio_fixture(), "bn")
    assert "private-provider" not in str(failure.value)
    assert len(local.calls) == (1 if mode == "local_only" else 0)
    assert len(cloud.calls) == (0 if mode == "local_only" else 1)


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["digest", "language", "revision", "model", "policy", "elapsed"])
async def test_cloud_evidence_must_match_input_and_selected_provenance(defect):
    _, routing = modules()
    router, _, _, _, _, cloud = router_fixture()
    changes = {"digest": {"audio_sha256": "0" * 64}, "language": {"language": "bn"},
               "revision": {"model_revision": REVISION}, "model": {"model_id": "other"},
               "policy": {"policy_sha256": "0" * 64}, "elapsed": {"elapsed_seconds": float("nan")}}
    cloud.change = lambda result: replace(result, **changes[defect])
    with pytest.raises(routing.RecognitionRouterError):
        await router.transcribe(audio_fixture(), "en")


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["digest", "language", "revision"])
async def test_local_evidence_keeps_pinned_revision_and_digest(defect):
    _, routing = modules()
    router, _, _, _, local, _ = router_fixture("local_only")
    changes = {"digest": {"audio_sha256": "0" * 64}, "language": {"language": "bn"},
               "revision": {"model_revision": "cloud"}}
    local.change = lambda result: replace(result, **changes[defect])
    with pytest.raises(routing.RecognitionRouterError):
        await router.transcribe(audio_fixture(), "en")


@pytest.mark.anyio
@pytest.mark.parametrize("kwargs", [
    {"seconds": 0.1}, {"amplitude": 1}, {"seconds": 1, "active": 0.1}, {"seconds": 21},
], ids=["short", "quiet", "padded-short", "long"])
async def test_original_audio_activity_gate_runs_before_worker(kwargs):
    _, routing = modules()
    router, _, _, _, local, cloud = router_fixture()
    with pytest.raises(routing.RecognitionRouterError):
        await router.transcribe(audio_fixture(**kwargs), "en")
    assert local.calls == cloud.calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["stop", "parent", "timeout", "policy"])
async def test_late_transcript_is_denied_after_stop_deadline_or_changed_policy(operation):
    _, routing = modules()
    router, settings, _, _, _, cloud = router_fixture()
    entered = asyncio.Event()
    original = cloud.transcribe

    async def delayed(*args, **kwargs):
        entered.set()
        try:
            if operation == "policy":
                settings.cloud_enabled = False
                await asyncio.sleep(0)
            else:
                await asyncio.sleep(10)
        except asyncio.CancelledError:
            pass
        return await original(*args, **kwargs)

    cloud.transcribe = delayed
    task = asyncio.create_task(router.transcribe(audio_fixture(), "en", deadline=time.monotonic() + (0.025 if operation == "timeout" else 2)))
    await entered.wait()
    if operation == "stop":
        await router.cancel()
    elif operation == "parent":
        task.cancel()
    with pytest.raises((asyncio.CancelledError, routing.RecognitionRouterError)):
        await task


@pytest.mark.anyio
async def test_busy_and_closed_router_cannot_start_another_worker():
    _, routing = modules()
    router, _, _, _, _, cloud = router_fixture()
    entered = asyncio.Event()

    async def delayed(*args, **kwargs):
        entered.set()
        await asyncio.sleep(10)

    cloud.transcribe = delayed
    task = asyncio.create_task(router.transcribe(audio_fixture(), "en"))
    await entered.wait()
    with pytest.raises(routing.RecognitionRouterError):
        await router.transcribe(audio_fixture(), "en")
    await router.close()
    with pytest.raises(asyncio.CancelledError):
        await task
    with pytest.raises(routing.RecognitionRouterError):
        await router.transcribe(audio_fixture(), "en")


@pytest.mark.anyio
@pytest.mark.parametrize("budget,reserve,allowed", [(False, True, False), (True, False, False), (True, True, True)])
async def test_cloud_budget_and_durable_reservation_precede_request(budget, reserve, allowed):
    _, routing = modules()
    tracker = Mock()
    tracker.check_budget_limits.return_value = (budget, "public-fixture")
    tracker.reserve_audio_request.return_value = reserve
    router, _, _, _, _, cloud = router_fixture(usage_tracker=tracker)
    if allowed:
        await router.transcribe(audio_fixture(), "en")
        tracker.reserve_audio_request.assert_called_once_with("stt")
    else:
        with pytest.raises(routing.RecognitionRouterError):
            await router.transcribe(audio_fixture(), "en")
    assert len(cloud.calls) == int(allowed)


@pytest.mark.anyio
async def test_supplied_policy_cannot_override_saved_consent():
    _, routing = modules()
    router, settings, _, _, _, cloud = router_fixture()
    policy = router.policy_snapshot("en")
    settings.cloud_enabled = False
    with pytest.raises(routing.RecognitionRouterError):
        await router.transcribe(audio_fixture(), "en", policy)
    assert cloud.calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("language,text", [("en", "  Hey ADEX, raw mistake.  "), ("bn", "  মিমি, ভুল শোনা শব্দ।  ")])
@pytest.mark.parametrize("rate", [8000, 16000, 24000, 48000])
async def test_cloud_inline_contract_preserves_exact_original_words(language, text, rate):
    cloud, _ = modules()
    audio = audio_fixture(rate=rate)
    requests = []

    def handler(request):
        requests.append(request)
        assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/interactions"
        assert request.headers["x-goog-api-key"] == "public-fixture-key"
        payload = json.loads(request.content)
        assert payload["model"] == "gemini-3.8-flash" and payload["store"] is False
        assert set(payload) == {"model", "input", "response_format", "generation_config", "store"}
        assert payload["input"][1] == {"type": "audio", "mime_type": "audio/wav", "data": base64.b64encode(audio).decode("ascii")}
        assert set(payload["input"][0]) == {"type", "text"}
        assert all(name in payload["input"][0]["text"] for name in ("ADEX", "ADIX", "MIMI"))
        assert payload["response_format"]["type"] == "text"
        assert payload["response_format"]["mime_type"] == "application/json"
        assert payload["generation_config"]["max_output_tokens"] <= 4096
        assert payload["generation_config"]["thinking_summaries"] == "none"
        return httpx.Response(200, json=response(text, language))

    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    result = await cloud.CloudRecognitionClient(store, transport=httpx.MockTransport(handler)).transcribe(
        audio, language, "gemini-3.8-flash", deadline=time.monotonic() + 2,
    )
    assert result.text == text and result.language == language
    assert result.audio_sha256 == hashlib.sha256(audio).hexdigest()
    assert result.model_revision != REVISION
    assert len(requests) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["status", "model", "multiple", "schema", "language", "mime", "oversize"])
async def test_cloud_invalid_response_never_yields_transcript(defect):
    cloud, _ = modules()
    body, headers = response(), {"Content-Type": "application/json"}
    if defect == "status":
        body["status"] = "incomplete"
    elif defect == "model":
        body["model"] = "other"
    elif defect == "multiple":
        body["steps"][0]["content"] *= 2
    elif defect == "schema":
        body["steps"][0]["content"][0]["text"] = '{"text":"Hello","language":"en","extra":1}'
    elif defect == "language":
        body = response(language="hi")
    elif defect == "mime":
        headers["Content-Type"] = "text/plain"
    else:
        headers["Content-Length"] = "65537"
    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    tts = cloud.CloudRecognitionClient(store, transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body, headers=headers)))
    with pytest.raises(cloud.CloudRecognitionError):
        await tts.transcribe(audio_fixture(), "en", "gemini-3.8-flash", deadline=time.monotonic() + 2)


@pytest.mark.anyio
@pytest.mark.parametrize("status", [401, 429, 500, 302])
async def test_cloud_failure_is_one_request_with_no_body_or_credential_leak(status, caplog):
    cloud, _ = modules()
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(status, text="private-provider public-fixture-key", headers={"Location": "https://untrusted.invalid"})

    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    with pytest.raises(cloud.CloudRecognitionError) as failure:
        await cloud.CloudRecognitionClient(store, transport=httpx.MockTransport(handler)).transcribe(
            audio_fixture(), "en", "gemini-3.8-flash", deadline=time.monotonic() + 2,
        )
    assert "private-provider" not in str(failure.value) + caplog.text
    assert "public-fixture-key" not in str(failure.value) + caplog.text
    assert len(requests) == 1


@pytest.mark.anyio
async def test_thought_signature_is_not_used_as_transcript():
    cloud, _ = modules()
    body = response("Original speech only.")
    body["steps"].insert(0, {"type": "thought", "signature": "public-opaque-signature"})
    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    result = await cloud.CloudRecognitionClient(store, transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body))).transcribe(
        audio_fixture(), "en", "gemini-3.8-flash", deadline=time.monotonic() + 2,
    )
    assert result.text == "Original speech only."


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["key", "model", "language", "audio", "short", "padded", "deadline"])
async def test_cloud_rejects_invalid_request_before_transport(defect):
    cloud, _ = modules()
    audio, language, model, deadline = audio_fixture(), "en", "gemini-3.8-flash", time.monotonic() + 2
    store, requests = Mock(), []
    store.get_credential.return_value = None if defect == "key" else "public-fixture-key"
    if defect == "model":
        model = "gemini-3.8-flash-tts"
    elif defect == "language":
        language = "hi"
    elif defect == "audio":
        audio = b"not a WAV"
    elif defect == "short":
        audio = audio_fixture(seconds=0.1)
    elif defect == "padded":
        audio = audio_fixture(active=0.1)
    elif defect == "deadline":
        deadline = time.monotonic() - 1

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=response())

    with pytest.raises(cloud.CloudRecognitionError):
        await cloud.CloudRecognitionClient(store, transport=httpx.MockTransport(handler)).transcribe(
            audio, language, model, deadline=deadline,
        )
    assert requests == []


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["cancel", "timeout", "late"])
async def test_cloud_operation_cancels_without_a_late_transcript(operation):
    cloud, _ = modules()
    entered, stopped = asyncio.Event(), asyncio.Event()

    async def handler(_):
        entered.set()
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            if operation == "late":
                return httpx.Response(200, json=response())
            raise
        finally:
            stopped.set()

    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    recognizer = cloud.CloudRecognitionClient(store, transport=httpx.MockTransport(handler))
    task = asyncio.create_task(recognizer.transcribe(
        audio_fixture(), "en", "gemini-3.8-flash", deadline=time.monotonic() + (0.025 if operation != "cancel" else 2),
    ))
    await entered.wait()
    if operation == "cancel":
        with pytest.raises(cloud.CloudRecognitionError) as failure:
            await recognizer.transcribe(audio_fixture(), "en", "gemini-3.8-flash", deadline=time.monotonic() + 2)
        assert failure.value.code == "busy"
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        with pytest.raises(cloud.CloudRecognitionError) as failure:
            await task
        assert failure.value.code == "deadline_exceeded"
    assert stopped.is_set()


class RecognitionFixtureStream(httpx.AsyncByteStream):
    def __init__(self, *, oversized=False, slow_close=False):
        self.oversized, self.slow_close = oversized, slow_close
        self.closed = asyncio.Event()
        self.reads = 0

    async def __aiter__(self):
        for chunk in ([b" " * 32768, b" " * 32769, b"must-not-read"] if self.oversized else []):
            self.reads += 1
            yield chunk

    async def aclose(self):
        try:
            if self.slow_close:
                await asyncio.sleep(10)
        finally:
            self.closed.set()


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["stream", "cleanup"])
async def test_cloud_stream_limit_and_cleanup_are_bounded(kind):
    cloud, _ = modules()
    stream = RecognitionFixtureStream(oversized=kind == "stream", slow_close=kind == "cleanup")
    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    recognizer = cloud.CloudRecognitionClient(store, transport=httpx.MockTransport(lambda _: httpx.Response(
        200 if kind == "stream" else 429, stream=stream, headers={"Content-Type": "application/json"},
    )))
    started = time.monotonic()
    with pytest.raises(cloud.CloudRecognitionError):
        await recognizer.transcribe(audio_fixture(), "en", "gemini-3.8-flash", deadline=time.monotonic() + 2)
    assert stream.closed.is_set() and time.monotonic() - started < 1
    if kind == "stream":
        assert stream.reads == 2


@pytest.mark.anyio
async def test_local_operation_never_reserves_cloud_budget():
    tracker = Mock()
    tracker.check_budget_limits.side_effect = AssertionError("Local has no cloud budget")
    tracker.reserve_audio_request.side_effect = AssertionError("Local cannot upload")
    router, _, _, _, local, cloud = router_fixture("local_only", usage_tracker=tracker)
    await router.transcribe(audio_fixture(), "en")
    assert len(local.calls) == 1 and cloud.calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("defect", ["nonbool_consent", "unhashable_model", "bad_route_map"])
async def test_malformed_saved_policy_fails_safely_before_worker(defect):
    _, routing = modules()
    router, settings, routes, _, local, cloud = router_fixture()
    if defect == "nonbool_consent":
        settings.cloud_enabled = 1
    elif defect == "unhashable_model":
        routes["speech_recognition"]["model"] = []
    else:
        settings.get_routing = lambda: None
    with pytest.raises(routing.RecognitionRouterError):
        await router.transcribe(audio_fixture(), "en")
    assert local.calls == cloud.calls == []


@pytest.mark.anyio
async def test_public_evidence_validation_rejects_huge_elapsed_without_raw_failure():
    _, routing = modules()
    router, _, _, _, _, _ = router_fixture()
    audio = audio_fixture()
    evidence = await router.transcribe(audio, "en")
    with pytest.raises(routing.RecognitionRouterError):
        router.validate_evidence(replace(evidence, elapsed_seconds=10 ** 500), audio, "en")
