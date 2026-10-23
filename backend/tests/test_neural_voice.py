import importlib
import io
import wave

import numpy as np
import pytest


def test_english_uses_british_neural_voice_with_measured_pcm_output(monkeypatch):
    neural = importlib.import_module("adix.speech.neural")

    class Engine:
        def create(self, text, voice, speed, lang):
            assert text == "Good evening, Adib. Shall we begin?"
            assert voice == "bm_george"
            assert lang == "en-gb"
            assert speed == 0.94
            return (np.sin(np.arange(48000) * 0.08) * 0.2).astype(np.float32), 24000

    monkeypatch.setattr(neural, "load_voice", lambda: Engine())
    from adix.speech.engines import synthesize

    data = synthesize("Good evening, Adib. Shall we begin?", "en")
    with wave.open(io.BytesIO(data), "rb") as reader:
        assert reader.getframerate() == 24000
        assert reader.getnframes() == 48000
        assert reader.getnchannels() == 1


def test_missing_neural_weights_never_fall_back_to_robotic_voice(tmp_path):
    neural = importlib.import_module("adix.speech.neural")
    with pytest.raises(ValueError, match="setup"):
        neural.load_voice(tmp_path)


def test_comparison_cannot_request_arbitrary_voice_or_unbounded_speed():
    neural = importlib.import_module("adix.speech.neural")
    for voice, speed in [("https://remote", 0.94), ("bm_george", 3), ("bm_george", float("nan"))]:
        with pytest.raises(ValueError):
            neural.synthesize_english("Good evening, Adib.", voice=voice, speed=speed)


@pytest.mark.parametrize(
    "voice", ["am_michael", "am_fenrir", "am_puck", "af_heart", "af_bella", "af_nova"]
)
def test_american_presets_use_us_pronunciation_at_natural_pace(monkeypatch, voice):
    neural = importlib.import_module("adix.speech.neural")

    class Engine:
        def create(self, text, voice, speed, lang):
            assert lang == "en-us"
            assert speed == 1.0
            return (np.sin(np.arange(48000) * 0.08) * 0.2).astype(np.float32), 24000

    monkeypatch.setattr(neural, "load_voice", lambda: Engine())
    data = neural.synthesize_english(
        "Hello. What would you like to work on today?", voice=voice, speed=1.0
    )
    with wave.open(io.BytesIO(data), "rb") as reader:
        assert reader.getnframes() == 48000
        assert reader.getframerate() == 24000
