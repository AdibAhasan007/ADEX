"""Exercise the local ASR retry contract without models or microphone capture."""

import io
from types import SimpleNamespace
import wave

import numpy as np
import pytest

from adix.speech.engines import LocalTranscriber


def audio(*, silent=False):
    samples = np.zeros(17600) if silent else np.sin(np.arange(17600) * 0.1) * 5000
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16000)
        writer.writeframes(samples.astype("<i2").tobytes())
    return output.getvalue()


class ModelBoundary:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = []

    def transcribe(self, samples, **options):
        self.calls.append((samples, options))
        texts, language = next(self.responses)

        def segments():
            if isinstance(texts, Exception):
                raise texts
            for text in texts:
                yield SimpleNamespace(text=text)

        return segments(), SimpleNamespace(language=language)


def transcriber(responses):
    # Replace only model inference; input decoding/quality and text validation run.
    instance = object.__new__(LocalTranscriber)
    instance.model = ModelBoundary(responses)
    return instance


@pytest.mark.parametrize("language", ["bn", "en", "auto"])
def test_usable_vad_transcript_does_not_run_a_second_pass(language):
    detected = "bn" if language == "bn" else "en"
    instance = transcriber([(["  first ", " second  "], detected)])

    result = instance.transcribe(audio(), language)

    assert result["text"] == "first second"
    assert result["language"] == detected
    assert result["elapsed_seconds"] >= 0
    assert len(instance.model.calls) == 1
    samples, options = instance.model.calls[0]
    assert samples.dtype == np.float32 and samples.shape == (17600,)
    assert options["vad_filter"] is True
    assert options["language"] == (None if language == "auto" else language)


@pytest.mark.parametrize("language", ["bn", "en", "auto"])
def test_empty_vad_runs_one_fallback_on_the_same_audio_and_language(language):
    detected = "bn" if language == "bn" else "en"
    instance = transcriber([([" ", ""], detected), (["  usable speech  "], detected)])

    result = instance.transcribe(audio(), language)

    assert result["text"] == "usable speech" and result["language"] == detected
    assert len(instance.model.calls) == 2
    first_samples, first = instance.model.calls[0]
    second_samples, second = instance.model.calls[1]
    assert second_samples is first_samples
    assert first["vad_filter"] is True and second["vad_filter"] is False
    for options in (first, second):
        assert options["language"] == (None if language == "auto" else language)
        assert options["condition_on_previous_text"] is False
        assert options["beam_size"] == 3 and options["temperature"] == 0
        assert options["max_new_tokens"] == 256
        assert options.get("initial_prompt") is None


def test_empty_both_passes_rejects_instead_of_reporting_success():
    instance = transcriber([([], "en"), ([" "], "en")])

    with pytest.raises(ValueError, match="No usable speech"):
        instance.transcribe(audio(), "en")

    assert len(instance.model.calls) == 2


@pytest.mark.parametrize("fallback", [False, True])
def test_unsupported_detected_language_is_not_coerced_to_a_supported_language(fallback):
    responses = [([], "bn")] if fallback else []
    responses.append((["foreign language speech"], "hi"))
    instance = transcriber(responses)

    with pytest.raises(ValueError, match="unsupported language"):
        instance.transcribe(audio(), "auto")

    assert len(instance.model.calls) == (2 if fallback else 1)


@pytest.mark.parametrize("fallback", [False, True])
def test_segment_iteration_failure_cannot_be_mistaken_for_no_speech_or_success(fallback):
    responses = [([], "en")] if fallback else []
    responses.append((RuntimeError("controlled segment generation failure"), "en"))
    instance = transcriber(responses)

    with pytest.raises(RuntimeError, match="controlled segment generation failure"):
        instance.transcribe(audio(), "en")

    assert len(instance.model.calls) == (2 if fallback else 1)


def test_fallback_does_not_bypass_audio_quality_validation():
    instance = transcriber([])

    with pytest.raises(ValueError, match="silent|quiet"):
        instance.transcribe(audio(silent=True), "en")

    assert instance.model.calls == []
