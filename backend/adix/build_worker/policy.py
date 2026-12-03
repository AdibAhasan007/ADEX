"""Pure immutable candidate container policy, never live isolation evidence.

These arguments are a future reviewed create plan. Constructing a policy or tuple
does not invoke a runtime, transfer source, accept isolation or grant execution.
"""

from dataclasses import dataclass
import re
import uuid


REQUIRED_CHECKS = ("filesystem", "host_secrets", "network", "resources", "timeout", "cleanup")


class WorkerPolicyError(ValueError):
    """A bounded policy error that never includes submitted identities or values."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(f"Build worker policy is invalid ({code}).")


@dataclass(frozen=True, slots=True)
class WorkerPolicy:
    image_id: str

    def __post_init__(self):
        if not isinstance(self.image_id, str) or not re.fullmatch(r"sha256:[a-f0-9]{64}", self.image_id):
            raise WorkerPolicyError("image_invalid")

    def create_args(self, run_id: str) -> tuple[str, ...]:
        """Return fixed Docker create arguments only, excluding the CLI executable."""
        try:
            if not isinstance(run_id, str) or len(run_id) != 36 or str(uuid.UUID(run_id)) != run_id:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise WorkerPolicyError("run_id_invalid") from None
        return (
            "create", "--name", f"adex-build-{run_id}",
            "--entrypoint", "/usr/local/bin/adex-worker",
            "--user", "65532:65532", "--network", "none", "--read-only",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
            "--pids-limit", "64", "--memory", "512m", "--memory-swap", "512m",
            "--cpus", "1", "--restart", "no", "--log-driver", "none",
            "--pull", "never", "--init", "--interactive", "--workdir", "/work",
            "--tmpfs", "/work:rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532,mode=0700",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m,uid=65532,gid=65532,mode=0700",
            self.image_id,
        )
