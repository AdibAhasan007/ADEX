"""Pure candidate worker policy never implies accepted execution or host access."""

from dataclasses import FrozenInstanceError
import uuid

import pytest

from adix.build_worker.policy import REQUIRED_CHECKS, WorkerPolicy, WorkerPolicyError


IMAGE_ID = "sha256:" + "a" * 64
RUN_ID = "16bd2e52-ad76-46a7-8367-5700ca931be5"


def test_candidate_create_arguments_are_exactly_bounded_and_have_no_host_access():
    policy = WorkerPolicy(IMAGE_ID)
    assert policy.create_args(RUN_ID) == (
        "create", "--name", f"adex-build-{RUN_ID}",
        "--entrypoint", "/usr/local/bin/adex-worker",
        "--user", "65532:65532", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
        "--pids-limit", "64", "--memory", "512m", "--memory-swap", "512m",
        "--cpus", "1", "--restart", "no", "--log-driver", "none",
        "--pull", "never", "--init", "--interactive", "--workdir", "/work",
        "--tmpfs", "/work:rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532,mode=0700",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m,uid=65532,gid=65532,mode=0700",
        IMAGE_ID,
    )
    assert REQUIRED_CHECKS == ("filesystem", "host_secrets", "network", "resources", "timeout", "cleanup")
    assert not hasattr(policy, "execute")
    assert not hasattr(policy, "execution_allowed")


@pytest.mark.parametrize("image", [
    "python:latest", "python@sha256:" + "a" * 64, "sha256:" + "A" * 64,
    "sha256:" + "a" * 63, "sha256:" + "a" * 65, "sha256:" + "g" * 64,
    " sha256:" + "a" * 64, "sha256:" + "a" * 64 + "\n", "PRIVATE-IMAGE",
    None, True, 123, [], {},
])
def test_image_requires_exact_immutable_lowercase_content_identity(image):
    with pytest.raises(WorkerPolicyError) as error:
        WorkerPolicy(image)
    assert error.value.code == "image_invalid"
    assert "PRIVATE-IMAGE" not in str(error.value)


@pytest.mark.parametrize("run_id", [
    RUN_ID.upper(), RUN_ID.replace("-", ""), "{" + RUN_ID + "}",
    "urn:uuid:" + RUN_ID, " " + RUN_ID, RUN_ID + "\n",
    "PRIVATE-RUN", "--privileged", None, True, 123, uuid.UUID(RUN_ID), [], {},
])
def test_run_identity_must_be_a_canonical_uuid_without_argument_injection(run_id):
    with pytest.raises(WorkerPolicyError) as error:
        WorkerPolicy(IMAGE_ID).create_args(run_id)
    assert error.value.code == "run_id_invalid"
    assert "PRIVATE-RUN" not in str(error.value)


def test_policy_cannot_be_mutated_and_returns_only_immutable_arguments():
    policy = WorkerPolicy(IMAGE_ID)
    with pytest.raises(FrozenInstanceError):
        policy.image_id = "sha256:" + "b" * 64
    args = policy.create_args(RUN_ID)
    assert isinstance(args, tuple)
    with pytest.raises(TypeError):
        args[0] = "run"


def test_create_plan_does_not_start_any_process(monkeypatch):
    import asyncio
    import subprocess

    def forbidden(*_args, **_kwargs):
        raise AssertionError("Pure worker policy cannot spawn a process")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", forbidden)
    assert WorkerPolicy(IMAGE_ID).create_args(RUN_ID)[-1] == IMAGE_ID
