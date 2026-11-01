import time

import numpy as np
import pytest

from adix.owner.profile import OwnerProfileStore
from adix.owner.verifier import AudioQualityGate, SpeakerVerifier, UtteranceReceipt


@pytest.mark.parametrize("samples", [np.full(16000, np.nan), np.full(16000, np.inf)])
def test_quality_gate_rejects_nonfinite_audio(samples):
    assert AudioQualityGate.validate(samples)[0] is False


@pytest.mark.parametrize(("transcript", "command"), [
    (None, "delete files"), ("", "delete files"),
    ("open editor", "open editor and delete files"),
    ("open editor and delete files", "open editor"),
    ("print('safe')", "print('unsafe')"),
])
def test_receipt_requires_complete_bound_transcript(tmp_path, transcript, command):
    verifier = SpeakerVerifier(OwnerProfileStore(tmp_path / "owner.enc"))
    verifier.verified_receipts["receipt"] = UtteranceReceipt(
        request_id="receipt", issued_monotonic=time.monotonic(), decision="allow",
        score=1.0, transcript=transcript, audio_sha256="synthetic",
    )
    assert not verifier.validate_receipt("receipt", expected_text=command)


def test_invalid_audio_type_rejects_without_crashing(tmp_path):
    verifier = SpeakerVerifier(OwnerProfileStore(tmp_path / "owner.enc"))
    assert verifier.verify_utterance(None).decision == "reject"
