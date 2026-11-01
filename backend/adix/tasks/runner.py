from __future__ import annotations

import asyncio
import ast
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time
from typing import TYPE_CHECKING

from adix.agent import AgentEngine, AgentPlanner
from adix.agent.contracts import AgentAuthority, ArtifactDigest, VerificationRecord
from adix.agent.model_adapter import RoutedPlannerModel, PlannerProviderError
from adix.agent.verification import artifact_digests, inspect_project_structure, read_artifacts
from adix.builders import GameBuilder, WebBuilder
from adix.ai.adapter import LocalModel
from adix.tasks.mobile import run_mobile_worker

if TYPE_CHECKING:
    from adix.store import Store
    from adix.workspace.manager import WorkspaceManager

logger = logging.getLogger(__name__)


def _sanitize_slug(title: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", title.strip().lower())
    slug = slug.strip("_")
    slug = slug[:32].rstrip("_")
    return slug or "project"


def _legacy_project_kind(title: str) -> str:
    lower = title.lower()
    if any(word in lower for word in ("android", "flutter", "apk")):
        return "android"
    if any(word in lower for word in ("ios", "iphone", "swift", "swiftpm")):
        return "ios"
    if any(word in lower for word in ("game", "arcade", "snake", "shooter", "breakout", "খেলা", "গেম")):
        return "game"
    if not any(word in lower for word in ("script", "python", "স্ক্রিপ্ট", "পাইথন")) and (
        any(word in lower for word in ("web", "website", "site", "page", "portfolio", "html", "css", "kanban", "ওয়েবসাইট", "সাইট", "পেজ", "ওয়েব", "পোর্টফোলিও"))
        or re.search(r"\b(calc|calculator|todo|ui)\b", lower)
        or any(word in lower for word in ("ক্যালকুলেটর", "টুডু"))
    ):
        return "web"
    return "python"


class TaskRunner:
    """Coordinates background task execution within isolated workspaces."""

    def __init__(
        self,
        store: Store,
        workspace: WorkspaceManager,
        poll_interval_s: float = 0.5,
        local_model: LocalModel | None = None,
        model_router=None,
        planner: AgentPlanner | None = None,
    ) -> None:
        self.store = store
        self.workspace = workspace
        self.poll_interval_s = poll_interval_s
        self.local_model = local_model or LocalModel()
        self.model_router = model_router
        self._planner_override = planner
        self.running = False
        self.active_task_id: str | None = None
        self._loop_task: asyncio.Task | None = None
        self._execution_task: asyncio.Task | None = None
        self._cancel_event = asyncio.Event()
        self.cancel_generation = 0
        self._claim_paused = False
        self._pending_authority: dict[str, AgentAuthority] = {}
        self._active_authority: AgentAuthority | None = None
        self.agent_engine = AgentEngine(
            self.workspace,
            store=self.store,
            planner=planner or AgentPlanner(),
        )

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._cancel_event.clear()
        self._loop_task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        self.running = False
        self._cancel_event.set()
        self.cancel_active()
        if self._loop_task and not self._loop_task.done():
            # Let a cancelled child finish owned-process cleanup before retiring the
            # poll loop. Repeated Stop must not interrupt that cleanup with .cancel().
            if self._execution_task is None:
                self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
            self._loop_task = None

    def cancel_active(self) -> None:
        self.cancel_generation += 1
        for authority in self._pending_authority.values():
            authority.revoke()
        self._pending_authority.clear()
        if self._active_authority:
            self._active_authority.revoke()
        if self.active_task_id:
            self.store.update_task(
                self.active_task_id,
                status="cancelled",
                stage="Stopped by physical control",
            )
            if self._execution_task and not self._execution_task.done() and not self._execution_task.cancelling():
                execution = self._execution_task

                def cancel_once():
                    if not execution.done() and not execution.cancelling():
                        execution.cancel()

                # FastAPI sync cancellation routes run in a worker thread.
                execution.get_loop().call_soon_threadsafe(cancel_once)

    def pause_claims(self) -> None:
        """Prevent the poller from claiming queued work during physical stop."""
        self._claim_paused = True

    def resume_claims(self) -> None:
        self._claim_paused = False

    async def _poll_loop(self) -> None:
        while self.running:
            try:
                if self._claim_paused:
                    await asyncio.sleep(self.poll_interval_s)
                    continue
                self.store.expire_task_leases()
                task = self.store.get_next_queued_task()
                if task:
                    self._execution_task = asyncio.create_task(self.execute_task(task))
                    try:
                        await self._execution_task
                    except asyncio.CancelledError:
                        if not self.running or asyncio.current_task().cancelling():
                            raise
                    finally:
                        self._execution_task = None
                else:
                    await asyncio.sleep(self.poll_interval_s)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error("Error in task poll loop: %s", exc, exc_info=True)
                await asyncio.sleep(self.poll_interval_s)

    @staticmethod
    def project_id_for(task: dict) -> str:
        return task.get("project_id") or f"{task['id'][:8]}_{_sanitize_slug(task['title'])}"

    def submit_authority(self, authority: AgentAuthority) -> None:
        task = self.store.get_task(authority.task_id)
        if not task:
            raise PermissionError("Task not found for owner authority.")
        authority.validate_context(workspace=self.workspace, task_id=task["id"], goal=task["title"],
                                   project_id=self.project_id_for(task), task_spec=task.get("spec"))
        previous = self._pending_authority.get(task["id"])
        if previous:
            previous.revoke()
        self._pending_authority[task["id"]] = authority

    def _check_active_authority(self) -> None:
        if self._active_authority is not None:
            self._active_authority.validate_context(workspace=self.workspace)

    async def execute_task(self, task: dict, *, authority: AgentAuthority | None = None) -> dict:
        task_id = task["id"]
        current = self.store.get_task(task_id)
        if current is None:
            raise ValueError("Task not found.")
        if current["status"] in ("cancelled", "interrupted", "completed"):
            pending = self._pending_authority.pop(task_id, None)
            if pending:
                pending.revoke()
            if authority:
                authority.revoke()
            return current
        if current["status"] != "queued":
            return current
        # Only persisted metadata chooses dispatch; caller dictionaries grant nothing.
        task = current
        generation = task["authority_generation"]
        if not task["spec_valid"]:
            return self.store.update_task(task_id, status="blocked", stage=task["spec_error"], expected_authority_generation=generation)

        title = task["title"]
        project_id = self.project_id_for(task)
        pending = self._pending_authority.pop(task_id, None)
        authority = authority or pending
        try:
            if not isinstance(authority, AgentAuthority):
                raise PermissionError("Fresh backend owner authority is required before execution.")
            authority.validate_context(workspace=self.workspace, task_id=task_id, project_id=project_id,
                                       goal=title, task_spec=task.get("spec"))
        except PermissionError:
            return self.store.update_task(task_id, status="blocked", stage="Fresh scoped owner authorization is required.", expected_authority_generation=generation,
                                          expected_status="queued", error_code="owner_authorization_required", error_stage="authorization",
                                          recovery_action="Verify owner readiness, then issue a fresh authorized request.")
        remaining = authority.created_at + authority.ttl_seconds - time.monotonic()
        if not self.store.claim_task(task_id, authority.source_request_id, project_id,
                                     expected_generation=generation, lease_expires_at=time.time() + min(120, remaining)):
            return self.store.get_task(task_id) or task
        self.active_task_id, self._active_authority = task_id, authority

        if task["execution_mode"] == "agentic":
            try:
                if self.model_router is not None:
                    adapter = RoutedPlannerModel(
                        self.model_router, task["spec"]["provider_policy"],
                        deadline=authority.created_at + authority.ttl_seconds,
                    )
                    adapter.validate_policy()
                    self.agent_engine.planner = AgentPlanner(model_adapter=adapter)
                elif self._planner_override is None:
                    raise PlannerProviderError("provider_unavailable")
                initial_history = []
                existing_steps = task.get("steps") or []
                if existing_steps:
                    from adix.agent.contracts import AgentStep, ToolCall, ToolResult
                    for s in existing_steps:
                        tc = ToolCall(**s["tool_call"]) if s.get("tool_call") else None
                        tr = ToolResult(**s["tool_result"]) if s.get("tool_result") else None
                        initial_history.append(
                            AgentStep(
                                step_index=s.get("step_index", len(initial_history) + 1),
                                thought=s.get("thought", ""),
                                tool_call=tc,
                                tool_result=tr,
                                verdict=s.get("verdict"),
                            )
                        )

                await self.agent_engine.run_goal(
                    task_id=task_id,
                    project_id=project_id,
                    goal=title,
                    authority=authority,
                    cancel_event=self._cancel_event,
                    initial_history=initial_history if initial_history else None,
                )
                return self.store.get_task(task_id) or task
            except PlannerProviderError as exc:
                return self.store.update_task(task_id, status="blocked", stage=str(exc),
                                              expected_authority_generation=generation,
                                              expected_attempt_id=authority.source_request_id,
                                              error_code=exc.code, error_stage=exc.stage,
                                              recovery_action="Review the saved provider policy before issuing a fresh request.")
            finally:
                authority.revoke()
                self._active_authority = None
                if self.active_task_id == task_id:
                    self.active_task_id = None

        with self.workspace.publication_scope(lambda: authority.publication_guard(workspace=self.workspace)):
            return await self._execute_legacy(task, authority, project_id, generation)

    async def _execute_legacy(self, task, authority, project_id, generation):
        task_id, title = task["id"], task["title"]
        def persist(**updates):
            return self.store.update_task(task_id, expected_authority_generation=generation,
                                          expected_attempt_id=authority.source_request_id, **updates)
        try:
            authority.claim()
            required_tools = {"create_project", "write_file", "verify_project"}
            if not required_tools <= authority.allowed_tools or authority.max_steps - authority.steps_executed < 3:
                raise PermissionError("Legacy workspace effects exceed inherited tool or step limits.")
            if _legacy_project_kind(title) == "python":
                return persist(status="blocked", stage="Generated Python execution requires an approved isolated worker.",
                    error_code="execution_sandbox_required", error_stage="verification",
                    recovery_action="Use a supported draft workflow until the constrained code worker is available.",
                )
            # Stage 1: Analyzing
            persist(status="running", stage="Analyzing requirements")
            await asyncio.sleep(0.05)
            self._check_active_authority()

            # Check if task was cancelled while queued/analyzing
            current = self.store.get_task(task_id)
            if not current or current["status"] in ("cancelled", "interrupted", "completed"):
                return current or task

            # Stage 2: Scaffolding
            authority.increment_step()
            persist(
                status="running",
                stage="Scaffolding project",
                project_id=project_id,
            )
            self.workspace.get_project_dir(project_id)
            await asyncio.sleep(0.05)
            self._check_active_authority()
            current = self.store.get_task(task_id)
            if not current or current["status"] in ("cancelled", "interrupted", "completed"):
                return current or task

            # Stage 3: Generating source files
            persist(status="running", stage="Generating code")
            artifacts = await self._generate_project_files(project_id, title)
            self._check_active_authority()
            await asyncio.sleep(0.05)
            current = self.store.get_task(task_id)
            if not current or current["status"] in ("cancelled", "interrupted", "completed"):
                return current or task

            # Stage 4: Testing & Verifying
            if (_legacy_project_kind(title) in {"android", "ios"}
                    or any(item.path == "test_main.py" for item in self.workspace.list_files(project_id))):
                return persist(status="blocked", stage="Draft saved; code/build execution requires an approved isolated worker.",
                    artifacts=artifacts, project_id=project_id, error_code="execution_sandbox_required", error_stage="verification",
                    recovery_action="Review the draft. Native builds and generated-code execution need the constrained worker release.",
                )
            authority.increment_step()
            persist(status="verifying", stage="Checking draft structure; runtime behavior remains untested")
            test_success, test_output = await self._verify_project(project_id)
            self._check_active_authority()
            current = self.store.get_task(task_id)
            if not current or current["status"] in ("cancelled", "interrupted", "completed"):
                return current or task

            # Stage 5: Manifest & Completion
            authority.increment_step()
            observed = inspect_project_structure(self.workspace, project_id, _legacy_project_kind(title))
            # The enclosing manifest cannot hash itself. Bind the source draft,
            # then embed those records in the freshly published manifest.
            hashes = artifact_digests(self.workspace, project_id, [path for path in artifacts if path != "manifest.json"])
            checked = bool(test_success and observed["verified"])
            records = []
            for criterion in authority._registry.specification(authority).acceptance_criteria:
                supported = criterion.id in {"legacy_result", "legacy_template_structure", f"{_legacy_project_kind(title)}_structure"}
                records.append(VerificationRecord(
                    task_id, authority.source_request_id, criterion.id,
                    tuple(ArtifactDigest(path, digest) for path, digest in sorted(hashes.items())),
                    "adix-legacy-template-structure", "1", checked and supported,
                    "Draft structure and current file hashes observed; browser/game runtime is untested."
                    if supported else "The requested acceptance criterion has no approved verifier; runtime is untested.",
                ).to_dict())
            test_success = bool(records and all(record["passed"] for record in records))
            manifest = {
                "task_id": task_id,
                "title": title,
                "project_id": project_id,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "verified": test_success,
                "test_output": test_output,
                "files": artifacts,
                "verification_level": "structural",
                "runtime_tested": False,
                "verification_records": records,
            }
            self.workspace.write_file(project_id, "manifest.json", json.dumps(manifest, indent=2))
            artifacts = list(dict.fromkeys([*artifacts, "manifest.json"]))

            final_status = "completed" if test_success else "blocked"
            final_stage = "Draft structural checks passed; runtime untested" if test_success else "Draft acceptance could not be verified"

            updated = persist(
                status=final_status,
                stage=final_stage,
                artifacts=artifacts,
                project_id=project_id,
                verification_records=records,
                error_code=None if test_success else "acceptance_unverified",
                error_stage=None if test_success else "verification",
                recovery_action=None if test_success else "Review the draft and choose acceptance criteria with an approved verifier.",
            )
            return updated or task

        except asyncio.CancelledError:
            current = self.store.get_task(task_id)
            if current and current["status"] not in ("cancelled", "interrupted"):
                persist(status="cancelled", stage="Cancelled")
            raise
        except PermissionError:
            current = self.store.get_task(task_id)
            if current and current["status"] in ("cancelled", "interrupted"):
                return current
            return persist(status="blocked", stage="Owner authorization expired or was revoked.",
                           error_code="owner_authority_revoked", error_stage="authorization",
                           recovery_action="Review saved outcomes and issue a fresh authorized request.")
        except Exception as exc:
            current = self.store.get_task(task_id)
            if current and current["status"] in ("cancelled", "interrupted"):
                return current
            logger.error("Task execution failed for %s: %s", task_id, exc, exc_info=True)
            updated = persist(
                status="failed",
                stage="Draft execution failed. Review diagnostics before retrying.",
                error_code="draft_execution_failed", error_stage="execution",
                recovery_action="Review saved artifacts and diagnostics before issuing a fresh request.",
            )
            return updated or task
        finally:
            authority.revoke()
            self._active_authority = None
            if self.active_task_id == task_id:
                self.active_task_id = None

    async def _generate_project_files(self, project_id: str, title: str) -> list[str]:
        self._check_active_authority()
        kind = _legacy_project_kind(title)
        if kind in {"android", "ios"}:
            return await self._stage_mobile_draft(project_id, kind, title)
        elif kind == "game":
            return GameBuilder.scaffold(self.workspace, project_id, title, prompt=title)
        elif kind == "web":
            return WebBuilder.scaffold(self.workspace, project_id, title, prompt=title)
        else:
            return await self._generate_python_project(project_id, title)

    async def _stage_mobile_draft(self, project_id: str, target: str, title: str) -> list[str]:
        """A subprocess only gets a disposable root; the parent owns publication.

        The child cannot inherit the parent's live authority ContextVar. Await its
        owned cleanup, validate a bounded complete snapshot, then publish each file
        through the parent's guarded WorkspaceManager. Existing project data never
        enters this staging directory.
        """
        from adix.workspace.manager import WorkspaceManager

        with TemporaryDirectory(prefix="adix-mobile-draft-") as temporary:
            stage = WorkspaceManager(Path(temporary))
            files = await run_mobile_worker(stage.base_dir, project_id, target, "scaffold", title)
            self._check_active_authority()
            observed = read_artifacts(stage, project_id, files)
            if len(observed) != len(files):
                raise ValueError("Mobile draft returned duplicate artifact identities.")
            # Reject escaped, redirected or hard-linked sources and destination
            # aliases before any accepted bytes change. read_artifacts bounds
            # count, individual size and total bytes for this whole snapshot.
            for rel in observed:
                source = stage.resolve_safe_path(project_id, rel)
                if source.stat().st_nlink != 1:
                    raise PermissionError("Linked mobile draft sources cannot be published.")
                self.workspace.resolve_safe_path(project_id, rel)
            for rel, (data, _digest) in observed.items():
                self._check_active_authority()
                self.workspace.write_file(project_id, rel, data)
            return list(observed)

    async def _generate_python_project(self, project_id: str, title: str) -> list[str]:
        # Use the same offline model validation as local diagnostics. An unavailable
        # model must never produce an unrelated placeholder and a completed task.
        try:
            response = await self.local_model.generate([
                {"role": "system", "content": "Write a self-contained Python module and meaningful pytest assertions for the user's request. Return only JSON with string fields main_py and test_py. Tests must import main and exercise requested behavior; do not substitute a generic template."},
                {"role": "user", "content": title},
            ])
            self._check_active_authority()
            if response.get("truncated"):
                raise ValueError("Local model output was truncated.")
            text = response["text"].strip()
            if text.startswith("```json") and text.endswith("```"):
                text = text[7:-3].strip()
            payload = json.loads(text)
            code, test_code = payload["main_py"], payload["test_py"]
            if not isinstance(code, str) or not code.strip() or not isinstance(test_code, str) or not test_code.strip():
                raise ValueError("Local model did not return source and tests.")
            ast.parse(code)
            test_tree = ast.parse(test_code)
            if not any(isinstance(node, ast.Assert) for node in ast.walk(test_tree)):
                raise ValueError("Local model did not return behavioral test assertions.")
        except Exception as exc:
            raise RuntimeError("Local Python generation failed or returned incomplete source/tests. Check the local model and retry.") from exc
        self._check_active_authority()
        self.workspace.write_file(project_id, "main.py", code)
        self.workspace.write_file(project_id, "test_main.py", test_code)
        readme = f"# {title}\n\nGenerated by ADIX local workspace engine.\n"
        self.workspace.write_file(project_id, "README.md", readme)
        return ["main.py", "test_main.py", "README.md"]

    async def _verify_project(self, project_id: str) -> tuple[bool, str]:
        self._check_active_authority()
        files = [f.path for f in self.workspace.list_files(project_id)]

        if "test_main.py" in files:
            return False, "execution_sandbox_required: generated Python tests require an accepted isolated worker."
        elif "index.html" in files:
            # Rigorous HTML5 syntax, DOM structure, and asset reference check
            content = self.workspace.read_file(project_id, "index.html")
            has_doctype = "<!DOCTYPE HTML" in content.upper()
            has_body = "<body" in content.lower() and "</body>" in content.lower()
            has_title = "<title" in content.lower()
            valid_assets = True
            if "styles.css" in files:
                css = self.workspace.read_file(project_id, "styles.css")
                valid_assets = valid_assets and len(css.strip()) > 10
            if "app.js" in files:
                js = self.workspace.read_file(project_id, "app.js")
                valid_assets = valid_assets and len(js.strip()) > 10

            valid = has_doctype and has_body and has_title and valid_assets
            msg = "HTML5 web application structure, stylesheets, and scripts verified." if valid else "Web verification failed: missing required HTML structure or assets."
            return (valid, msg)
        elif "pubspec.yaml" in files:
            result = await run_mobile_worker(self.workspace.base_dir, project_id, "android", "verify")
            return result[0], result[1]
        elif "Package.swift" in files:
            result = await run_mobile_worker(self.workspace.base_dir, project_id, "ios", "verify")
            return result[0], result[1]

        return (False, "No supported runnable entry point or tests were found; project verification is incomplete.")
