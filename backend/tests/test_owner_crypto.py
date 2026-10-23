import pytest

from adix.owner import crypto


def test_dpapi_protect_and_unprotect_roundtrip():
    original = b'{"version": 1, "owner": "test"}'
    ciphertext = crypto.protect(original)
    assert isinstance(ciphertext, bytes)
    assert ciphertext != original
    decrypted = crypto.unprotect(ciphertext)
    assert decrypted == original


def test_dpapi_unprotect_tampered_data_fails_closed():
    original = b'{"secret": "embeddings"}'
    ciphertext = bytearray(crypto.protect(original))
    # Tamper with the ciphertext payload
    ciphertext[len(ciphertext) // 2] ^= 0xFF
    with pytest.raises(ValueError, match="tampered|failed"):
        crypto.unprotect(bytes(ciphertext))


def test_dpapi_empty_and_oversized_inputs_rejected():
    with pytest.raises(ValueError, match="empty|bounded"):
        crypto.protect(b"")
    with pytest.raises(ValueError, match="empty|bounded"):
        crypto.unprotect(b"")
    with pytest.raises(ValueError, match="bounded|size"):
        crypto.protect(b"x" * (10 * 1024 * 1024 + 1))


def test_dpapi_entropy_mismatch_fails_closed():
    original = b"secure-profile-record"
    ciphertext = crypto.protect(original, entropy=b"context-A")
    with pytest.raises(ValueError, match="tampered|failed"):
        crypto.unprotect(ciphertext, entropy=b"context-B")
    decrypted = crypto.unprotect(ciphertext, entropy=b"context-A")
    assert decrypted == original
