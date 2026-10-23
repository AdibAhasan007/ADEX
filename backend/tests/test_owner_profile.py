from adix.owner.profile import OwnerProfileStore


def test_profile_store_initially_not_enrolled(tmp_path):
    store = OwnerProfileStore(tmp_path / "owner.enc")
    assert store.is_enrolled() is False
    status = store.status()
    assert status["enrolled"] is False
    assert status["enrolled_at"] is None
    assert status["sample_count"] == 0


def test_profile_store_enroll_and_load_roundtrip(tmp_path):
    path = tmp_path / "owner.enc"
    store = OwnerProfileStore(path)
    status = store.enroll(owner_sid="S-1-5-21-test-owner", sample_count=3)
    assert status["enrolled"] is True
    assert status["enrolled_at"] is not None
    assert status["sample_count"] == 3
    assert status["languages"] == ["bn", "en"]

    # Verify reload in fresh store instance
    reloaded = OwnerProfileStore(path)
    assert reloaded.is_enrolled() is True
    assert reloaded.status() == status


def test_profile_file_is_encrypted_at_rest(tmp_path):
    path = tmp_path / "owner.enc"
    store = OwnerProfileStore(path)
    store.enroll(owner_sid="S-1-5-21-secret-owner-sid")

    raw_bytes = path.read_bytes()
    assert b"secret-owner-sid" not in raw_bytes
    assert b"\"enrolled\"" not in raw_bytes


def test_profile_store_corrupted_file_fails_safe(tmp_path):
    path = tmp_path / "owner.enc"
    store = OwnerProfileStore(path)
    store.enroll(owner_sid="S-1-5-21-test")

    # Corrupt the file
    path.write_bytes(b"invalid-ciphertext-data")
    reloaded = OwnerProfileStore(path)
    assert reloaded.is_enrolled() is False
    assert reloaded.status()["enrolled"] is False


def test_profile_reset_removes_file_and_state(tmp_path):
    path = tmp_path / "owner.enc"
    store = OwnerProfileStore(path)
    store.enroll(owner_sid="S-1-5-21-test")
    assert path.is_file()

    assert store.reset() is True
    assert not path.is_file()
    assert store.is_enrolled() is False
    assert store.reset() is False


def test_profile_status_sanitizes_sensitive_fields(tmp_path):
    store = OwnerProfileStore(tmp_path / "owner.enc")
    store.enroll(owner_sid="S-1-5-21-private-sid")
    status = store.status()
    assert "owner_sid" not in status
    assert "embeddings" not in status
