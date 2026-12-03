"""Unit tests for the Google Gemini TTS voice integration."""

import base64
import io
import struct
from unittest.mock import MagicMock
import wave

import httpx
import pytest

from adix.speech.google_tts import (
    VOICE_MAP,
    get_gemini_api_key,
    pcm_to_wav,
    synthesize_google_tts,
)


def test_voice_map_configuration():
    assert VOICE_MAP["male"] == "Puck"
    assert VOICE_MAP["female"] == "Aoede"


def test_get_gemini_api_key_missing():
    mock_store = MagicMock()
    mock_store.get_credential.return_value = None
    assert get_gemini_api_key(mock_store) is None


def test_get_gemini_api_key_present():
    mock_store = MagicMock()
    mock_store.get_credential.return_value = "AIzaFakeKey12345"
    assert get_gemini_api_key(mock_store) == "AIzaFakeKey12345"


def test_pcm_to_wav_generates_valid_wav(tmp_path):
    target = tmp_path / "test.wav"
    # 24000 samples of 16-bit silence
    pcm = b"\x00\x00" * 24000
    pcm_to_wav(pcm, target, sample_rate=24000)
    assert target.is_file()
    assert target.stat().st_size == 44 + 48000


@pytest.mark.anyio
async def test_synthesize_google_tts_no_key(tmp_path):
    mock_store = MagicMock()
    mock_store.get_credential.return_value = None
    target = tmp_path / "speech.wav"
    result = await synthesize_google_tts(
        "Hello", "en", "male", target, credential_store=mock_store,
        model_id="gemini-3.8-flash-tts",
    )
    assert result is None
    assert not target.exists()


@pytest.mark.anyio
async def test_synthesize_google_tts_invalid_text(tmp_path):
    target = tmp_path / "speech.wav"
    result = await synthesize_google_tts("", "en", "male", target)
    assert result is None


@pytest.mark.anyio
async def test_synthesize_google_tts_success(tmp_path):
    mock_store = MagicMock()
    mock_store.get_credential.return_value = "AIzaFakeKey"
    target = tmp_path / "speech.wav"
    pcm_fixture = struct.pack("<h", 2000) * 24000
    fixture = io.BytesIO()
    with wave.open(fixture, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(24000)
        writer.writeframes(pcm_fixture)
    audio = fixture.getvalue()
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={
        "model": "gemini-3.8-flash-tts", "status": "completed",
        "steps": [{"type": "model_output", "content": [{
            "type": "audio", "mime_type": "audio/wav",
            "data": base64.b64encode(audio).decode("ascii"),
        }]}],
    }))
    result = await synthesize_google_tts(
        "Hello Adib", "en", "male", target, credential_store=mock_store,
        model_id="gemini-3.8-flash-tts", transport=transport,
    )
    assert result == target
    assert target.read_bytes() == audio
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.anyio
async def test_wrapper_without_explicit_model_does_not_read_key_or_request(tmp_path):
    store = MagicMock()
    store.get_credential.side_effect = AssertionError("No implicit credential-driven route")
    requests = []
    result = await synthesize_google_tts(
        "Hello Adib", "en", "male", tmp_path / "reply.wav", credential_store=store,
        transport=httpx.MockTransport(lambda request: requests.append(request)),
    )
    assert result is None
    assert requests == []
    assert list(tmp_path.iterdir()) == []


@pytest.mark.anyio
async def test_failed_wrapper_preserves_existing_file_without_pending_output(tmp_path):
    target = tmp_path / "reply.wav"
    target.write_bytes(b"previous-good-reply")
    store = MagicMock()
    store.get_credential.return_value = "public-fixture-key"
    result = await synthesize_google_tts(
        "Hello Adib", "en", "male", target, credential_store=store,
        model_id="gemini-3.8-flash-tts",
        transport=httpx.MockTransport(lambda _: httpx.Response(429, text="quota")),
    )
    assert result is None
    assert target.read_bytes() == b"previous-good-reply"
    assert list(tmp_path.iterdir()) == [target]
