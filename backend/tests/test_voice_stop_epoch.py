"""Controlled late-result regressions; no microphone, native input or real AI."""

import asyncio
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from fastapi.testclient import TestClient
import pytest

from adix.app import create_app
from adix.speech.config import REVISION
from adix.speech.recognition_service import RecognitionResult
from test_owner_validation_service import audio


@pytest.mark.parametrize("action", ["mute", "stop_all"])
@pytest.mark.parametrize("late_stage", ["recognition", "model", "speech"])
def test_stopped_general_request_cannot_dispatch_or_publish_late_result(tmp_path, monkeypatch, action, late_stage):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    app = create_app(tmp_path / "state.db", manage_runtime=False, allow_test_bypass=True)
    started, release = threading.Event(), threading.Event()
    with TestClient(app) as client:
        app.state.owner_profile.enroll("synthetic fixture", embeddings=[[0.1] * 192], sample_count=3)
        app.state.verifier.verify_utterance = Mock(return_value=SimpleNamespace(
            decision="allow", audio_duration_s=1, request_id="fixture", reason="fixture"))
        app.state.verifier.validate_receipt = Mock(return_value=SimpleNamespace(valid=True, reason="fixture"))
        app.state.dictation.type_unicode_text = Mock()

        async def pause_if(stage):
            if late_stage == stage:
                started.set()
                assert await asyncio.to_thread(release.wait, 5)

        async def transcribe(data, language):
            await pause_if("recognition")
            text = "type fixture content" if late_stage == "recognition" else "Explain a rainbow"
            return RecognitionResult(text, "en", hashlib.sha256(data).hexdigest(), REVISION, 0.1)

        async def generate(**_kwargs):
            await pause_if("model")
            return SimpleNamespace(text="A rainbow is a fixture explanation.")

        async def synthesize(_text, _language, _gender, output):
            await pause_if("speech")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(audio())
            return output

        app.state.local_recognition.transcribe = AsyncMock(side_effect=transcribe)
        app.state.ai_router.generate = AsyncMock(side_effect=generate)
        app.state.ai.model.generate = AsyncMock(return_value={"text": "No fallback expected"})
        app.state.conversation_speech.synthesize_to_file = AsyncMock(side_effect=synthesize)
        # The route-level wrapper is replaced by the isolated suite runner; exercise
        # the actual await/publication boundary with a controlled speech fixture.
        from unittest.mock import patch
        async def controlled_speech(text, language, gender, output, service):
            return await synthesize(text, language, gender, output)

        with patch("adix.app.synthesize_conversation_audio", new=controlled_speech):
            headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(client.post, "/api/voice/interaction", json={
                    "audio_base64": base64.b64encode(audio()).decode(), "language": "en",
                }, headers=headers)
                try:
                    assert started.wait(5)
                    assert client.post("/api/control", json={"action": action}, headers=headers).status_code == 200
                finally:
                    release.set()
                assert pending.result(timeout=5).status_code == 409
        app.state.dictation.type_unicode_text.assert_not_called()
        assert app.state.store.conversation() == []
        assert app.state.store.tasks() == []
        assert not list((tmp_path / "local" / "ADIX" / "conversations").glob("*.wav"))
        if late_stage == "recognition":
            app.state.verifier.verify_utterance.assert_not_called()
            app.state.ai_router.generate.assert_not_awaited()
