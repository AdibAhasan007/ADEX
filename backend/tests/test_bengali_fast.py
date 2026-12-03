"""Public phoneme/voice boundaries; synthetic WAVs are not pronunciation acceptance."""

import ctypes
from types import SimpleNamespace
import sys

import numpy as np
import pytest

from adix.speech import bengali


class Phonemizer:
    def __init__(self, chunks, *, advance=True):
        self.chunks = iter(chunks)
        self.advance = advance
        self.calls = 0

    def espeak_TextToPhonemes(self, pointer, _text_mode, _phoneme_mode):
        self.calls += 1
        current = ctypes.cast(pointer, ctypes.POINTER(ctypes.c_void_p))
        raw, more = next(self.chunks)
        if self.advance:
            current.contents.value = current.contents.value + 1 if more else None
        return raw.encode("utf-8")


@pytest.fixture
def fast(tmp_path, monkeypatch):
    path = tmp_path / "bengali-vits"
    path.mkdir()
    (path / "tokens.txt").write_text("_ 0\n^ 1\n$ 2\na 3\nb 4\nc 5\n  0\n", encoding="utf-8")
    calls = []

    class Engine:
        num_speakers = 16

        def __init__(self, _config):
            pass

        def generate(self, text, *, config):
            calls.append((text, config))
            return SimpleNamespace(samples=np.sin(np.arange(22050) * 0.1) * 0.1, sample_rate=22050)

    fake = SimpleNamespace(
        OfflineTtsVitsModelConfig=lambda **kw: kw,
        OfflineTtsModelConfig=lambda **kw: kw,
        OfflineTtsConfig=lambda **kw: kw,
        OfflineTts=Engine,
        GenerationConfig=SimpleNamespace,
    )
    monkeypatch.setitem(sys.modules, "sherpa_onnx", fake)
    monkeypatch.setitem(sys.modules, "espeakng_loader", SimpleNamespace())
    monkeypatch.setattr(bengali, "voice_root", lambda: tmp_path)
    monkeypatch.setattr(bengali, "_fast_engine", None)
    monkeypatch.setattr(bengali, "_fast_valid_tokens", None)
    monkeypatch.setattr(bengali, "_fast_epitran", None)
    return calls, Engine


def test_fast_phonemes_preserve_word_spaces(fast, monkeypatch):
    calls, _ = fast
    lib = Phonemizer([("a b", False)])
    monkeypatch.setattr(bengali, "_espeak_lib", lib)
    bengali.synthesize_bengali_fast("আমার কথা শুনুন", speaker="Tapan")
    assert calls[0][1].phoneme_codepoints == [[ord("a"), ord(" "), ord("b")]]


def test_missing_espeak_bengali_rules_use_local_g2p(fast, monkeypatch):
    calls, _ = fast

    def unavailable(*_args):
        raise ValueError("No valid speech phonemes generated.")

    class Epitran:
        def __init__(self, code):
            assert code == "ben-Beng"

        def transliterate(self, _text):
            return "a b"

    monkeypatch.setattr(bengali, "_fast_phonemes", unavailable)
    monkeypatch.setitem(sys.modules, "epitran", SimpleNamespace(Epitran=Epitran))
    monkeypatch.setattr(bengali, "_espeak_lib", object())

    bengali.synthesize_bengali_fast("আমার কথা", speaker="Tapan")

    assert calls[0][1].phoneme_codepoints == [[ord("a"), ord(" "), ord("b")]]


def test_local_g2p_maps_bengali_affricate_and_sentence_punctuation(monkeypatch):
    seen = []

    class Epitran:
        def __init__(self, code):
            assert code == "ben-Beng"

        def transliterate(self, text):
            seen.append(text)
            return "d͡z."

    monkeypatch.setitem(sys.modules, "epitran", SimpleNamespace(Epitran=Epitran))
    bengali._fast_epitran = None

    result = bengali._epitran_phonemes(
        "যাবেন?", {ord("d"), ord("ʒ"), ord(".")}
    )

    assert seen == ["যাবেন."]
    assert result == [[ord("d"), ord("ʒ"), ord(".")]]


def test_fast_phonemizer_consumes_every_native_clause(fast, monkeypatch):
    calls, _ = fast
    lib = Phonemizer([("a b", True), ("c a", False)])
    monkeypatch.setattr(bengali, "_espeak_lib", lib)
    bengali.synthesize_bengali_fast("আজ রোদ. আগামীকাল বৃষ্টি", speaker="Tapan")
    assert lib.calls == 2
    assert calls[0][1].phoneme_codepoints == [[97, 32, 98], [99, 32, 97]]


def test_nonadvancing_native_phonemizer_fails_without_truncated_speech(fast, monkeypatch):
    calls, _ = fast
    monkeypatch.setattr(bengali, "_espeak_lib", Phonemizer([("a", True)], advance=False))
    with pytest.raises(ValueError, match="advance"):
        bengali.synthesize_bengali_fast("আজ রোদ", speaker="Tapan")
    assert calls == []


def test_unavailable_female_speaker_does_not_fall_back_to_male(fast, monkeypatch):
    calls, engine = fast
    engine.num_speakers = 1
    monkeypatch.setattr(bengali, "_espeak_lib", Phonemizer([("a", False)]))
    with pytest.raises(ValueError, match="speaker"):
        bengali.synthesize_bengali_fast("একটি বাক্য", speaker="Rashmi")
    assert calls == []


@pytest.mark.parametrize(("speaker", "sid"), [("Tapan", 0), ("Rashmi", 1)])
def test_available_persona_uses_exact_configured_speaker(fast, monkeypatch, speaker, sid):
    calls, _ = fast
    monkeypatch.setattr(bengali, "_espeak_lib", Phonemizer([("a b", False)]))
    bengali.synthesize_bengali_fast("একটি বাক্য", speaker=speaker)
    assert calls[0][1].sid == sid
    assert calls[0][1].speed == 0.88


def test_invalid_token_table_cannot_silently_drop_word_boundaries(fast, tmp_path, monkeypatch):
    calls, _ = fast
    (tmp_path / "bengali-vits" / "tokens.txt").write_text("a 1\n", encoding="utf-8")
    monkeypatch.setattr(bengali, "_espeak_lib", Phonemizer([("a b", False)]))
    with pytest.raises(ValueError, match="space"):
        bengali.synthesize_bengali_fast("আমার কথা", speaker="Tapan")
    assert calls == []
