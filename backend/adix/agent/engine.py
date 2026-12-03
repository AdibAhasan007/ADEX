"""Agentic execution engine managing bounded planning/observation loops."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
import time
from typing import TYPE_CHECKING, Any

from .contracts import (
    AgentAuthority,
    AgentExecutionReport,
    AgentStep,
    ToolDecision, FinishDecision, BlockDecision,
)
from .planner import AgentPlanner
from .model_adapter import PlannerProviderError
from .tools import ToolGateway, gateway_attestation
from .verification import CompletionVerifier

if TYPE_CHECKING:
    from adix.store import Store
    from adix.workspace.manager import WorkspaceManager

logger = logging.getLogger("adix.agent.engine")


def serialize_agent_steps(steps: list[AgentStep]) -> list[dict[str, Any]]:
    """Convert dataclass AgentStep instances into JSON-serializable dictionaries."""
    serialized = []
    for s in steps:
        serialized.append({
            "step_index": s.step_index,
            "thought": s.thought,
            "tool_call": {
                "call_id": s.tool_call.call_id,
                "tool_name": s.tool_call.tool_name,
                "arguments": s.tool_call.arguments,
            } if s.tool_call else None,
            "tool_result": {
                "call_id": s.tool_result.call_id,
                "tool_name": s.tool_result.tool_name,
                "success": s.tool_result.success,
                "output": s.tool_result.output,
                "error": s.tool_result.error,
            } if s.tool_result else None,
            "verdict": s.verdict,
        })
    return serialized


class AgentEngine:
    """Bounded, observable agent execution engine."""

    def __init__(
        self,
        workspace_manager: WorkspaceManager,
        store: Store | None = None,
        planner: AgentPlanner | None = None,
        gateway: ToolGateway | None = None,
    ) -> None:
        self.workspace = workspace_manager
        self.store = store
        self.gateway = gateway or ToolGateway(workspace_manager, store=store)
        self.planner = planner or AgentPlanner()

    async def run_goal(
        self, task_id: str, project_id: str, goal: str, *,
        authority: AgentAuthority | None = None, allowed_tools: set[str] | None = None,
        max_steps: int = 12, max_repairs: int = 2, cancel_event: asyncio.Event | None = None,
        initial_history: list[AgentStep] | None = None,
    ) -> AgentExecutionReport:
        claimed_here = False
        try:
            if not isinstance(authority, AgentAuthority):
                raise PermissionError("Fresh backend owner authority is required.")
            authority.validate_context(workspace=self.workspace, task_id=task_id, project_id=project_id, goal=goal)
            if allowed_tools is not None and not allowed_tools <= authority.allowed_tools:
                raise PermissionError("Requested tools exceed inherited authority.")
            authority.claim()
            claimed_here = True
            if self.store:
                current = self.store.get_task(task_id)
                if current and current["status"] == "queued":
                    remaining = authority.created_at + authority.ttl_seconds - time.monotonic()
                    if not self.store.claim_task(task_id, authority.source_request_id, project_id,
                                                expected_generation=authority.task_generation,
                                                lease_expires_at=time.time() + min(120, remaining)):
                        raise PermissionError("Task was already claimed.")
                elif not current or current["status"] != "running" or current.get("attempt_id") != authority.source_request_id:
                    raise PermissionError("Task does not belong to this execution attempt.")
        except PermissionError as exc:
            if claimed_here:
                authority.revoke()
            return AgentExecutionReport(task_id, project_id, goal, "blocked", error=str(exc))
        try:
            return await self._run_goal(
                task_id, project_id, goal, authority=authority,
                allowed_tools=set(authority.allowed_tools) if allowed_tools is None else allowed_tools,
                max_steps=min(max_steps, authority.max_steps), max_repairs=max_repairs,
                cancel_event=cancel_event, initial_history=initial_history,
            )
        finally:
            authority.revoke()

    async def _run_goal(
        self, task_id: str, project_id: str, goal: str, *, authority: AgentAuthority,
        allowed_tools: set[str] | None = None, max_steps: int = 12, max_repairs: int = 2,
        cancel_event: asyncio.Event | None = None, initial_history: list[AgentStep] | None = None,
    ) -> AgentExecutionReport:
        schemas = self.gateway.get_schemas(allowed_tools)
        history = list(initial_history or [])
        fresh_history = []
        evidence, records = [], []
        repairs = 0
        status, error, code, stage = "running", None, None, None
        specification = authority._registry.specification(authority)
        validator = getattr(getattr(self.planner, "model_adapter", None), "validate_policy", None)

        def check_context():
            if cancel_event and cancel_event.is_set():
                raise asyncio.CancelledError
            authority.validate_context(workspace=self.workspace, task_id=task_id, project_id=project_id, goal=goal)
            if validator:
                validator()

        def update_stage(label, steps=None):
            self._update_task_stage(task_id, label, project_id=project_id, steps=steps,
                                    authority_generation=authority.task_generation,
                                    attempt_id=authority.source_request_id)

        try:
            check_context()
            update_stage("Planning agentic goal", history)
            while True:
                check_context()
                if authority.steps_executed >= max_steps:
                    status, error, code, stage = "blocked", f"Task exceeded maximum permitted step limit ({max_steps} steps).", "step_limit", "execution"
                    break
                index = len(history) + 1
                try:
                    decision = await self.planner.plan_next_step(goal=goal, schemas=schemas, history=history, step_index=index)
                except PlannerProviderError:
                    raise
                except Exception:
                    repairs += 1
                    if repairs > max_repairs:
                        status, error, code, stage = "failed", "Planner failed repeatedly: invalid structured decision.", "planner_invalid_output", "planner"
                        break
                    await asyncio.sleep(0)
                    continue
                check_context()
                if isinstance(decision, BlockDecision):
                    status, error, code, stage = "blocked", decision.reason, "planner_blocked", "planner"
                    history.append(AgentStep(index, decision.thought, verdict=decision.reason))
                    break
                if isinstance(decision, FinishDecision):
                    update_stage("Verifying acceptance criteria", history)
                    records = CompletionVerifier().verify(
                        specification, fresh_history, evidence, task_id=task_id,
                        attempt_id=authority.source_request_id, project_id=project_id, workspace=self.workspace,
                    )
                    check_context()
                    history.append(AgentStep(index, decision.thought, verdict=decision.summary))
                    if records and all(record.passed for record in records):
                        status = "completed"
                    else:
                        status, code, stage = "blocked", "acceptance_unverified", "verification"
                        error = "Required acceptance criteria are unavailable or failed; review observed evidence."
                    break
                if not isinstance(decision, ToolDecision):
                    status, error, code, stage = "blocked", "Planner returned an unsupported decision.", "planner_invalid_output", "planner"
                    break
                update_stage(f"Step {index}: {decision.call.tool_name}")
                result = await self.gateway.dispatch(decision.call, authority)
                check_context()
                step = AgentStep(index, decision.thought, decision.call, result)
                history.append(step)
                fresh_history.append(step)
                attestation = gateway_attestation(result, decision.call)
                if attestation and attestation.task_id == task_id and attestation.project_id == project_id and attestation.attempt_id == authority.source_request_id:
                    evidence.extend(path for path, _digest in attestation.artifact_digests)
                update_stage(f"Observed step {index}: {decision.call.tool_name}", history)
                if result.success:
                    repairs = 0
                else:
                    repairs += 1
                    if repairs > max_repairs:
                        status, code, stage = "blocked", "tool_failed", "tool"
                        error = f"Tool '{decision.call.tool_name}' failed after {max_repairs} repair attempts."
                        break
        except asyncio.CancelledError:
            status, error, code, stage = "cancelled", "Task cancelled by physical control or user request.", "cancelled", "execution"
            if asyncio.current_task().cancelling():
                raise
        except PlannerProviderError as exc:
            status, error, code, stage = "blocked", str(exc), exc.code, exc.stage
        except PermissionError:
            status, error, code, stage = "blocked", "Scoped owner authority expired or was revoked.", "owner_authority_revoked", "authorization"
        except Exception:
            status, error, code, stage = "failed", "The bounded execution could not finish. Review saved outcomes before retrying.", "execution_failed", "execution"

        report = AgentExecutionReport(task_id, project_id, goal, status, steps=history,
            evidence=list(dict.fromkeys(evidence)), error=error, verification_records=records,
            error_code=code, error_stage=stage, finished_at=datetime.now(timezone.utc).isoformat())
        if self.store:
            current = self.store.get_task(task_id)
            if current and current["status"] in {"cancelled", "interrupted"}:
                report.status = current["status"]
                report.error_code, report.error_stage = current.get("error_code"), current.get("error_stage")
                return report
            label = "Acceptance checks passed (structural scope)" if status == "completed" else f"Stopped: {status}. {error or ''}".strip()
            saved = self.store.update_task(task_id, status=status, stage=label, artifacts=report.evidence,
                project_id=project_id, steps=serialize_agent_steps(history),
                expected_authority_generation=authority.task_generation, expected_attempt_id=authority.source_request_id,
                verification_records=[record.to_dict() for record in records], error_code=code,
                error_stage=stage, recovery_action="Review saved outcomes and obtain fresh scoped authorization before retrying." if status in {"blocked", "failed"} else None)
            if saved and saved["status"] in {"cancelled", "interrupted"}:
                # The SQL lease/generation guard is authoritative, including a
                # Stop or expiry racing this final commit after the read above.
                report.status = saved["status"]
                report.error, report.error_code, report.error_stage = saved["stage"], saved.get("error_code"), saved.get("error_stage")
            elif report.status == "completed" and (not saved or saved["status"] != "completed"
                    or saved.get("attempt_id") != authority.source_request_id
                    or saved["authority_generation"] != authority.task_generation + 1):
                report.status, report.error_code, report.error_stage = "blocked", "execution_context_changed", "execution"
                report.error = "The saved execution changed before completion could commit. Review the current task."
        return report

    def _update_task_stage(
        self,
        task_id: str,
        stage: str,
        project_id: str | None = None,
        steps: list[AgentStep] | None = None,
        authority_generation: int | None = None,
        attempt_id: str | None = None,
    ) -> None:
        if self.store:
            try:
                serialized = serialize_agent_steps(steps) if steps else None
                self.store.update_task(
                    task_id,
                    status="verifying" if stage == "Verifying acceptance criteria" else "running",
                    stage=stage,
                    project_id=project_id,
                    steps=serialized,
                    expected_authority_generation=authority_generation,
                    expected_attempt_id=attempt_id,
                )
            except Exception:
                pass
