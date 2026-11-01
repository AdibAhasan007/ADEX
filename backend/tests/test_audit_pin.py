"""Static source image pins and qualification are configuration, never authority."""

from dataclasses import FrozenInstanceError
import hashlib
import json
from pathlib import Path
import uuid

import pytest

from adix.build_worker.audit_pin import (
    AuditImagePin,
    AuditPinError,
    load_audit_pin,
    qualification_ready,
)
from adix.build_worker.policy import WorkerPolicy


CONTEXT = {
    "Dockerfile": "audit_image/Dockerfile",
    "audit_worker.py": "audit_image/audit_worker.py",
    ".dockerignore": "audit_image/.dockerignore",
    "source_contracts.py": "source_contracts.py",
    "public_probes.py": "image/probe_worker.py",
}
PROBES = (
    "filesystem",
    "host_secrets",
    "network",
    "pids",
    "cpu",
    "oom",
    "timeout",
    "cleanup_write",
    "cleanup_read",
)


def setup_pin(root):
    hashes = []
    for name, relative in CONTEXT.items():
        source = root / relative
        source.parent.mkdir(parents=True, exist_ok=True)
        data = ("Public fixed source " + name + "\n").encode()
        source.write_bytes(data)
        hashes.append((name, hashlib.sha256(data).hexdigest()))
    pin = AuditImagePin(
        "sha256:" + "a" * 64, "docker.io/library/python@sha256:" + "b" * 64, tuple(hashes)
    )
    (root / "audit-image.lock.json").write_text(json.dumps(pin.as_dict()), encoding="utf-8")
    return pin


def evidence(pin):
    policy = WorkerPolicy(pin.image_id).create_args("00000000-0000-0000-0000-000000000000")
    return {
        "schema_version": 1,
        "protocol": "source-audit-v1",
        "scope": "fixed_public_probe_configuration_only",
        "image_pin": pin.as_dict(),
        "production_execution_allowed": False,
        "passed": True,
        "policy_sha256": hashlib.sha256(json.dumps(policy).encode()).hexdigest(),
        "owned_containers_remaining": 0,
        "checks": {
            name: True
            for name in ("filesystem", "host_secrets", "network", "resources", "timeout", "cleanup")
        },
        "trials": [
            {
                "run_id": str(uuid.uuid4()),
                "probe": name,
                "passed": True,
                "cleanup_verified": True,
                "error_code": None,
                "evidence": {},
                "duration_ms": 500,
            }
            for name in PROBES
        ],
    }


def save_evidence(root, value):
    (root / "audit-qualification.json").write_text(json.dumps(value), encoding="utf-8")


def test_missing_pin_and_qualification_do_not_create_files(tmp_path):
    assert load_audit_pin(tmp_path) is None
    assert not list(tmp_path.iterdir())


def test_exact_pin_round_trip_is_deeply_immutable_and_has_no_grant(tmp_path):
    pin = setup_pin(tmp_path)
    assert load_audit_pin(tmp_path) == pin
    assert isinstance(pin.context_sha256, tuple)
    assert all(isinstance(pair, tuple) for pair in pin.context_sha256)
    with pytest.raises(FrozenInstanceError):
        pin.image_id = "sha256:" + "c" * 64
    copy = pin.as_dict()
    copy["context_sha256"]["Dockerfile"] = "d" * 64
    assert dict(pin.context_sha256)["Dockerfile"] != "d" * 64
    assert set(copy) == {"schema_version", "protocol", "image_id", "base_image", "context_sha256"}


@pytest.mark.parametrize(
    "patch",
    [
        {"schema_version": True},
        {"schema_version": 2},
        {"protocol": "public-probe-v1"},
        {"image_id": "python:latest"},
        {"image_id": "sha256:" + "A" * 64},
        {"base_image": "python@sha256:" + "b" * 64},
        {"base_image": "docker.io/untrusted/python@sha256:" + "b" * 64},
        {"context_sha256": {"../PRIVATE": "b" * 64}},
        {"context_sha256": []},
        {"execution_allowed": True},
        {"authority": "PRIVATE-CREDENTIAL"},
    ],
)
def test_invalid_or_untrusted_pin_is_safe(tmp_path, patch):
    value = setup_pin(tmp_path).as_dict()
    value.update(patch)
    (tmp_path / "audit-image.lock.json").write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(AuditPinError) as error:
        load_audit_pin(tmp_path)
    assert "PRIVATE" not in str(error.value) and str(tmp_path) not in str(error.value)


@pytest.mark.parametrize("name", tuple(CONTEXT))
def test_any_context_change_invalidates_pin(tmp_path, name):
    setup_pin(tmp_path)
    (tmp_path / CONTEXT[name]).write_bytes(b"Changed public context")
    with pytest.raises(AuditPinError) as error:
        load_audit_pin(tmp_path)
    assert error.value.code == "worker_audit_pin_source_mismatch"


@pytest.mark.parametrize(
    "case",
    ["oversized_lock", "oversized_source", "duplicate_key", "invalid_json", "missing_source"],
)
def test_pin_parse_and_read_bounds(tmp_path, case):
    setup_pin(tmp_path)
    lock = tmp_path / "audit-image.lock.json"
    if case == "oversized_lock":
        lock.write_bytes(b" " * 8193)
    elif case == "oversized_source":
        (tmp_path / "source_contracts.py").write_bytes(b"x" * 65537)
    elif case == "duplicate_key":
        lock.write_text('{"schema_version":1,"schema_version":1}', encoding="utf-8")
    elif case == "invalid_json":
        lock.write_text('["PRIVATE"]', encoding="utf-8")
    else:
        (tmp_path / "source_contracts.py").unlink()
    with pytest.raises(AuditPinError):
        load_audit_pin(tmp_path)


def test_only_current_exact_pin_and_all_trials_qualify(tmp_path):
    pin = setup_pin(tmp_path)
    assert qualification_ready(pin, tmp_path) is False
    save_evidence(tmp_path, evidence(pin))
    assert qualification_ready(pin, tmp_path) is True
    assert not hasattr(pin, "authority")
    (tmp_path / "source_contracts.py").write_bytes(b"changed after pin load")
    assert qualification_ready(pin, tmp_path) is False


@pytest.mark.parametrize(
    "case",
    [
        "protocol",
        "scope",
        "schema_bool",
        "execution",
        "pass_int",
        "policy",
        "owned_bool",
        "owned_nonzero",
        "pin",
        "missing_check",
        "extra_check",
        "false_check",
        "check_int",
        "missing_probe",
        "duplicate_probe",
        "duplicate_run",
        "bad_run",
        "trial_failed",
        "cleanup_failed",
        "error",
        "missing_error",
        "pass_int_trial",
    ],
)
def test_forged_stale_or_incomplete_qualification_is_unready(tmp_path, case):
    pin = setup_pin(tmp_path)
    value = evidence(pin)
    if case == "protocol":
        value["protocol"] = "public-probe-v1"
    elif case == "scope":
        value["scope"] = "arbitrary_execution"
    elif case == "schema_bool":
        value["schema_version"] = True
    elif case == "execution":
        value["production_execution_allowed"] = True
    elif case == "pass_int":
        value["passed"] = 1
    elif case == "policy":
        value["policy_sha256"] = "f" * 64
    elif case == "owned_bool":
        value["owned_containers_remaining"] = False
    elif case == "owned_nonzero":
        value["owned_containers_remaining"] = 1
    elif case == "pin":
        value["image_pin"]["image_id"] = "sha256:" + "c" * 64
    elif case == "missing_check":
        value["checks"].pop("timeout")
    elif case == "extra_check":
        value["checks"]["owner"] = True
    elif case == "false_check":
        value["checks"]["timeout"] = False
    elif case == "check_int":
        value["checks"]["timeout"] = 1
    elif case == "missing_probe":
        value["trials"].pop()
    elif case == "duplicate_probe":
        value["trials"][-1]["probe"] = "filesystem"
    elif case == "duplicate_run":
        value["trials"][-1]["run_id"] = value["trials"][0]["run_id"]
    elif case == "bad_run":
        value["trials"][-1]["run_id"] = "PRIVATE"
    elif case == "trial_failed":
        value["trials"][-1]["passed"] = False
    elif case == "cleanup_failed":
        value["trials"][-1]["cleanup_verified"] = False
    elif case == "error":
        value["trials"][-1]["error_code"] = "worker_cleanup_required"
    elif case == "missing_error":
        value["trials"][-1].pop("error_code")
    elif case == "pass_int_trial":
        value["trials"][-1]["passed"] = 1
    save_evidence(tmp_path, value)
    assert qualification_ready(pin, tmp_path) is False


@pytest.mark.parametrize("case", ["oversized", "duplicate", "nan", "not_mapping"])
def test_untrusted_qualification_json_never_crashes_or_qualifies(tmp_path, case):
    pin = setup_pin(tmp_path)
    path = tmp_path / "audit-qualification.json"
    content = {
        "oversized": " " * 65537,
        "duplicate": '{"passed":true,"passed":true}',
        "nan": '{"passed":NaN}',
        "not_mapping": '["PRIVATE"]',
    }[case]
    path.write_text(content, encoding="utf-8")
    assert qualification_ready(pin, tmp_path) is False


def test_indirect_source_and_lock_are_not_followed(tmp_path, monkeypatch):
    setup_pin(tmp_path)
    original = Path.is_symlink
    monkeypatch.setattr(
        Path, "is_symlink", lambda self: self.name == "source_contracts.py" or original(self)
    )
    with pytest.raises(AuditPinError):
        load_audit_pin(tmp_path)
