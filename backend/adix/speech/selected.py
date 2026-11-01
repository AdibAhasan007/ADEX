"""Selected voice routing; the API still only permits fixed diagnostic phrases."""

from .bengali import synthesize_bengali, validate_fast_assets
from .neural import synthesize_english
from .profiles import selected_profile


def synthesize_selected(text, language, gender, *, required_engine=None):
    """Synthesize an approved voice, optionally pinning its exact local engine.

    Routine conversation pins its engine so reported runtime identity cannot be
    satisfied by the historical diagnostic fallback to a different model.
    """
    profile = selected_profile(gender)
    if language == "en":
        if required_engine not in (None, "kokoro"):
            raise ValueError("Selected English synthesis requires the Kokoro engine.")
        voice, name = profile["en"]
        return synthesize_english(
            text, voice=voice, speed=1.0
        ), f"Kokoro {name} · American English · 1.0×"
    if language == "bn":
        speaker, name = profile["bn"]
        if required_engine is not None:
            if required_engine != "vits" or not validate_fast_assets():
                raise ValueError("Selected Bengali VITS assets are unavailable; configure the selected local engine.")
            from .bengali import synthesize_bengali_fast
            return synthesize_bengali_fast(text, speaker=speaker), f"Bengali {name} · VITS Neural ONNX"
        engine_label = "Neural ONNX" if validate_fast_assets() else "GPU neural"
        return synthesize_bengali(
            text, speaker=speaker
        ), f"Bengali {name} · {engine_label}"
    raise ValueError("Unsupported speech language.")
