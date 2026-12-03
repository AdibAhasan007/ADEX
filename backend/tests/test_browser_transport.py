"""Pure browser CLI argument translation; never invoke a native process."""

from pathlib import Path

import pytest

from adix.build_worker.browser_policy import BrowserPolicy
from adix.build_worker.transport import WorkerTransportError


ROOT = Path(__file__).resolve().parents[1] / "adix/build_worker"
RUN = "16bd2e52-ad76-46a7-8367-5700ca931be5"
IMAGE = "sha256:" + "a" * 64


def transport(tmp_path):
    from adix.build_worker.browser_transport import BrowserDockerTransport

    return BrowserDockerTransport(runtime_path=tmp_path / "never-invoked-docker.exe")


def arguments():
    return BrowserPolicy(IMAGE, (ROOT / "browser_image/seccomp.json").read_text(encoding="ascii")).create_args(RUN)


def test_exact_pinned_inline_profile_is_written_exclusively_and_only_one_arg_changes(tmp_path):
    owned = tmp_path / "owned-cli"
    owned.mkdir()
    original = arguments()
    translated = transport(tmp_path)._cli_arguments(original, str(owned))
    profile = owned / "browser-seccomp.json"
    index = next(index for index, arg in enumerate(original) if arg.startswith("seccomp="))
    assert translated == (*original[:index], "seccomp=" + str(profile), *original[index + 1:])
    assert profile.read_bytes() == original[index].removeprefix("seccomp=").encode("ascii")
    assert tuple(owned.iterdir()) == (profile,)
    assert original[index].startswith("seccomp={")


@pytest.mark.parametrize("command", [("info",), ("image", "inspect", IMAGE), ("inspect", "public-id"),
                                     ("start", "--attach", "public-id"), ("rm", "--force", "public-id"),
                                     ("container", "ls", "--all")])
def test_noncreate_lifecycle_is_unchanged_and_writes_no_file(tmp_path, command):
    assert transport(tmp_path)._cli_arguments(command, tmp_path) is command
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("profile", ["unconfined", "C:/private/profile.json", "{\"defaultAction\":\"SCMP_ACT_ALLOW\"}",
                                     "", "{}", "https://example.com/profile.json"])
def test_unknown_relaxed_or_file_profile_rejects_without_reading_or_writing(tmp_path, profile):
    supplied = ("create", "--security-opt", "seccomp=" + profile, IMAGE)
    with pytest.raises(WorkerTransportError) as error:
        transport(tmp_path)._cli_arguments(supplied, tmp_path)
    assert error.value.code == "worker_cli_invalid"
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("mode", ["missing", "duplicate", "without_security_flag", "equal_flag", "changed_bytes"])
def test_only_one_exact_security_option_is_translated(tmp_path, mode):
    original = arguments()
    index = next(index for index, arg in enumerate(original) if arg.startswith("seccomp="))
    if mode == "missing":
        supplied = (*original[:index - 1], *original[index + 1:])
    elif mode == "duplicate":
        supplied = (*original[:-1], "--security-opt", original[index], original[-1])
    elif mode == "without_security_flag":
        supplied = (*original[:index - 1], original[index], *original[index + 1:])
    elif mode == "equal_flag":
        supplied = (*original[:index - 1], "--security-opt=" + original[index], *original[index + 1:])
    else:
        supplied = (*original[:index], original[index] + " ", *original[index + 1:])
    with pytest.raises(WorkerTransportError):
        transport(tmp_path)._cli_arguments(supplied, tmp_path)
    assert not list(tmp_path.iterdir())


def test_existing_file_is_not_read_or_overwritten(tmp_path):
    path = tmp_path / "browser-seccomp.json"
    path.write_bytes(b"existing public fixture")
    with pytest.raises(WorkerTransportError):
        transport(tmp_path)._cli_arguments(arguments(), tmp_path)
    assert path.read_bytes() == b"existing public fixture"


@pytest.mark.parametrize("extra", [("--security-opt=seccomp=unconfined",), ("--security-opt", "seccomp:unconfined")])
def test_alternate_additional_seccomp_option_cannot_hide_beside_pinned_profile(tmp_path, extra):
    original = arguments()
    with pytest.raises(WorkerTransportError):
        transport(tmp_path)._cli_arguments((*original[:-1], *extra, original[-1]), tmp_path)
    assert not list(tmp_path.iterdir())


def test_config_must_be_an_existing_owned_directory(tmp_path):
    with pytest.raises(WorkerTransportError):
        transport(tmp_path)._cli_arguments(arguments(), tmp_path / "absent")
    assert not list(tmp_path.iterdir())
