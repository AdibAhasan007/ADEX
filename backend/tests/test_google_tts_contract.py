"""Offline public-fixture contract checks; no real account or voice-quality claim."""

import asyncio
import base64
import copy
import io
import json
import struct
import time
import wave
from unittest.mock import Mock

import httpx
import pytest

from adix.speech import google_tts


@pytest.fixture
def anyio_backend():
    return "asyncio"


def wav_fixture(*, rate=24000, channels=1, width=2, frames=2400):
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(width)
        writer.setframerate(rate)
        writer.writeframes(struct.pack("<h", 2000) * (frames * channels * width // 2))
    return output.getvalue()


def interaction(audio=None, *, mime="audio/wav", model="gemini-3.8-flash-tts"):
    return {
        "id": "public-fixture", "object": "interaction", "status": "completed", "model": model,
        "steps": [{"type": "model_output", "content": [{
            "type": "audio", "mime_type": mime,
            "data": base64.b64encode(wav_fixture() if audio is None else audio).decode("ascii"),
        }]}],
    }


def client(handler, *, key="public-fixture-key"):
    store = Mock()
    store.get_credential.return_value = key
    return google_tts.GoogleTTSClient(store, transport=httpx.MockTransport(handler))


async def synthesize(tts, *, text="Hello Adib.", language="en", gender="male",
                     model="gemini-3.8-flash-tts", seconds=2):
    return await tts.synthesize(text, language, gender, model, deadline=time.monotonic() + seconds)


@pytest.mark.anyio
@pytest.mark.parametrize("model", ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"])
@pytest.mark.parametrize("language,gender,voice,text", [
    ("en", "male", "Puck", "Hello Adib."),
    ("en", "female", "Aoede", "Hello Adib."),
    ("bn", "male", "Puck", "আদিব, আমি প্রস্তুত।"),
    ("bn", "female", "Aoede", "আদিব, আমি প্রস্তুত।"),
])
async def test_interactions_wav_is_preserved_and_explicit_request_has_header_auth(
    model, language, gender, voice, text,
):
    requests = []
    expected = wav_fixture()

    def handler(request):
        requests.append(request)
        assert str(request.url) == "https://generativelanguage.googleapis.com/v1beta/interactions"
        assert request.method == "POST"
        assert request.headers["x-goog-api-key"] == "public-fixture-key"
        assert "public-fixture-key" not in str(request.url)
        assert json.loads(request.content) == {
            "model": model,
            "input": [{"type": "user_input", "content": [{"type": "text", "text": text}]}],
            "response_format": {"type": "audio"},
            "generation_config": {"speech_config": [{"voice": voice}]},
        }
        return httpx.Response(200, json=interaction(expected, model=model))

    result = await synthesize(client(handler), text=text, language=language, gender=gender, model=model)
    assert result == expected
    assert len(requests) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("model", [
    "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts",
])
async def test_explicit_legacy_model_wraps_only_declared_pcm(model):
    requests = []
    pcm = struct.pack("<h", 2000) * 2400

    def handler(request):
        requests.append(request)
        assert str(request.url) == (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        )
        assert request.headers["x-goog-api-key"] == "public-fixture-key"
        body = json.loads(request.content)
        assert body["contents"] == [{"parts": [{"text": "Hello Adib."}]}]
        assert body["generationConfig"]["speechConfig"]["voiceConfig"] == {
            "prebuiltVoiceConfig": {"voiceName": "Puck"},
        }
        return httpx.Response(200, json={"candidates": [{
            "finishReason": "STOP", "content": {"parts": [{"inlineData": {
                "mimeType": "audio/L16;codec=pcm;rate=24000",
                "data": base64.b64encode(pcm).decode("ascii"),
            }}]},
        }]})

    result = await synthesize(client(handler), model=model)
    with wave.open(io.BytesIO(result), "rb") as reader:
        assert (reader.getframerate(), reader.getnchannels(), reader.getsampwidth()) == (24000, 1, 2)
        assert reader.readframes(2400) == pcm
    assert len(requests) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("kwargs,code", [
    ({"text": ""}, "invalid_text"), ({"text": " "}, "invalid_text"),
    ({"text": "x" * 4001}, "invalid_text"), ({"text": None}, "invalid_text"),
    ({"text": " " * 4000 + "Hello"}, "invalid_text"),
    ({"text": "\ud800"}, "invalid_text"),
    ({"language": "hi"}, "invalid_language"), ({"language": "auto"}, "invalid_language"),
    ({"gender": "other"}, "invalid_gender"), ({"gender": None}, "invalid_gender"),
    ({"gender": []}, "invalid_gender"),
    ({"model": None}, "unsupported_model"), ({"model": "gemini-latest"}, "unsupported_model"),
    ({"seconds": -1}, "deadline_exceeded"), ({"seconds": 121}, "invalid_deadline"),
    ({"seconds": float("inf")}, "invalid_deadline"),
])
async def test_invalid_input_never_reaches_transport(kwargs, code):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=interaction())

    tts = client(handler)
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(tts, **kwargs)
    assert failure.value.code == code
    assert requests == []


@pytest.mark.anyio
async def test_missing_credential_never_reaches_transport():
    requests = []
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(client(lambda request: requests.append(request), key=None))
    assert failure.value.code == "missing_credential"
    assert requests == []


@pytest.mark.anyio
@pytest.mark.parametrize("status,code", [
    (429, "quota_exceeded"), (401, "authentication_failed"), (403, "authentication_failed"),
    (500, "provider_unavailable"), (302, "provider_unavailable"),
])
async def test_failure_is_safe_and_never_retries_or_follows_redirects(status, code, caplog):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(status, text="private-provider-body public-fixture-key", headers={
            "Location": "https://untrusted.invalid/collect",
        })

    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(client(handler))
    assert failure.value.code == code
    assert len(requests) == 1
    assert "private-provider-body" not in str(failure.value) + caplog.text
    assert "public-fixture-key" not in str(failure.value) + caplog.text


def broken_interaction(case):
    body = interaction()
    part = body["steps"][0]["content"][0]
    if case == "status":
        body["status"] = "incomplete"
    elif case == "model":
        body["model"] = "different-model"
    elif case == "multiple":
        body["steps"][0]["content"].append(copy.deepcopy(part))
    elif case == "base64":
        part["data"] = "invalid!"
    elif case == "mime":
        part["mime_type"] = "audio/l16"
    elif case == "missing_mime":
        del part["mime_type"]
    elif case == "truncated":
        part["data"] = base64.b64encode(wav_fixture()[:-2]).decode("ascii")
    elif case in {"riff_size", "block_align", "byte_rate"}:
        audio = bytearray(wav_fixture())
        if case == "riff_size":
            audio[4:8] = struct.pack("<I", len(audio))
        elif case == "block_align":
            audio[32:34] = struct.pack("<H", 4)
        else:
            audio[28:32] = struct.pack("<I", 1)
        part["data"] = base64.b64encode(audio).decode("ascii")
    elif case == "non_pcm":
        part["data"] = base64.b64encode(b"RIFF" + b"\x00" * 60).decode("ascii")
    elif case in {"stereo", "rate", "width", "short", "long", "silent"}:
        properties = {
            "stereo": {"channels": 2}, "rate": {"rate": 96000}, "width": {"width": 1},
            "short": {"frames": 1}, "long": {"frames": 24000 * 21},
        }
        audio = wav_fixture(**properties.get(case, {}))
        if case == "silent":
            audio = audio[:44] + bytes(len(audio) - 44)
        part["data"] = base64.b64encode(audio).decode("ascii")
    return body


@pytest.mark.anyio
@pytest.mark.parametrize("case", [
    "status", "model", "multiple", "base64", "mime", "missing_mime", "truncated", "riff_size",
    "non_pcm", "stereo", "rate", "width", "short", "long", "silent", "block_align", "byte_rate",
])
async def test_invalid_complete_audio_is_rejected(case):
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(client(lambda _: httpx.Response(200, json=broken_interaction(case))))
    assert failure.value.code in {"invalid_audio", "invalid_response"}


@pytest.mark.anyio
@pytest.mark.parametrize("body,headers", [
    (b"not json", {"Content-Type": "application/json"}),
    (b"{}", {"Content-Type": "text/plain"}),
    (b"{}", {"Content-Type": "application/json", "Content-Length": "3000001"}),
    (b" " * 3000001, {"Content-Type": "application/json"}),
    (json.dumps(interaction(bytes(2000001))).encode(), {"Content-Type": "application/json"}),
], ids=["not-json", "wrong-mime", "large-header", "large-stream", "large-audio"])
async def test_malformed_or_oversized_body_is_rejected(body, headers):
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(client(lambda _: httpx.Response(200, content=body, headers=headers)))
    assert failure.value.code in {"invalid_response", "invalid_audio", "response_too_large"}


@pytest.mark.anyio
async def test_request_timeout_cancels_work_and_has_no_late_result():
    cancelled = asyncio.Event()

    async def handler(_):
        try:
            await asyncio.sleep(10)
        finally:
            cancelled.set()

    start = time.monotonic()
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(client(handler), seconds=0.025)
    assert failure.value.code == "deadline_exceeded"
    assert cancelled.is_set()
    assert time.monotonic() - start < 1


@pytest.mark.anyio
async def test_stop_cancels_transport_and_wrapper_never_publishes(tmp_path):
    entered = asyncio.Event()
    cancelled = asyncio.Event()
    target = tmp_path / "reply.wav"

    async def handler(_):
        entered.set()
        try:
            await asyncio.sleep(10)
        finally:
            cancelled.set()

    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    task = asyncio.create_task(google_tts.synthesize_google_tts(
        "Hello Adib.", "en", "male", target, model_id="gemini-3.8-flash-tts",
        credential_store=store, transport=httpx.MockTransport(handler),
    ))
    await asyncio.wait_for(entered.wait(), 1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert cancelled.is_set()
    await asyncio.sleep(0)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.anyio
async def test_late_transport_response_is_rejected(tmp_path):
    async def handler(_):
        # Simulates an awaitable which swallowed a cancellation before returning.
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            return httpx.Response(200, json=interaction())

    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    result = await google_tts.synthesize_google_tts(
        "Hello Adib.", "en", "male", tmp_path / "reply.wav", timeout=0.025,
        model_id="gemini-3.8-flash-tts", credential_store=store,
        transport=httpx.MockTransport(handler),
    )
    assert result is None
    assert list(tmp_path.iterdir()) == []


class PublicFixtureStream(httpx.AsyncByteStream):
    def __init__(self, chunks, *, wait=False, slow_close=False):
        self.chunks = chunks
        self.wait = wait
        self.slow_close = slow_close
        self.reads = 0
        self.entered = asyncio.Event()
        self.closed = asyncio.Event()

    async def __aiter__(self):
        self.entered.set()
        for chunk in self.chunks:
            self.reads += 1
            yield chunk
        if self.wait:
            await asyncio.sleep(10)

    async def aclose(self):
        try:
            if self.slow_close:
                await asyncio.sleep(10)
        finally:
            self.closed.set()


@pytest.mark.anyio
async def test_stream_body_limit_stops_reading_and_closes_response():
    stream = PublicFixtureStream([b" " * 2_000_000, b" " * 1_000_001, b"never-read"])
    tts = client(lambda _: httpx.Response(
        200, stream=stream, headers={"Content-Type": "application/json"},
    ))
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(tts)
    assert failure.value.code == "response_too_large"
    assert stream.reads == 2
    assert stream.closed.is_set()


@pytest.mark.anyio
async def test_stream_stop_closes_response_and_has_no_output(tmp_path):
    stream = PublicFixtureStream([b'{"status":'], wait=True)
    store = Mock()
    store.get_credential.return_value = "public-fixture-key"
    task = asyncio.create_task(google_tts.synthesize_google_tts(
        "Hello Adib.", "en", "male", tmp_path / "reply.wav", credential_store=store,
        model_id="gemini-3.8-flash-tts", transport=httpx.MockTransport(lambda _: httpx.Response(
            200, stream=stream, headers={"Content-Type": "application/json"},
        )),
    ))
    await asyncio.wait_for(stream.entered.wait(), 1)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert stream.closed.is_set()
    assert list(tmp_path.iterdir()) == []


@pytest.mark.anyio
async def test_error_response_cleanup_is_bounded():
    stream = PublicFixtureStream([], slow_close=True)
    start = time.monotonic()
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(client(lambda _: httpx.Response(429, stream=stream)))
    assert failure.value.code == "quota_exceeded"
    assert stream.closed.is_set()
    assert time.monotonic() - start < 1


@pytest.mark.anyio
@pytest.mark.parametrize("declared", ["1", "999999", "invalid", "-1"])
async def test_invalid_or_inconsistent_content_length_is_rejected(declared):
    body = json.dumps(interaction()).encode()
    tts = client(lambda _: httpx.Response(200, content=body, headers={
        "Content-Type": "application/json", "Content-Length": declared,
    }))
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(tts)
    assert failure.value.code == "invalid_response"


@pytest.mark.anyio
async def test_transport_exception_cannot_expose_key_or_private_text(caplog):
    def handler(request):
        raise httpx.ConnectError("public-fixture-key private-text", request=request)

    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(client(handler))
    assert failure.value.code == "transport_error"
    assert "public-fixture-key" not in str(failure.value) + caplog.text
    assert "private-text" not in str(failure.value) + caplog.text


@pytest.mark.anyio
async def test_unbounded_integer_deadline_is_rejected_without_raw_error():
    tts = client(lambda _: httpx.Response(200, json=interaction()))
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await tts.synthesize("Hello.", "en", "male", "gemini-3.8-flash-tts", deadline=10 ** 500)
    assert failure.value.code == "invalid_deadline"


@pytest.mark.anyio
async def test_unbounded_content_length_is_rejected_without_integer_parse_error():
    tts = client(lambda _: httpx.Response(200, content=b"{}", headers={
        "Content-Type": "application/json", "Content-Length": "9" * 5000,
    }))
    with pytest.raises(google_tts.GoogleTTSError) as failure:
        await synthesize(tts)
    assert failure.value.code == "response_too_large"
