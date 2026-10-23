"""Selected voice routing; the API still only permits fixed diagnostic phrases."""

from .bengali import synthesize_bengali
from .neural import synthesize_english
from .profiles import selected_profile


def synthesize_selected(text, language, gender):
    profile = selected_profile(gender)
    if language == "en":
        voice, name = profile["en"]
        return synthesize_english(
            text, voice=voice, speed=1.0
        ), f"Kokoro {name} · American English · 1.0×"
    if language == "bn":
        speaker, name = profile["bn"]
        return synthesize_bengali(
            text, speaker=speaker
        ), f"Indic Parler {name} · Bengali · GPU neural"
    raise ValueError("Unsupported speech language.")
