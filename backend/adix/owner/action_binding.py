"""Immutable binding between utterance evidence and one exact backend operation.

This is integrity metadata, not speaker identity. Diagnostics cannot authorize an
action merely by supplying a transcript, browser token or action digest.
"""

from dataclasses import dataclass
import hashlib
import json
import unicodedata


@dataclass(frozen=True)
class ActionBinding:
    method: str
    path: str
    parameters_sha256: str

    @classmethod
    def for_request(cls, method: str, path: str, parameters: dict) -> "ActionBinding":
        if method != "POST" or not path.startswith("/api/") or not isinstance(parameters, dict):
            raise ValueError("Utterance actions require an explicit backend POST operation.")
        # Text uses the same normalization as transcript comparison. Every other
        # parameter, including attachment content and native target HWND, is bound.
        parameters = dict(parameters)
        if isinstance(parameters.get("text"), str):
            parameters["text"] = unicodedata.normalize("NFC", parameters["text"]).strip()
        encoded = json.dumps(
            parameters, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
        ).encode("utf-8")
        return cls(method, path, hashlib.sha256(encoded).hexdigest())
