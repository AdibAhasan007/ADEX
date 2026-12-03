"""A source pin binds reviewed image context; it never grants execution."""

from dataclasses import FrozenInstanceError
import hashlib
import json

import pytest

from adix.build_worker.source_pin import SourceImagePin, SourcePinError, load_source_pin


IMAGE = "sha256:" + "a" * 64
BASE = "docker.io/library/python@sha256:" + "b" * 64


def fixture_pin(directory):
    image = directory / "image"
    image.mkdir()
    contents = {"Dockerfile": b"ARG BASE_IMAGE\nFROM ${BASE_IMAGE}\n",
                "probe_worker.py": b"# public fixed probe fixture\r\n",
                ".dockerignore": b"*\n!Dockerfile\n!probe_worker.py\n"}
    for name, content in contents.items():
        (image / name).write_bytes(content)
    value = {"schema_version": 1, "protocol": "public-probe-v1", "image_id": IMAGE,
             "base_image": BASE, "dockerfile_sha256": hashlib.sha256(contents["Dockerfile"]).hexdigest(),
             "worker_sha256": hashlib.sha256(contents["probe_worker.py"]).hexdigest(),
             "dockerignore_sha256": hashlib.sha256(contents[".dockerignore"]).hexdigest()}
    (directory / "image.lock.json").write_text(json.dumps(value), encoding="utf-8")
    return value


def test_missing_pin_is_unconfigured_without_creating_source_or_lock(tmp_path):
    assert load_source_pin(tmp_path) is None
    assert list(tmp_path.iterdir()) == []


def test_exact_source_bytes_are_bound_to_an_immutable_typed_pin(tmp_path):
    expected = fixture_pin(tmp_path)
    pin = load_source_pin(tmp_path)
    assert isinstance(pin, SourceImagePin)
    assert pin.image_id == IMAGE and pin.base_image == BASE
    assert pin.as_dict() == expected
    assert not any(hasattr(pin, key) for key in ("execute", "acceptance", "execution_allowed", "runtime_path"))
    with pytest.raises(FrozenInstanceError):
        pin.image_id = "sha256:" + "c" * 64
    changed = pin.as_dict()
    changed["image_id"] = "sha256:" + "c" * 64
    assert pin.image_id == IMAGE


@pytest.mark.parametrize("field,value", [
    ("schema_version", True), ("schema_version", 1.0), ("schema_version", "1"),
    ("schema_version", 2), ("protocol", "PRIVATE"), ("protocol", None),
    ("image_id", "python:latest"), ("image_id", IMAGE.upper()),
    ("image_id", IMAGE + "\n"), ("image_id", 1),
    ("base_image", "python:3.12-slim-bookworm"),
    ("base_image", "untrusted.invalid/python@sha256:" + "b" * 64),
    ("base_image", BASE + "\n"), ("base_image", []),
    ("dockerfile_sha256", "a" * 63), ("worker_sha256", "z" * 64),
    ("dockerignore_sha256", "A" * 64), ("worker_sha256", {}),
])
def test_pin_schema_and_content_identifiers_are_strict(tmp_path, field, value):
    pin = fixture_pin(tmp_path)
    pin[field] = value
    (tmp_path / "image.lock.json").write_text(json.dumps(pin), encoding="utf-8")
    with pytest.raises(SourcePinError) as error:
        load_source_pin(tmp_path)
    assert error.value.code == "worker_pin_invalid"
    assert "PRIVATE" not in str(error.value) and str(tmp_path) not in str(error.value)


@pytest.mark.parametrize("field", ["schema_version", "protocol", "image_id", "base_image", "dockerfile_sha256", "worker_sha256", "dockerignore_sha256"])
def test_missing_pin_fields_are_rejected(tmp_path, field):
    pin = fixture_pin(tmp_path)
    del pin[field]
    (tmp_path / "image.lock.json").write_text(json.dumps(pin), encoding="utf-8")
    with pytest.raises(SourcePinError):
        load_source_pin(tmp_path)


@pytest.mark.parametrize("field", ["execution_allowed", "acceptance", "runtime_path", "command", "source_path"])
def test_extra_authority_or_path_fields_are_not_configuration(tmp_path, field):
    pin = fixture_pin(tmp_path)
    pin[field] = "PRIVATE"
    (tmp_path / "image.lock.json").write_text(json.dumps(pin), encoding="utf-8")
    with pytest.raises(SourcePinError) as error:
        load_source_pin(tmp_path)
    assert error.value.code == "worker_pin_invalid" and "PRIVATE" not in str(error.value)


@pytest.mark.parametrize("name", ["Dockerfile", "probe_worker.py", ".dockerignore"])
def test_tampered_image_context_cannot_reuse_old_pin(tmp_path, name):
    fixture_pin(tmp_path)
    target = tmp_path / "image" / name
    target.write_bytes(target.read_bytes() + b"# changed public source\n")
    with pytest.raises(SourcePinError) as error:
        load_source_pin(tmp_path)
    assert error.value.code == "worker_pin_source_mismatch"


def test_byte_hashing_does_not_normalize_line_endings(tmp_path):
    fixture_pin(tmp_path)
    worker = tmp_path / "image" / "probe_worker.py"
    worker.write_bytes(worker.read_bytes().replace(b"\r\n", b"\n"))
    with pytest.raises(SourcePinError) as error:
        load_source_pin(tmp_path)
    assert error.value.code == "worker_pin_source_mismatch"


@pytest.mark.parametrize("raw", [b"{PRIVATE", b"[]", b"null", b'"PRIVATE"', b"\xff", b" " * 8193])
def test_malformed_and_oversized_locks_fail_without_private_details(tmp_path, raw):
    (tmp_path / "image.lock.json").write_bytes(raw)
    with pytest.raises(SourcePinError) as error:
        load_source_pin(tmp_path)
    assert error.value.code == "worker_pin_invalid" and "PRIVATE" not in str(error.value)


def test_duplicate_json_keys_are_not_a_pin(tmp_path):
    value = fixture_pin(tmp_path)
    raw = json.dumps(value)[:-1] + ',"image_id":' + json.dumps(IMAGE) + "}"
    (tmp_path / "image.lock.json").write_text(raw, encoding="utf-8")
    with pytest.raises(SourcePinError) as error:
        load_source_pin(tmp_path)
    assert error.value.code == "worker_pin_invalid"


@pytest.mark.parametrize("name", ["Dockerfile", "probe_worker.py", ".dockerignore"])
def test_each_source_file_is_bounded_before_hashing(tmp_path, name):
    fixture_pin(tmp_path)
    (tmp_path / "image" / name).write_bytes(b"x" * 65537)
    with pytest.raises(SourcePinError) as error:
        load_source_pin(tmp_path)
    assert error.value.code == "worker_pin_invalid"


def test_missing_source_is_invalid_without_recreating_it(tmp_path):
    fixture_pin(tmp_path)
    (tmp_path / "image" / "Dockerfile").unlink()
    with pytest.raises(SourcePinError):
        load_source_pin(tmp_path)
    assert not (tmp_path / "image" / "Dockerfile").exists()


def test_read_permission_failure_has_only_safe_code(tmp_path, monkeypatch):
    fixture_pin(tmp_path)
    path_type = type(tmp_path)
    original = path_type.open
    def denied(path, *args, **kwargs):
        if path.name == "image.lock.json":
            raise PermissionError("PRIVATE-LOCATION")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(path_type, "open", denied)
    with pytest.raises(SourcePinError) as error:
        load_source_pin(tmp_path)
    assert error.value.code == "worker_pin_invalid" and "PRIVATE" not in str(error.value)


def test_source_pin_construction_also_validates_the_contract():
    with pytest.raises(SourcePinError):
        SourceImagePin("python:latest", BASE, "a" * 64, "b" * 64, "c" * 64)
