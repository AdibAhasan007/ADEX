"""Persona decisions use controlled speech fixtures, never real microphone input."""

import asyncio
import uuid
from unittest.mock import AsyncMock
from types import SimpleNamespace

import pytest

from test_owner_validation_service import audio


@pytest.mark.parametrize("text,target", [
    ("ADEX, Mimi koi?", "mimi"), ("ADEX, মিমি কই?", "mimi"),
    ("Call Mimi.", "mimi"), ("Switch to Mimi.", "mimi"),
    ("মিমি, ADEX কে ডাকো।", "adex"), ("Mimi, ADEX ke dako.", "adex"),
    ("Switch to ADEX.", "adex"), ("এডেক্স, মিমিকে ডাকো।", "mimi"),
    ("switch to female", "mimi"), ("switch to male", "adex"),
    ("মিমির সাথে কথা বলতে চাই", "mimi"), ("মিমি কোথায়?", "mimi"),
    ("Talk to Mimi", "mimi"), ("মিমিকে ডাক", "mimi"),
    ("মিমিকে নিয়ে এসো", "mimi"),
])
def test_explicit_bilingual_persona_intents(text, target):
    from adix.personas import persona_intent
    assert persona_intent(text) == target


@pytest.mark.parametrize("text", [
    "Tell me about Mimi", "Do not call Mimi", "Should I switch to Mimi?",
    'Say "Switch to Mimi"', "“Call Mimi”", "I said call Mimi yesterday",
    "Mimi is creative", "ADEX is my assistant", "Call Mimi then delete files",
    "Switch to Mimi and open my files", "Don't switch to ADEX", "Switch to Mimi?",
    "মিমি কেমন আছে", "মিমিকে ডেকো না", None, "", "A" * 501,
])
def test_mentions_quotes_questions_and_compound_actions_do_not_switch(text):
    from adix.personas import persona_intent
    assert persona_intent(text) is None


@pytest.fixture
def fixture(tmp_path):
    from adix.personas import PersonaCoordinator
    speech = AsyncMock()
    async def synthesize(text, language, gender, output):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(audio())
        return output
    speech.synthesize_to_file.side_effect = synthesize
    from adix.speech.router import SpeechRouter
    router = SpeechRouter(SimpleNamespace(mode="local_only"), speech)
    return PersonaCoordinator(router, tmp_path / "conversations"), speech


@pytest.mark.anyio
async def test_startup_adex_then_proven_voice_activation_in_both_directions(fixture):
    coordinator, speech = fixture
    initial = coordinator.status()
    assert initial["active"] == "adex" and initial["state"] == "unverified"
    assert initial["voice"] == {"en": "am_puck", "bn": "Tapan"}
    result = await coordinator.switch("mimi", "en", str(uuid.uuid4()))
    assert result["persona"]["active"] == "mimi" and result["persona"]["state"] == "ready"
    assert result["persona"]["voice"] == {"en": "af_heart", "bn": "Rashmi"}
    assert speech.synthesize_to_file.await_args.args[2] == "female"
    result = await coordinator.switch("adex", "bn", str(uuid.uuid4()))
    assert result["persona"]["active"] == "adex"
    assert speech.synthesize_to_file.await_args.args[2] == "male"
    assert result["audio_path"].is_file()


@pytest.mark.anyio
@pytest.mark.parametrize("failure", ["engine", "unexpected", "missing", "malformed", "different_path"])
async def test_voice_failure_cannot_publish_persona_success(fixture, failure):
    from adix.personas import PersonaSwitchError
    from adix.speech.conversation_service import ConversationSpeechError
    coordinator, speech = fixture
    async def bad(text, language, gender, output):
        if failure == "engine":
            raise ConversationSpeechError("PRIVATE-NATIVE-ERROR")
        if failure == "unexpected":
            raise RuntimeError("PRIVATE-NATIVE-ERROR")
        if failure == "different_path":
            return output.parent / "unrelated.wav"
        if failure == "malformed":
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"not audio" * 10)
        return output
    speech.synthesize_to_file.side_effect = bad
    with pytest.raises(PersonaSwitchError) as error:
        await coordinator.switch("mimi", "en", str(uuid.uuid4()))
    assert "PRIVATE" not in str(error.value)
    assert coordinator.status()["active"] == "adex"
    assert coordinator.status()["state"] == "unavailable"
    assert not list(coordinator.output_dir.glob("*.wav"))


@pytest.mark.anyio
@pytest.mark.parametrize("operation", ["cancel", "stop", "close", "parent", "deadline"])
async def test_cancellation_joins_synthesis_and_prevents_late_commit(fixture, operation):
    from adix.personas import PersonaSwitchError
    coordinator, speech = fixture
    started, cleaned = asyncio.Event(), asyncio.Event()
    async def slow(*args):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            await asyncio.sleep(0)
            cleaned.set()
    speech.synthesize_to_file.side_effect = slow
    request_id = str(uuid.uuid4())
    if operation == "deadline":
        coordinator.timeout_s = 0.03
    pending = asyncio.create_task(coordinator.switch("mimi", "en", request_id))
    await started.wait()
    assert coordinator.status()["state"] == "switching"
    if operation == "cancel":
        assert not await coordinator.cancel(str(uuid.uuid4()))
        await coordinator.cancel(request_id)
    elif operation == "stop":
        await coordinator.cancel()
    elif operation == "close":
        await coordinator.close()
    elif operation == "parent":
        pending.cancel()
    with pytest.raises((asyncio.CancelledError, PersonaSwitchError)):
        await pending
    assert cleaned.is_set()
    assert coordinator.status()["active"] == "adex"
    assert coordinator.status()["state"] != "switching"


@pytest.mark.anyio
async def test_cancel_before_start_and_reused_ids_are_rejected(fixture):
    from adix.personas import PersonaSwitchError
    coordinator, speech = fixture
    request_id = str(uuid.uuid4())
    await coordinator.cancel(request_id)
    with pytest.raises(PersonaSwitchError):
        await coordinator.switch("mimi", "en", request_id)
    speech.synthesize_to_file.assert_not_awaited()
    completed = str(uuid.uuid4())
    await coordinator.switch("mimi", "en", completed)
    with pytest.raises(PersonaSwitchError):
        await coordinator.switch("adex", "en", completed)


@pytest.mark.anyio
async def test_revoked_commit_context_cannot_switch_after_synthesis(fixture):
    from adix.personas import PersonaSwitchError
    coordinator, _ = fixture
    with pytest.raises(PersonaSwitchError):
        await coordinator.switch("mimi", "en", str(uuid.uuid4()), can_commit=lambda: False)
    assert coordinator.status()["active"] == "adex"
    assert not list(coordinator.output_dir.glob("*.wav"))


@pytest.mark.anyio
async def test_repeated_cancel_waits_for_speech_cleanup(fixture):
    coordinator, speech = fixture
    started, cleaning, release, cleaned = (asyncio.Event() for _ in range(4))
    async def slow(*args):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            cleaning.set()
            await release.wait()
            cleaned.set()
    speech.synthesize_to_file.side_effect = slow
    attempt = asyncio.create_task(coordinator.switch("mimi", "en", str(uuid.uuid4())))
    await started.wait()
    cancel = asyncio.create_task(coordinator.cancel())
    await cleaning.wait()
    cancel.cancel()
    await asyncio.sleep(0)
    assert not cancel.done()
    assert coordinator.status()["active"] == "adex"
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await cancel
    with pytest.raises(asyncio.CancelledError):
        await attempt
    assert cleaned.is_set()
