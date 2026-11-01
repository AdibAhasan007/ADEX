"""Pure separately pinned browser limits; constructing arguments grants no authority."""

from dataclasses import dataclass, field
import hashlib
import re
import uuid


SECCOMP_SHA256 = "2874c3f4c2a1fdfbd0e83ecf7939acec7d21ed64b618b895bc0c84397bc9411e"


class BrowserPolicyError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Browser worker policy unavailable ({code}).")


@dataclass(frozen=True, slots=True)
class BrowserPolicy:
    image_id: str
    seccomp_json: str = field(repr=False)

    def __post_init__(self):
        if not isinstance(self.image_id, str) or not re.fullmatch(
            r"sha256:[a-f0-9]{64}", self.image_id
        ):
            raise BrowserPolicyError("image_invalid")
        if (
            not isinstance(self.seccomp_json, str)
            or not self.seccomp_json.isascii()
            or len(self.seccomp_json) > 8184
            or hashlib.sha256(self.seccomp_json.encode("ascii")).hexdigest() != SECCOMP_SHA256
        ):
            raise BrowserPolicyError("seccomp_invalid")

    def create_args(self, run_id):
        try:
            if not isinstance(run_id, str) or len(run_id) != 36 or str(uuid.UUID(run_id)) != run_id:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise BrowserPolicyError("run_id_invalid") from None
        return (
            "create",
            "--name",
            "adex-build-" + run_id,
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
            "seccomp=" + self.seccomp_json,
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
            self.image_id,
        )
