"""Ephemeral capabilities issued only from an owned, accepted utterance review.

Nothing here accepts browser scores, legacy diagnostic receipts or serialized
authority. Production owned reviews currently fail acceptance; that lock remains.
"""

from dataclasses import dataclass
from contextlib import contextmanager
import hashlib
import re
import time
from threading import RLock
import uuid

from .contracts import AgentAuthority
from .task_spec import TaskSpec, parse_task_spec
from .tools import TOOL_SCHEMAS
from ..owner.action_binding import ActionBinding


def goal_digest(goal: str) -> str:
    return hashlib.sha256(goal.encode("utf-8")).hexdigest()


def goal_action(task_id: str, project_id: str, goal: str, task_spec: TaskSpec) -> ActionBinding:
    return ActionBinding.for_request("POST", "/api/requests", {
        "text": goal, "task_id": task_id, "project_id": project_id, "spec": task_spec.to_dict(),
    })


def project_root(workspace, project_id: str) -> str:
    if not isinstance(project_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", project_id):
        raise PermissionError("Invalid authorized project identity.")
    base = workspace.base_dir.resolve()
    target = (base / project_id).resolve()
    if target.parent != base or target != base / project_id:
        raise PermissionError("Project root escapes the authorized workspace.")
    return str(target)


@dataclass
class _Grant:
    authority: AgentAuthority
    spec: TaskSpec
    claimed: bool = False
    revoked: bool = False
    steps: int = 0
    task_generation: int = 0


class GoalAuthorityRegistry:
    def __init__(self, workspace, owned_reviews, *, current_profile, cancel_generation,
                 task_lookup=None, clock=time.monotonic):
        self.workspace = workspace
        self.owned_reviews = owned_reviews
        self.current_profile = current_profile
        self.cancel_generation = cancel_generation
        self.task_lookup = task_lookup
        self.clock = clock
        self._grants: dict[str, _Grant] = {}
        self._used_requests: set[str] = set()
        self._publication_lock = RLock()

    def issue(self, review, *, task_id: str, project_id: str, goal: str, task_spec: TaskSpec,
              allowed_tools: frozenset[str], max_steps: int = 12, ttl_seconds: float = 600) -> AgentAuthority:
        checked = parse_task_spec(task_spec)
        tools = frozenset(allowed_tools)
        if (not tools or not tools <= TOOL_SCHEMAS.keys() or type(max_steps) is not int
                or not 1 <= max_steps <= 12 or not isinstance(ttl_seconds, (int, float))
                or isinstance(ttl_seconds, bool) or not 0 < ttl_seconds <= 600):
            raise PermissionError("Invalid inherited execution limits.")
        # Consume only the exact object previously issued by the owned pipeline.
        # It rechecks acceptance/profile/action/expiry before any grant is minted.
        self.owned_reviews.consume_authorized_review(review, goal_action(task_id, project_id, goal, checked))
        request_id = getattr(review, "request_id", None)
        try:
            valid_id = isinstance(request_id, str) and str(uuid.UUID(request_id)) == request_id
        except ValueError:
            valid_id = False
        if (not valid_id or request_id in self._used_requests or not review.authorization_ready
                or review.text != goal or not goal.strip() or len(goal) > 16_000
                or review.profile_revision != self.current_profile()
                or not 0 <= self.clock() - review.issued_monotonic < 30):
            raise PermissionError("No fresh accepted owner evidence for this goal.")
        self._used_requests.add(request_id)
        # A fresh continuation may reference the same immutable task scope, but
        # requires a new owned request and cannot revive the old capability.
        previous = self._grants.get(checked.scope_id)
        if previous:
            self.revoke(previous.authority)
        task = self.task_lookup(task_id) if self.task_lookup is not None else None
        generation = task.get("authority_generation", 0) if task else 0
        authority = AgentAuthority(
            task_id=task_id, project_id=project_id, allowed_tools=tools, max_steps=max_steps,
            created_at=self.clock(), ttl_seconds=float(ttl_seconds), source_request_id=request_id,
            scope_id=checked.scope_id, goal_sha256=goal_digest(goal),
            workspace_root=str(self.workspace.base_dir.resolve()), project_root=project_root(self.workspace, project_id),
            profile_revision=review.profile_revision, cancel_generation=self.cancel_generation(), _registry=self,
            task_generation=generation,
        )
        self._grants[authority.scope_id] = _Grant(authority, checked, task_generation=generation)
        self.validate(authority, task_id=task_id, project_id=project_id, goal=goal)
        return authority

    def _record(self, authority: AgentAuthority) -> _Grant:
        record = self._grants.get(authority.scope_id)
        if record is None or record.authority is not authority or record.revoked:
            raise PermissionError("Owner execution authority is missing, copied or revoked.")
        return record

    def validate(self, authority, *, workspace=None, task_id=None, project_id=None, goal=None, task_spec=None):
        record = self._record(authority)
        active_workspace = workspace or self.workspace
        if authority.is_expired():
            raise PermissionError("Agent authority has expired.")
        if (self.current_profile() != authority.profile_revision
                or self.cancel_generation() != authority.cancel_generation):
            raise PermissionError("Owner profile or cancellation generation changed.")
        if (str(active_workspace.base_dir.resolve()) != authority.workspace_root
                or project_root(active_workspace, authority.project_id) != authority.project_root
                or task_id is not None and task_id != authority.task_id
                or project_id is not None and project_id != authority.project_id
                or goal is not None and goal_digest(goal) != authority.goal_sha256
                or task_spec is not None and parse_task_spec(task_spec) != record.spec):
            raise PermissionError("Execution context exceeds the authorized goal or workspace.")
        if self.task_lookup is not None:
            task = self.task_lookup(authority.task_id)
            if (not task or task["status"] not in {"queued", "running", "verifying"}
                    or task.get("authority_generation", 0) != record.task_generation
                    or task.get("attempt_id") not in {None, authority.source_request_id}
                    or task.get("lease_expires_at") is not None and task["lease_expires_at"] <= time.time()
                    or goal_digest(task["title"]) != authority.goal_sha256
                    or task.get("project_id") not in {None, authority.project_id}
                    or not task.get("spec_valid", True)
                    or task.get("spec") is not None and parse_task_spec(task["spec"]) != record.spec):
                record.revoked = True
                raise PermissionError("Saved task no longer matches active owner authority.")

    def claim(self, authority):
        record = self._record(authority)
        if record.claimed:
            raise PermissionError("Owner execution authority was already claimed.")
        record.claimed = True

    def specification(self, authority):
        return self._record(authority).spec

    def steps(self, authority) -> int:
        return self._record(authority).steps

    def advance(self, authority):
        record = self._record(authority)
        if not record.claimed or record.steps >= authority.max_steps:
            raise PermissionError("Owner authority step budget is unavailable.")
        record.steps += 1

    def revoke(self, authority):
        with self._publication_lock:
            record = self._grants.get(authority.scope_id)
            if record and record.authority is authority:
                record.revoked = True

    @contextmanager
    def publication(self, authority, *, workspace=None):
        """Serialize the final synchronous effect with physical revocation."""
        with self._publication_lock:
            self.validate(authority, workspace=workspace)
            yield
