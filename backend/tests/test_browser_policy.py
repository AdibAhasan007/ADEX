"""Separate browser policy remains a pure fixed plan, never authority or execution."""

from dataclasses import FrozenInstanceError
import hashlib
from pathlib import Path
import uuid

import pytest

from adix.build_worker.browser_policy import BrowserPolicy, BrowserPolicyError


IMAGE = "sha256:" + "a" * 64
RUN = "16bd2e52-ad76-46a7-8367-5700ca931be5"
SECCOMP = Path(__file__).resolve().parents[1] / "adix/build_worker/browser_image/seccomp.json"
EXPECTED_SHA = "2874c3f4c2a1fdfbd0e83ecf7939acec7d21ed64b618b895bc0c84397bc9411e"


def profile():
    raw = SECCOMP.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_SHA
    return raw.decode("utf-8")


def test_browser_policy_has_exact_separate_limits_and_no_host_access():
    seccomp = profile()
    policy = BrowserPolicy(IMAGE, seccomp)
    assert policy.create_args(RUN) == (
        "create",
        "--name",
        "adex-build-" + RUN,
        "--entrypoint",
        "/usr/local/bin/adex-worker",
        "--user",
        "65532:65532",
        "--network",
        "none",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--security-opt",
        "seccomp=" + seccomp,
        "--pids-limit",
        "256",
        "--memory",
        "1024m",
        "--memory-swap",
        "1024m",
        "--cpus",
        "1",
        "--restart",
        "no",
        "--log-driver",
        "none",
        "--pull",
        "never",
        "--init",
        "--interactive",
        "--workdir",
        "/work",
        "--ipc",
        "private",
        "--shm-size",
        "64m",
        "--cgroupns",
        "private",
        "--tmpfs",
        "/work:rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532,mode=0700",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532,mode=0700",
        IMAGE,
    )
    assert len("seccomp=" + seccomp) <= 8192
    assert not hasattr(policy, "execute") and not hasattr(policy, "authority")


@pytest.mark.parametrize(
    "image",
    [
        None,
        True,
        123,
        [],
        {},
        "PRIVATE",
        "python:latest",
        "sha256:" + "A" * 64,
        "sha256:" + "a" * 63,
        "sha256:" + "a" * 65,
        " sha256:" + "a" * 64,
    ],
)
def test_image_is_immutable_content_identity_without_echo(image):
    with pytest.raises(BrowserPolicyError) as error:
        BrowserPolicy(image, profile())
    assert error.value.code == "image_invalid" and "PRIVATE" not in str(error.value)


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        1,
        {},
        [],
        "unconfined",
        "/host/private-profile.json",
        '{"defaultAction":"SCMP_ACT_ALLOW"}',
        " " * 8193,
    ],
)
def test_arbitrary_paths_or_relaxed_seccomp_profiles_are_never_admitted(value):
    with pytest.raises(BrowserPolicyError) as error:
        BrowserPolicy(IMAGE, value)
    assert error.value.code == "seccomp_invalid"
    assert "host" not in str(error.value)


def test_even_semantically_equivalent_profile_bytes_require_a_new_pin():
    with pytest.raises(BrowserPolicyError):
        BrowserPolicy(IMAGE, profile() + "\n")


@pytest.mark.parametrize(
    "run",
    [
        None,
        True,
        1,
        [],
        {},
        uuid.UUID(RUN),
        RUN.upper(),
        RUN.replace("-", ""),
        "{" + RUN + "}",
        " " + RUN,
        RUN + "\n",
        "--privileged",
        "PRIVATE",
    ],
)
def test_run_identity_is_canonical_and_safe(run):
    with pytest.raises(BrowserPolicyError) as error:
        BrowserPolicy(IMAGE, profile()).create_args(run)
    assert error.value.code == "run_id_invalid" and "PRIVATE" not in str(error.value)


def test_policy_is_immutable_and_cannot_start_native_work(monkeypatch):
    import asyncio
    import subprocess

    def forbidden(*_args, **_kwargs):
        pytest.fail("Pure browser policy cannot start native work")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    policy = BrowserPolicy(IMAGE, profile())
    with pytest.raises(FrozenInstanceError):
        policy.image_id = "sha256:" + "b" * 64
    assert isinstance(policy.create_args(RUN), tuple)
