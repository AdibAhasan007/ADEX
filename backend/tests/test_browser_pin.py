"""Pinned browser configuration is current-source evidence, never owner authority."""

from dataclasses import FrozenInstanceError
import hashlib
import json
import os
from pathlib import Path
import uuid

import pytest

from adix.build_worker.browser_pin import (
    BrowserPin,
    BrowserPinError,
    load_browser_pin,
    qualification_ready,
)
from adix.build_worker.browser_policy import BrowserPolicy


BASE = "mcr.microsoft.com/playwright/python@sha256:07c5362a4512ffca347cc5d1a888ff5e6375ff6b9314e97813effcc0fc7d5593"
SECCOMP = Path(__file__).resolve().parents[1] / "adix/build_worker/browser_image/seccomp.json"
CONTEXT = {
    "Dockerfile": "browser_image/Dockerfile",
    "browser_worker.py": "browser_image/browser_worker.py",
    "browser_probes.py": "browser_image/browser_probes.py",
    ".dockerignore": "browser_image/.dockerignore",
    "browser_contracts.py": "browser_contracts.py",
    "source_contracts.py": "source_contracts.py",
    "templates.json": "browser_image/templates.json",
    "seccomp.json": "browser_image/seccomp.json",
    "requirements.txt": "browser_image/requirements.txt",
    "runtime.lock.json": "browser_image/runtime.lock.json",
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
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = (
            SECCOMP.read_bytes()
            if name == "seccomp.json"
            else ("Fixed public source " + name).encode()
        )
        path.write_bytes(raw)
        hashes.append((name, hashlib.sha256(raw).hexdigest()))
    pin = BrowserPin("sha256:" + "a" * 64, BASE, tuple(hashes))
    (root / "browser-image.lock.json").write_text(json.dumps(pin.as_dict()), encoding="utf-8")
    return pin


def evidence(pin, root):
    args = BrowserPolicy(pin.image_id, (root / CONTEXT["seccomp.json"]).read_text()).create_args(
        "00000000-0000-0000-0000-000000000000"
    )
    return {
        "schema_version": 1,
        "protocol": "browser-template-v1",
        "scope": "fixed_public_probe_configuration_only",
        "image_pin": pin.as_dict(),
        "production_execution_allowed": False,
        "passed": True,
        "policy_sha256": hashlib.sha256(json.dumps(args).encode()).hexdigest(),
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
            }
            for name in PROBES
        ],
    }


def save(root, value):
    (root / "browser-qualification.json").write_text(json.dumps(value), encoding="utf-8")


def test_missing_fixed_pin_does_not_create_anything(tmp_path):
    assert load_browser_pin(tmp_path) is None and list(tmp_path.iterdir()) == []


def test_current_pin_roundtrips_deeply_immutable_without_grant(tmp_path):
    pin = setup_pin(tmp_path)
    assert load_browser_pin(tmp_path) == pin
    assert not hasattr(pin, "authority") and not hasattr(pin, "execute")
    with pytest.raises(FrozenInstanceError):
        pin.image_id = "sha256:" + "b" * 64
    value = pin.as_dict()
    value["context_sha256"]["Dockerfile"] = "b" * 64
    assert dict(pin.context_sha256)["Dockerfile"] != "b" * 64
    assert len(pin.context_sha256) == 10


@pytest.mark.parametrize(
    "patch",
    [
        {"schema_version": True},
        {"schema_version": 2},
        {"protocol": "source-audit-v1"},
        {"image_id": "python:latest"},
        {"base_image": "mcr.microsoft.com/playwright/python:latest"},
        {"base_image": "docker.io/library/python@sha256:" + "b" * 64},
        {"base_image": "mcr.microsoft.com/playwright/python@sha256:" + "b" * 64},
        {"context_sha256": {"../PRIVATE": "b" * 64}},
        {"context_sha256": []},
        {"authority": "PRIVATE"},
    ],
)
def test_bad_schema_base_or_untrusted_context_never_qualifies(tmp_path, patch):
    value = setup_pin(tmp_path).as_dict()
    value.update(patch)
    (tmp_path / "browser-image.lock.json").write_text(json.dumps(value), encoding="utf-8")
    with pytest.raises(BrowserPinError) as error:
        load_browser_pin(tmp_path)
    assert "PRIVATE" not in str(error.value) and str(tmp_path) not in str(error.value)


@pytest.mark.parametrize("name", tuple(CONTEXT))
def test_every_fixed_context_byte_hash_is_required(tmp_path, name):
    setup_pin(tmp_path)
    (tmp_path / CONTEXT[name]).write_bytes(b"Changed fixed source")
    with pytest.raises(BrowserPinError) as error:
        load_browser_pin(tmp_path)
    assert error.value.code == "worker_browser_pin_source_mismatch"


@pytest.mark.parametrize(
    "case",
    [
        "lock_oversize",
        "source_oversize",
        "catalog_oversize",
        "duplicate",
        "nan",
        "missing",
        "hardlink",
    ],
)
def test_bounded_fixed_reads_reject_indirect_or_malformed_data(tmp_path, case):
    setup_pin(tmp_path)
    lock = tmp_path / "browser-image.lock.json"
    if case == "lock_oversize":
        lock.write_bytes(b" " * 8193)
    elif case == "source_oversize":
        (tmp_path / "source_contracts.py").write_bytes(b"x" * 65537)
    elif case == "catalog_oversize":
        (tmp_path / CONTEXT["templates.json"]).write_bytes(b"x" * 262145)
    elif case == "duplicate":
        lock.write_text('{"schema_version":1,"schema_version":1}')
    elif case == "nan":
        lock.write_text('{"schema_version":NaN}')
    elif case == "missing":
        (tmp_path / "source_contracts.py").unlink()
    else:
        os.link(tmp_path / "source_contracts.py", tmp_path / "public-copy.py")
    with pytest.raises(BrowserPinError):
        load_browser_pin(tmp_path)


def test_only_current_pin_all_six_groups_and_nine_clean_trials_are_ready(tmp_path):
    pin = setup_pin(tmp_path)
    assert qualification_ready(pin, tmp_path) is False
    save(tmp_path, evidence(pin, tmp_path))
    assert qualification_ready(pin, tmp_path) is True
    (tmp_path / "source_contracts.py").write_bytes(b"Source changed after pin read")
    assert qualification_ready(pin, tmp_path) is False


@pytest.mark.parametrize(
    "case",
    [
        "schema",
        "protocol",
        "scope",
        "production",
        "passed",
        "policy",
        "owned_bool",
        "owned_nonzero",
        "pin",
        "check_missing",
        "check_extra",
        "check_int",
        "check_false",
        "trial_missing",
        "probe_duplicate",
        "run_duplicate",
        "run_bad",
        "trial_pass_int",
        "trial_false",
        "trial_cleanup",
        "trial_error",
        "trial_missing_error",
    ],
)
def test_failed_or_forged_qualification_is_never_admission(tmp_path, case):
    pin = setup_pin(tmp_path)
    value = evidence(pin, tmp_path)
    if case == "schema":
        value["schema_version"] = True
    elif case == "protocol":
        value["protocol"] = "source-audit-v1"
    elif case == "scope":
        value["scope"] = "arbitrary_browser_execution"
    elif case == "production":
        value["production_execution_allowed"] = True
    elif case == "passed":
        value["passed"] = 1
    elif case == "policy":
        value["policy_sha256"] = "b" * 64
    elif case == "owned_bool":
        value["owned_containers_remaining"] = False
    elif case == "owned_nonzero":
        value["owned_containers_remaining"] = 1
    elif case == "pin":
        value["image_pin"]["image_id"] = "sha256:" + "b" * 64
    elif case == "check_missing":
        value["checks"].pop("timeout")
    elif case == "check_extra":
        value["checks"]["authority"] = True
    elif case == "check_int":
        value["checks"]["timeout"] = 1
    elif case == "check_false":
        value["checks"]["timeout"] = False
    elif case == "trial_missing":
        value["trials"].pop()
    elif case == "probe_duplicate":
        value["trials"][-1]["probe"] = "filesystem"
    elif case == "run_duplicate":
        value["trials"][-1]["run_id"] = value["trials"][0]["run_id"]
    elif case == "run_bad":
        value["trials"][-1]["run_id"] = "PRIVATE"
    elif case == "trial_pass_int":
        value["trials"][-1]["passed"] = 1
    elif case == "trial_false":
        value["trials"][-1]["passed"] = False
    elif case == "trial_cleanup":
        value["trials"][-1]["cleanup_verified"] = False
    elif case == "trial_error":
        value["trials"][-1]["error_code"] = "cleanup_pending"
    else:
        value["trials"][-1].pop("error_code")
    save(tmp_path, value)
    assert qualification_ready(pin, tmp_path) is False


@pytest.mark.parametrize("case", ["oversized", "duplicate", "nan", "array"])
def test_qualification_json_is_bounded_strict_and_safe(tmp_path, case):
    pin = setup_pin(tmp_path)
    raw = {
        "oversized": b" " * 65537,
        "duplicate": b'{"passed":true,"passed":true}',
        "nan": b'{"passed":NaN}',
        "array": b"[]",
    }[case]
    (tmp_path / "browser-qualification.json").write_bytes(raw)
    assert qualification_ready(pin, tmp_path) is False
