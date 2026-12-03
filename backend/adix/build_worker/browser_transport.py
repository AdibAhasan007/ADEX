"""Translate the pinned browser seccomp bytes to an owned Docker CLI file."""

import hashlib
from pathlib import Path

from .browser_policy import SECCOMP_SHA256
from .transport import DockerTransport, WorkerTransportError


class BrowserDockerTransport(DockerTransport):
    def _cli_arguments(self, arguments, config):
        if not isinstance(arguments, tuple) or not arguments or not all(isinstance(arg, str) for arg in arguments):
            raise WorkerTransportError("worker_cli_invalid")
        if arguments[0] != "create":
            return arguments
        candidates = [index for index, arg in enumerate(arguments)
                      if arg.startswith(("seccomp=", "seccomp:", "--security-opt=seccomp"))]
        if len(candidates) != 1:
            raise WorkerTransportError("worker_cli_invalid")
        index = candidates[0]
        raw = arguments[index].removeprefix("seccomp=")
        if (not arguments[index].startswith("seccomp=") or index == 0 or arguments[index - 1] != "--security-opt"
                or not raw.isascii() or len(raw) > 8184
                or hashlib.sha256(raw.encode("ascii")).hexdigest() != SECCOMP_SHA256):
            raise WorkerTransportError("worker_cli_invalid")
        directory = Path(config)
        if (not directory.is_absolute() or not directory.is_dir() or directory.is_symlink()
                or getattr(directory, "is_junction", lambda: False)()):
            raise WorkerTransportError("worker_cli_invalid")
        profile = directory / "browser-seccomp.json"
        try:
            # The base transport owns this fresh directory for the CLI lifetime.
            # Never read, reuse or overwrite a caller-supplied profile file.
            with profile.open("xb") as stream:
                stream.write(raw.encode("ascii"))
        except OSError:
            raise WorkerTransportError("worker_cli_invalid") from None
        return (*arguments[:index], "seccomp=" + str(profile), *arguments[index + 1:])
