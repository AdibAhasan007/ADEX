"""Typed contracts and data structures for the ADIX agentic gateway."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import time
from typing import Any, Literal


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    tool_name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    tool_name: str
    success: bool
    output: Any
    error: str | None = None


@dataclass(frozen=True)
class ToolDecision:
    thought: str
    call: ToolCall
    kind: Literal["tool"] = field(default="tool", init=False)


@dataclass(frozen=True)
class FinishDecision:
    summary: str
    thought: str = ""
    kind: Literal["finish"] = field(default="finish", init=False)


@dataclass(frozen=True)
class BlockDecision:
    reason: str
    thought: str = ""
    kind: Literal["block"] = field(default="block", init=False)


PlannerDecision = ToolDecision | FinishDecision | BlockDecision


@dataclass(frozen=True)
class ArtifactDigest:
    path: str
    sha256: str


@dataclass(frozen=True)
class VerificationRecord:
    task_id: str
    attempt_id: str
    criterion_id: str
    artifact_digests: tuple[ArtifactDigest, ...]
    verifier_name: str
    verifier_version: str
    passed: bool
    summary: str

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id, "attempt_id": self.attempt_id, "criterion_id": self.criterion_id,
            "artifacts": [item.path for item in self.artifact_digests],
            "artifact_digests": {item.path: item.sha256 for item in self.artifact_digests},
            "verifier_name": self.verifier_name, "verifier_version": self.verifier_version,
            "passed": self.passed, "summary": self.summary,
        }


@dataclass(frozen=True)
class AgentAuthority:
    task_id: str
    project_id: str
    allowed_tools: frozenset[str]
    max_steps: int = 12
    created_at: float = field(default_factory=time.monotonic)
    ttl_seconds: float = 600.0  # 10 minutes maximum authority lifetime
    source_request_id: str = ""
    scope_id: str = ""
    goal_sha256: str = ""
    workspace_root: str = ""
    project_root: str = ""
    profile_revision: str = ""
    cancel_generation: int = 0
    task_generation: int = 0
    _registry: Any = field(default=None, repr=False, compare=False)

    @property
    def steps_executed(self) -> int:
        return self._registry.steps(self) if self._registry is not None else 0

    def is_expired(self) -> bool:
        now = self._registry.clock() if self._registry is not None else time.monotonic()
        return (now - self.created_at) >= self.ttl_seconds

    def can_execute_step(self) -> bool:
        return not self.is_expired() and self.steps_executed < self.max_steps

    def increment_step(self) -> None:
        self.validate_context()
        self._registry.advance(self)

    def validate_context(self, **context) -> None:
        if self._registry is None:
            raise PermissionError("No backend owner authority is registered.")
        self._registry.validate(self, **context)

    def claim(self) -> None:
        self.validate_context()
        self._registry.claim(self)

    def revoke(self) -> None:
        if self._registry is not None:
            self._registry.revoke(self)

    def publication_guard(self, *, workspace=None):
        if self._registry is None:
            raise PermissionError("No backend owner authority is registered.")
        return self._registry.publication(self, workspace=workspace)


@dataclass
class AgentStep:
    step_index: int
    thought: str
    tool_call: ToolCall | None = None
    tool_result: ToolResult | None = None
    verdict: str | None = None


@dataclass
class AgentExecutionReport:
    task_id: str
    project_id: str
    goal: str
    status: str  # "completed", "failed", "blocked", "cancelled"
    steps: list[AgentStep] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    error: str | None = None
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    finished_at: str | None = None
    verification_records: list[VerificationRecord] = field(default_factory=list)
    error_code: str | None = None
    error_stage: str | None = None
