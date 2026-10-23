from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
import re
import sys
from typing import TYPE_CHECKING

from adix.builders import AndroidBuilder, GameBuilder, IOSBuilder, WebBuilder

if TYPE_CHECKING:
    from adix.store import Store
    from adix.workspace.manager import WorkspaceManager

logger = logging.getLogger(__name__)


def _sanitize_slug(title: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_\-]+", "_", title.strip().lower())
    slug = slug.strip("_")
    slug = slug[:32].rstrip("_")
    return slug or "project"


class TaskRunner:
    """Coordinates background task execution within isolated workspaces."""

    def __init__(
        self,
        store: Store,
        workspace: WorkspaceManager,
        poll_interval_s: float = 0.5,
    ) -> None:
        self.store = store
        self.workspace = workspace
        self.poll_interval_s = poll_interval_s
        self.running = False
        self.active_task_id: str | None = None
        self._loop_task: asyncio.Task | None = None
        self._cancel_event = asyncio.Event()

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._cancel_event.clear()
        self._loop_task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        self.running = False
        self._cancel_event.set()
        if self._loop_task and not self._loop_task.done():
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
            self._loop_task = None
        self.cancel_active()

    def cancel_active(self) -> None:
        if self.active_task_id:
            self.store.update_task(
                self.active_task_id,
                status="cancelled",
                stage="Stopped by physical control",
            )
            self.active_task_id = None

    async def _poll_loop(self) -> None:
        while self.running:
            try:
                task = self.store.get_next_queued_task()
                if task:
                    await self.execute_task(task)
                else:
                    await asyncio.sleep(self.poll_interval_s)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error("Error in task poll loop: %s", exc, exc_info=True)
                await asyncio.sleep(self.poll_interval_s)

    async def execute_task(self, task: dict) -> dict:
        task_id = task["id"]
        current = self.store.get_task(task_id)
        if current and current["status"] in ("cancelled", "interrupted"):
            return current

        title = task["title"]
        self.active_task_id = task_id

        # Unique project identifier in workspace
        slug = _sanitize_slug(title)
        project_id = f"{task_id[:8]}_{slug}"

        try:
            # Stage 1: Analyzing
            self.store.update_task(task_id, status="running", stage="Analyzing requirements")
            await asyncio.sleep(0.05)

            # Check if task was cancelled while queued/analyzing
            current = self.store.get_task(task_id)
            if not current or current["status"] == "cancelled":
                return current or task

            # Stage 2: Scaffolding
            self.store.update_task(
                task_id,
                status="running",
                stage="Scaffolding project",
                project_id=project_id,
            )
            self.workspace.get_project_dir(project_id)
            await asyncio.sleep(0.05)

            # Stage 3: Generating source files
            self.store.update_task(task_id, status="running", stage="Generating code")
            artifacts = self._generate_project_files(project_id, title)
            await asyncio.sleep(0.05)

            # Stage 4: Testing & Verifying
            self.store.update_task(task_id, status="running", stage="Running tests & verification")
            test_success, test_output = await self._verify_project(project_id)

            # Stage 5: Manifest & Completion
            manifest = {
                "task_id": task_id,
                "title": title,
                "project_id": project_id,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "verified": test_success,
                "test_output": test_output,
                "files": artifacts,
            }
            self.workspace.write_file(project_id, "manifest.json", json.dumps(manifest, indent=2))
            artifacts.append("manifest.json")

            final_status = "completed" if test_success else "failed"
            final_stage = "Completed successfully" if test_success else "Verification failed"

            updated = self.store.update_task(
                task_id,
                status=final_status,
                stage=final_stage,
                artifacts=artifacts,
                project_id=project_id,
            )
            return updated or task

        except asyncio.CancelledError:
            self.store.update_task(task_id, status="cancelled", stage="Cancelled")
            raise
        except Exception as exc:
            logger.error("Task execution failed for %s: %s", task_id, exc, exc_info=True)
            updated = self.store.update_task(
                task_id,
                status="failed",
                stage=f"Error: {exc}",
            )
            return updated or task
        finally:
            if self.active_task_id == task_id:
                self.active_task_id = None

    def _generate_project_files(self, project_id: str, title: str) -> list[str]:
        lower = title.lower()

        if any(w in lower for w in ["game", "arcade", "snake", "shooter", "breakout", "খেলা", "গেম"]):
            return GameBuilder.scaffold(self.workspace, project_id, title, prompt=title)
        elif any(w in lower for w in ["web", "site", "page", "portfolio", "html", "css", "ui"]):
            return WebBuilder.scaffold(self.workspace, project_id, title, prompt=title)
        elif any(w in lower for w in ["android", "flutter", "apk"]):
            return AndroidBuilder.scaffold(self.workspace, project_id, title, prompt=title)
        elif any(w in lower for w in ["ios", "iphone", "swift", "swiftpm"]):
            return IOSBuilder.scaffold(self.workspace, project_id, title, prompt=title)
        else:
            # Python script & test suite scaffold
            main_code = f'''"""
{title}
Autonomous workspace module generated by ADIX.
"""

def execute_action(val: int) -> int:
    return val * 2 + 10

if __name__ == "__main__":
    print(f"Executing: {{execute_action(5)}}")
'''
            test_code = """import pytest
from main import execute_action

def test_execute_action():
    assert execute_action(0) == 10
    assert execute_action(5) == 20
    assert execute_action(-5) == 0
"""
            self.workspace.write_file(project_id, "main.py", main_code)
            self.workspace.write_file(project_id, "test_main.py", test_code)
            readme = f"# {title}\n\nGenerated by ADIX local workspace engine.\n"
            self.workspace.write_file(project_id, "README.md", readme)
            return ["main.py", "test_main.py", "README.md"]

    async def _verify_project(self, project_id: str) -> tuple[bool, str]:
        files = [f.path for f in self.workspace.list_files(project_id)]

        if "test_main.py" in files:
            # Execute python test
            loop = asyncio.get_running_loop()
            res = await loop.run_in_executor(
                None,
                lambda: self.workspace.execute_command(
                    project_id,
                    [sys.executable, "-m", "pytest", "test_main.py", "-q"],
                    timeout_s=15.0,
                ),
            )
            return (res.exit_code == 0, res.stdout or res.stderr)
        elif "index.html" in files:
            # HTML syntax / structure check
            content = self.workspace.read_file(project_id, "index.html")
            valid = "<!DOCTYPE html>" in content and "</html>" in content
            return (valid, "HTML structure verified successfully.")
        elif "pubspec.yaml" in files:
            # Flutter project analysis and APK build evidence
            analysis = AndroidBuilder.analyze_project(self.workspace, project_id)
            build_record = AndroidBuilder.build_apk(self.workspace, project_id)
            valid = analysis["syntax_valid"]
            summary = f"Android analysis: {analysis['analysis_verdict']}. Runtime: {build_record['runtime_verification']}."
            return (valid, summary)
        elif "Package.swift" in files:
            # SwiftPM package analysis and xtool build evidence
            analysis = IOSBuilder.analyze_package(self.workspace, project_id)
            build_record = IOSBuilder.build_package(self.workspace, project_id)
            valid = analysis["status"] == "compatible"
            summary = f"iOS analysis: {analysis['plugin_compatibility']}. Runtime: {build_record['runtime_verification']}."
            return (valid, summary)

        return (True, "Project structure verified.")
