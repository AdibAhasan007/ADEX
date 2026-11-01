import importlib
import io
import wave

import numpy as np
import pytest


def pcm(samples, rate=16000, channels=1):
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(samples.astype("<i2").tobytes())
    return output.getvalue()


def test_pcm_decode_rejects_silence_stereo_and_oversized_audio():
    audio = importlib.import_module("adix.speech.audio")
    for data in (
        b"not wave",
        pcm(np.zeros(48000)),
        pcm(np.ones(48000) * 1000, channels=2),
        pcm(np.ones(400000) * 1000),
    ):
        with pytest.raises(ValueError):
            audio.decode_pcm(data)
    assert audio.decode_pcm(pcm(np.sin(np.arange(48000) * 0.08) * 8000)).shape == (48000,)
    assert audio.decode_pcm(pcm(np.sin(np.arange(8000) * 0.08) * 8000)).shape == (16000,)



@pytest.mark.parametrize(
    "language,text",
    [
        ("bn", "আমি আপনার ব্যক্তিগত সহকারী।"),
        ("en", "Hello. I am your local assistant."),
    ],
)
def test_offline_synthesis_returns_real_non_silent_pcm(monkeypatch, language, text):
    speech = importlib.import_module("adix.speech.engines")
    audio = importlib.import_module("adix.speech.audio")
    neural = importlib.import_module("adix.speech.neural")
    if language == "en" and not neural.valid_voice_assets():

        class Engine:
            def create(self, text, voice, speed, lang):
                return (np.sin(np.arange(48000) * 0.08) * 0.2).astype(np.float32), 24000

        monkeypatch.setattr(neural, "load_voice", lambda: Engine())
    samples = audio.decode_pcm(speech.synthesize(text, language))
    assert len(samples) >= 16000
    assert float(np.max(np.abs(samples))) > 0.02


def test_missing_stt_weights_fail_before_loading_or_downloading(tmp_path):
    speech = importlib.import_module("adix.speech.engines")
    with pytest.raises(ValueError, match="setup"):
        speech.LocalTranscriber(tmp_path / "missing")


def test_synthesis_cannot_select_remote_or_unbounded_text():
    speech = importlib.import_module("adix.speech.engines")
    for text, lang in [("", "en"), ("x" * 1001, "en"), ("hello", "https://remote")]:
        with pytest.raises(ValueError):
            speech.synthesize(text, lang)
