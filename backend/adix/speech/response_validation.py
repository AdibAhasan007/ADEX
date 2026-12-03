"""Reject unusable model replies before speaking or storing them as answers."""

from collections import Counter
import re
import unicodedata


class InvalidSpokenResponse(ValueError):
    """The model did not produce a usable spoken answer."""


def validate_spoken_response(text, language: str) -> str:
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 4000:
        raise InvalidSpokenResponse("The model returned an empty or oversized answer.")
    text = text.strip()
    if ("\ufffd" in text or re.search(r"</?think(?:\s|>)", text, re.IGNORECASE)
            or any(unicodedata.category(c) == "Cc" and c not in "\t\n\r" for c in text)):
        raise InvalidSpokenResponse("The model returned malformed answer text.")

    expected_script = r"[\u0980-\u09ff]" if language == "bn" else r"[A-Za-z]"
    if not re.search(expected_script, text):
        raise InvalidSpokenResponse("The model did not answer in the requested language.")

    # Preserve Bengali vowel marks while treating punctuation as word boundaries.
    words = "".join(c if unicodedata.category(c)[0] in "LMN" else " "
                    for c in unicodedata.normalize("NFC", text).casefold()).split()
    if len(words) >= 6:
        if Counter(words).most_common(1)[0][1] / len(words) >= 0.6:
            raise InvalidSpokenResponse("The model returned a repetitive answer.")
        for width in range(1, min(12, len(words) // 3) + 1):
            if len(words) % width == 0 and words == words[:width] * (len(words) // width):
                raise InvalidSpokenResponse("The model returned a repetitive answer.")
    return text
