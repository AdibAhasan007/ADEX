"""Controlled response-stage regressions; no real models, speech or microphone."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient
import pytest

from adix.app import conversation_generation_timeout, create_app
from adix.speech.conversation_service import ConversationSpeechError
from test_owner_validation_service import audio


@pytest.fixture
def voice(tmp_path, monkeypatch):
    monkeypatch.setenv("ADIX_DATA_DIR", str(tmp_path / "runtime"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setattr("adix.app.get_realtime_metrics", lambda: {})
    app = create_app(tmp_path / "state.db", manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        app.state.owner_profile.enroll("synthetic fixture", embeddings=[[0.1] * 192], sample_count=3)
        app.state.screen.get_active_window_info = Mock(return_value={})
        app.state.ai_router.generate = AsyncMock(return_value=SimpleNamespace(text="Light scatters in the atmosphere."))
        app.state.ai.model.generate = AsyncMock(return_value={"text": "Unexpected second model attempt."})

        async def synthesized(_text, _language, _gender, output, _service):
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(audio())
            return output

        speech = AsyncMock(side_effect=synthesized)
        # The isolated runner replaces this helper; retain controlled output and
        # failure behavior without starting a native Voice worker.
        monkeypatch.setattr("adix.app.synthesize_conversation_audio", speech)
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        yield app, client, headers, speech


def post(client, headers, language="en"):
    return client.post("/api/voice/interaction", headers=headers, json={
        "text": "Explain why the sky is blue.", "language": language,
    })


def test_generation_deadline_allows_local_model_cold_start(voice):
    app, _, _, _ = voice
    provider_id, _, _ = app.state.ai_router.select_route(task="general_chat")
    provider = app.state.ai_registry.get_provider(provider_id)
    assert provider is not None
    original_timeout = provider.config.timeout_seconds
    provider.config.timeout_seconds = 60.0
    try:
        assert conversation_generation_timeout(app, "general_chat") == 65.0
    finally:
        provider.config.timeout_seconds = original_timeout


@pytest.mark.parametrize("failure,status,code", [
    (TimeoutError("PRIVATE-GENERATION-DETAIL"), 504, "generation_timeout"),
    (RuntimeError("PRIVATE-GENERATION-DETAIL"), 503, "generation_unavailable"),
])
def test_model_failure_has_one_attempt_and_no_fake_success(voice, caplog, failure, status, code):
    app, client, headers, speech = voice
    app.state.ai_router.generate.side_effect = failure
    response = post(client, headers)
    assert response.status_code == status
    assert response.json()["code"] == code
    assert response.json()["stage"] == "generation"
    assert "PRIVATE" not in response.text
    assert "PRIVATE" not in caplog.text
    app.state.ai_router.generate.assert_awaited_once()
    app.state.ai.model.generate.assert_not_awaited()
    speech.assert_not_awaited()
    assert app.state.store.conversation() == []
    assert app.state.store.tasks() == []


@pytest.mark.parametrize("text,language", [
    ("", "en"), ("   ", "bn"), (None, "en"),
    ("ADEX, ADEX, ADEX, ADEX, ADEX, ADEX.", "en"),
    ("একেক্স, একেক্স, একেক্স, একেক্স, একেক্স, একেক্স।", "bn"),
    ("The light scatters. The light scatters. The light scatters.", "en"),
    ("<think>PRIVATE-MODEL-THOUGHT</think> A response.", "en"),
    ("Light scatters in the atmosphere.", "bn"),
])
def test_invalid_model_output_cannot_be_spoken_or_persisted(voice, text, language):
    app, client, headers, speech = voice
    app.state.ai_router.generate.return_value = SimpleNamespace(text=text)
    response = post(client, headers, language)
    assert response.status_code == 503
    assert response.json()["code"] == "invalid_response"
    assert response.json()["stage"] == "generation"
    app.state.ai.model.generate.assert_not_awaited()
    speech.assert_not_awaited()
    assert app.state.store.conversation() == []


@pytest.mark.parametrize("failure", [None, ConversationSpeechError("PRIVATE-SPEECH-DETAIL")])
def test_speech_failure_is_reported_without_successful_conversation(voice, caplog, failure):
    app, client, headers, speech = voice
    if failure is None:
        speech.side_effect = None
        speech.return_value = None
    else:
        speech.side_effect = failure
    response = post(client, headers)
    assert response.status_code == 503
    assert response.json()["code"] == "speech_unavailable"
    assert response.json()["stage"] == "speech"
    assert "PRIVATE" not in response.text
    assert "PRIVATE" not in caplog.text
    assert app.state.store.conversation() == []


@pytest.mark.parametrize("persona,gender", [("adex", "male"), ("mimi", "female")])
@pytest.mark.parametrize("language,text", [
    ("en", "Light scatters in the atmosphere."),
    ("bn", "বাতাসে সূর্যের আলো ছড়িয়ে পড়ে।"),
])
def test_valid_bilingual_reply_preserves_persona_voice_and_success_contract(voice, persona, gender, language, text):
    app, client, headers, speech = voice
    app.state.persona.active = persona
    app.state.ai_router.generate.return_value = SimpleNamespace(text=text)
    response = post(client, headers, language)
    assert response.status_code == 200, response.text
    assert response.json()["assistant_message"]["audio_url"]
    assert text in response.json()["assistant_message"]["text"]
    assert speech.await_args.args[1:3] == (language, gender)
    assert len(app.state.store.conversation()) == 2
    app.state.ai.model.generate.assert_not_awaited()
