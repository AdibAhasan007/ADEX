"""Negative evidence tests; synthetic fixtures do not establish speaker identity."""

import json
from concurrent.futures import ThreadPoolExecutor
import threading
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from adix.owner import crypto
from adix.owner.profile import OwnerProfileStore, PROFILE_ENTROPY
from adix.owner.action_binding import ActionBinding
from adix.owner.verifier import AudioQualityGate, SpeakerEmbeddingExtractor, SpeakerVerifier, score_against_profile


def enrolled_verifier(tmp_path):
    store = OwnerProfileStore(tmp_path / "owner.enc")
    embedding = np.zeros(192, dtype=np.float32)
    embedding[0] = 1
    store.enroll("test-owner", embeddings=[embedding.tolist()])
    verifier = SpeakerVerifier(store)
    verifier.extractor.extract = lambda samples: embedding.copy()
    samples = (0.1 * np.sin(np.arange(16000) * 0.1)).astype(np.float32)
    return store, verifier, samples


@pytest.mark.parametrize("invalid", [
    [float("nan")] * 192, [float("inf")] * 192, [0.0] * 192,
    [1.0] * 191, [[1.0]] * 192, "not-an-embedding",
])
def test_invalid_enrollment_preserves_existing_profile(tmp_path, invalid):
    store, _, _ = enrolled_verifier(tmp_path)
    original = store.path.read_bytes()
    with pytest.raises(ValueError):
        store.enroll("other-owner", embeddings=[invalid])
    assert store.path.read_bytes() == original


def test_invalid_loaded_embeddings_fail_closed_without_erasing_file(tmp_path):
    store, _, _ = enrolled_verifier(tmp_path)
    payload = store.load()
    payload["embeddings"] = [[float("nan")] * 192]
    ciphertext = crypto.protect(json.dumps(payload).encode(), entropy=PROFILE_ENTROPY)
    store.path.write_bytes(ciphertext)
    reloaded = OwnerProfileStore(store.path)
    assert reloaded.is_enrolled() is False
    assert reloaded.get_embeddings() == []
    assert store.path.read_bytes() == ciphertext


@pytest.mark.parametrize("change", ["reset", "reenroll", "external_reset", "external_reenroll"])
def test_profile_change_revokes_old_receipts(tmp_path, change):
    store, verifier, samples = enrolled_verifier(tmp_path)
    evidence = verifier.verify_utterance(samples, transcript="open editor")
    assert evidence.decision == "allow"
    target = OwnerProfileStore(store.path) if change.startswith("external") else store
    if change.endswith("reenroll"):
        target.enroll("other-owner", embeddings=[[0.1] * 192])
    else:
        target.reset()
    assert not verifier.validate_receipt(evidence.request_id, expected_text="open editor")


def test_failed_reverification_cannot_leave_old_allow_receipt(tmp_path):
    _, verifier, samples = enrolled_verifier(tmp_path)
    result = verifier.verify_utterance(samples, request_id="same-id", transcript="open editor")
    assert result.decision == "allow"
    assert verifier.verify_utterance(None, request_id="same-id").decision == "reject"
    assert not verifier.validate_receipt("same-id", expected_text="open editor")


@pytest.mark.parametrize("samples", [np.array(0.5), np.array(["bad"]), np.ones(16000, dtype=complex)])
def test_malformed_arrays_reject_without_crashing(tmp_path, samples):
    _, verifier, _ = enrolled_verifier(tmp_path)
    assert verifier.verify_utterance(samples).decision == "reject"


@pytest.mark.parametrize("rate", [float("nan"), float("inf"), "16000", True])
def test_invalid_rate_fails_quality_gate(rate):
    samples = np.sin(np.arange(16000) * 0.1).astype(np.float32) * 0.1
    assert AudioQualityGate.validate(samples, rate)[0] is False


@pytest.mark.parametrize("reference", [None, 1, "bad", [float("nan")] * 192, [[1.0]] * 192])
def test_malformed_reference_does_not_crash_or_match(reference):
    assert score_against_profile(np.ones(192, dtype=np.float32), [reference]) == 0.0


def test_embedding_access_returns_a_copy(tmp_path):
    store, _, _ = enrolled_verifier(tmp_path)
    embeddings = store.get_embeddings()
    embeddings[0][0] = float("nan")
    assert np.isfinite(store.get_embeddings()[0][0])


def test_rejected_concurrent_retry_cannot_resurrect_receipt(tmp_path):
    _, verifier, samples = enrolled_verifier(tmp_path)
    entered, release = threading.Event(), threading.Event()
    embedding = np.zeros(192, dtype=np.float32)
    embedding[0] = 1

    def extract(samples):
        entered.set()
        assert release.wait(2)
        return embedding

    verifier.extractor.extract = extract
    with ThreadPoolExecutor(1) as pool:
        future = pool.submit(verifier.verify_utterance, samples, request_id="retry", transcript="open editor")
        assert entered.wait(2)
        try:
            assert verifier.verify_utterance(None, request_id="retry").decision == "reject"
        finally:
            release.set()
        assert future.result().decision == "reject"
    assert not verifier.validate_receipt("retry", expected_text="open editor")


def test_receipt_store_is_bounded_without_waiting_for_consumer(tmp_path):
    _, verifier, samples = enrolled_verifier(tmp_path)
    for _ in range(300):
        verifier.verify_utterance(samples, transcript="open editor")
    assert len(verifier.verified_receipts) <= 256


def test_unpinned_model_is_never_loaded(tmp_path, monkeypatch):
    candidate = tmp_path / "speaker_verifier.onnx"
    candidate.write_bytes(b"unverified local model")
    loaded = []
    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace(
        SessionOptions=lambda: SimpleNamespace(),
        GraphOptimizationLevel=SimpleNamespace(ORT_ENABLE_ALL=1),
        InferenceSession=lambda *args, **kwargs: loaded.append(args),
    ))
    SpeakerEmbeddingExtractor(candidate)
    assert loaded == []


def test_diagnostic_pitch_uses_only_required_lags(monkeypatch):
    samples = np.sin(np.arange(16000) * 0.1).astype(np.float32) * 0.1
    monkeypatch.setattr(np, "correlate", lambda *args, **kwargs: pytest.fail("Unbounded quadratic autocorrelation"))
    embedding = SpeakerEmbeddingExtractor().extract(samples)
    assert embedding.shape == (192,)
    assert np.all(np.isfinite(embedding))


def test_diagnostic_receipt_cannot_authorize_an_action(tmp_path):
    _, verifier, samples = enrolled_verifier(tmp_path)
    result = verifier.verify_utterance(samples, transcript="open editor")
    action = ActionBinding.for_request("POST", "/api/requests", {"text": "open editor"})
    assert not verifier.validate_receipt(result.request_id, expected_text="open editor", expected_action=action)


@pytest.mark.parametrize("changed", [
    ("/api/requests", {"text": "open editor", "target_hwnd": 10}),
    ("/api/desktop/dictate", {"text": "open editor", "target_hwnd": 99}),
    ("/api/desktop/dictate", {"text": "open editor", "target_hwnd": 10, "delay_between_chars_s": 0.1}),
])
def test_receipt_binds_operation_and_all_parameters(tmp_path, changed):
    _, verifier, samples = enrolled_verifier(tmp_path)
    action = ActionBinding.for_request("POST", "/api/desktop/dictate", {"text": "open editor", "target_hwnd": 10})
    result = verifier.verify_utterance(samples, transcript="open editor", bind_action=action)
    changed_action = ActionBinding.for_request("POST", changed[0], changed[1])
    assert not verifier.validate_receipt(result.request_id, expected_text="open editor", expected_action=changed_action)
    assert verifier.validate_receipt(result.request_id, expected_text="open editor", expected_action=action)
    assert not verifier.validate_receipt(result.request_id, expected_text="open editor", expected_action=action)


def test_action_bound_receipt_requires_explicit_action_validation(tmp_path):
    _, verifier, samples = enrolled_verifier(tmp_path)
    action = ActionBinding.for_request("POST", "/api/requests", {"text": "open editor"})
    result = verifier.verify_utterance(samples, transcript="open editor", bind_action=action)
    assert not verifier.validate_receipt(result.request_id, expected_text="open editor")


def test_action_requires_a_nonempty_backend_bound_transcript(tmp_path):
    _, verifier, samples = enrolled_verifier(tmp_path)
    action = ActionBinding.for_request("POST", "/api/requests", {"text": None})
    result = verifier.verify_utterance(samples, bind_action=action)
    assert not verifier.validate_receipt(result.request_id, expected_action=action)
