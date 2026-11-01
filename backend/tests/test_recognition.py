import asyncio
import hashlib
import io
import json
import os
from types import SimpleNamespace
import wave

import numpy as np
import pytest

from adix.speech import checks as checks_module, config, engines


@pytest.fixture
def pinned_model(tmp_path, monkeypatch):
    files = {
        "model.bin": b"bounded model fixture",
        "config.json": b"{}",
        "tokenizer.json": b"{}",
        "vocabulary.json": b"[]",
        "preprocessor_config.json": b'{"feature_size":128,"sampling_rate":16000}',
    }
    for name, content in files.items():
        (tmp_path / name).write_bytes(content)
    monkeypatch.setattr(
        config,
        "FILES",
        {
            name: (len(content), hashlib.sha256(content).hexdigest())
            for name, content in files.items()
        },
    )
    # A legacy vocabulary must not let an incomplete new checkpoint pass.
    (tmp_path / "vocabulary.txt").write_text("legacy")
    return tmp_path


@pytest.mark.parametrize("damage", ["missing", "changed"])
def test_incomplete_preprocessing_never_reaches_model_loader(pinned_model, monkeypatch, damage):
    import faster_whisper

    loaded = []
    marker = object()

    def load(path, **kwargs):
        loaded.append((path, kwargs))
        return marker

    monkeypatch.setattr(faster_whisper, "WhisperModel", load)
    assert engines.LocalTranscriber(pinned_model).model is marker
    assert loaded == [
        (
            str(pinned_model.resolve()),
            {
                "device": "cpu",
                "compute_type": "int8",
                "cpu_threads": 4,
                "num_workers": 1,
                "local_files_only": True,
            },
        )
    ]
    assert config.validate_weights(pinned_model)
    preprocessing = pinned_model / "preprocessor_config.json"
    if damage == "missing":
        preprocessing.unlink()
    else:
        stamp = preprocessing.stat()
        # Same-size edit must invalidate the signature cache and reach SHA256 validation.
        preprocessing.write_bytes(preprocessing.read_bytes().replace(b"128", b" 80"))
        os.utime(preprocessing, ns=(stamp.st_atime_ns, stamp.st_mtime_ns + 1_000_000_000))
    with pytest.raises(ValueError, match="setup"):
        engines.LocalTranscriber(pinned_model)
    assert len(loaded) == 1


def test_run_captures_and_persists_the_recognizer_it_started_with(tmp_path, monkeypatch):
    async def scenario():
        monkeypatch.setattr(checks_module, "MODEL_LABEL", "Recognizer A", raising=False)
        monkeypatch.setattr(checks_module, "REVISION", "revision-a", raising=False)
        checks = checks_module.SpeechChecks(tmp_path)
        checks.inspect = lambda: {"state": "ready", "model": "Recognizer B"}

        class Process:
            returncode = 0

            async def communicate(self):
                return json.dumps(
                    {"results": [{"id": x} for x in ("bn", "en")]}
                ).encode(), b""

        async def spawn(*args, **kwargs):
            return Process()

        checks.spawn = spawn
        checks.start()
        assert checks.check.get("recognition_model") == "Recognizer A"
        assert checks.check.get("recognition_revision") == "revision-a"
        monkeypatch.setattr(checks_module, "MODEL_LABEL", "Recognizer B")
        await checks.task
        restored = checks_module.SpeechChecks(tmp_path)
        assert restored.check["state"] == "completed"
        assert restored.check["recognition_model"] == "Recognizer A"
        assert restored.check["recognition_revision"] == "revision-a"

    asyncio.run(scenario())


def speech_wave():
    target = io.BytesIO()
    with wave.open(target, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes((np.sin(np.arange(32000) * 0.1) * 5000).astype("<i2").tobytes())
    return target.getvalue()


def test_bengali_budget_does_not_cut_a_short_multibyte_utterance():
    # Characterization of the observed model boundary: budget128 cut a UTF-8 token.
    # Budget256 completed the same utterance without using its text as a prompt.
    complete = "আমি আপনার সহকারী সব কাজ এই কম্পিউটারে হবে"

    class Model:
        def transcribe(self, samples, **options):
            assert samples.dtype == np.float32
            assert options["language"] == "bn"
            assert options.get("initial_prompt") is None
            assert 0 < options["max_new_tokens"] <= 400
            text = complete if options["max_new_tokens"] >= 256 else "আমি আপনার সহকারী �"
            return iter([SimpleNamespace(text=text)]), SimpleNamespace(language="bn")

    transcriber = object.__new__(engines.LocalTranscriber)
    transcriber.model = Model()
    assert transcriber.transcribe(speech_wave(), "bn")["text"] == complete


def test_incomplete_unicode_output_is_not_returned_as_usable_speech():
    transcriber = object.__new__(engines.LocalTranscriber)
    transcriber.model = SimpleNamespace(
        transcribe=lambda *args, **kwargs: (
            iter([SimpleNamespace(text="আমি আপনার সহকারী �")]),
            SimpleNamespace(language="bn"),
        )
    )
    with pytest.raises(ValueError, match="incomplete|Incomplete"):
        transcriber.transcribe(speech_wave(), "bn")


@pytest.mark.parametrize("detected", ["bn", "en", "hi"])
def test_auto_detection_stays_within_supported_languages(detected):
    transcriber = object.__new__(engines.LocalTranscriber)

    def recognize(samples, **options):
        assert options["language"] is None
        return iter([SimpleNamespace(text="fixture transcript")]), SimpleNamespace(language=detected)

    transcriber.model = SimpleNamespace(transcribe=recognize)
    if detected == "hi":
        with pytest.raises(ValueError, match="unsupported language"):
            transcriber.transcribe(speech_wave(), "auto")
    else:
        assert transcriber.transcribe(speech_wave(), "auto")["language"] == detected
