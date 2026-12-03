from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid


@dataclass(frozen=True)
class ExecutionResult:
    stdout: str
    stderr: str
    exit_code: int
    timed_out: bool = False


@dataclass(frozen=True)
class FileInfo:
    path: str
    size_bytes: int
    modified_at: str


_VALID_PROJECT_ID_RE = re.compile(r"^[a-zA-Z0-9_\-]+$")


class WorkspaceManager:
    """Manages isolated project workspaces under a bounded root directory.

    Strictly intercepts and rejects any path traversal attempts escaping
    the project directory.
    """

    def __init__(self, base_dir: Path | None = None) -> None:
        if base_dir is None:
            from ..ai.config import data_root
            base_dir = data_root() / "workspace"
        self.base_dir = base_dir.resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._publication_guard = ContextVar(f"workspace-publication-{id(self)}", default=None)

    @contextmanager
    def publication_scope(self, guard_factory):
        """Bind all nested workspace effects to one live execution capability."""
        token = self._publication_guard.set(guard_factory)
        try:
            yield
        finally:
            self._publication_guard.reset(token)

    def _publication(self):
        guard = self._publication_guard.get()
        return guard() if guard is not None else nullcontext()

    def _validate_project_id(self, project_id: str) -> None:
        if not project_id or not _VALID_PROJECT_ID_RE.match(project_id):
            raise ValueError(
                f"Invalid project_id '{project_id}'. Must be alphanumeric with '-' or '_'."
            )

    def get_project_dir(self, project_id: str) -> Path:
        self._validate_project_id(project_id)
        project_dir = (self.base_dir / project_id).resolve()
        if project_dir != self.base_dir / project_id or project_dir.parent != self.base_dir:
            raise PermissionError("Project aliases cannot redirect the workspace identity.")
        with self._publication():
            project_dir.mkdir(parents=True, exist_ok=True)
        return project_dir

    def resolve_safe_path(self, project_id: str, rel_path: str) -> Path:
        project_dir = self.get_project_dir(project_id)
        # Prevent absolute paths or path traversal tricks
        target_path = (project_dir / rel_path).resolve()
        try:
            target_path.relative_to(project_dir)
        except ValueError as exc:
            raise PermissionError(
                f"Path traversal detected: '{rel_path}' is outside workspace '{project_id}'."
            ) from exc
        if target_path != project_dir / rel_path:
            raise PermissionError("Path traversal or aliases cannot redirect a workspace artifact.")
        return target_path

    def write_file(self, project_id: str, rel_path: str, content: str | bytes) -> Path:
        safe_path = self.resolve_safe_path(project_id, rel_path)
        with self._publication():
            safe_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = safe_path.with_name(f".{safe_path.name}.adix-write-{uuid.uuid4().hex}.pending")
        try:
            options = {"encoding": "utf-8", "newline": "\n"} if isinstance(content, str) else {}
            with temporary.open("x" if isinstance(content, str) else "xb", **options) as writer:
                writer.write(content)
                writer.flush()
                os.fsync(writer.fileno())
            # Staging may take time. Revocation must win before replacement, and
            # a concurrent Stop cannot return while this publication is in flight.
            with self._publication():
                if self.resolve_safe_path(project_id, rel_path) != safe_path:
                    raise PermissionError("Workspace destination changed during publication.")
                temporary.replace(safe_path)
        finally:
            temporary.unlink(missing_ok=True)
        return safe_path

    def read_file(self, project_id: str, rel_path: str, max_bytes: int = 1_000_000) -> str:
        if type(max_bytes) is not int or not 0 <= max_bytes <= 1_000_000:
            raise ValueError("Artifact read allowance must be a bounded nonnegative integer.")
        safe_path = self.resolve_safe_path(project_id, rel_path)
        if not safe_path.exists():
            raise FileNotFoundError(f"File not found: '{rel_path}' in workspace '{project_id}'.")
        if not safe_path.is_file():
            raise IsADirectoryError(f"Target is a directory, not a file: '{rel_path}'.")
        with safe_path.open("rb") as reader:
            raw = reader.read(max_bytes)
        return raw.decode("utf-8", errors="replace")

    def list_files(self, project_id: str) -> list[FileInfo]:
        project_dir = self.get_project_dir(project_id)
        results: list[FileInfo] = []
        for root, _, files in os.walk(project_dir):
            for file in sorted(files):
                if file.startswith(".") and ".adix-write-" in file and file.endswith(".pending"):
                    continue
                file_path = Path(root) / file
                rel_posix = file_path.relative_to(project_dir).as_posix()
                try:
                    stat = file_path.stat()
                    mod_iso = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
                    results.append(
                        FileInfo(
                            path=rel_posix,
                            size_bytes=stat.st_size,
                            modified_at=mod_iso,
                        )
                    )
                except OSError:
                    continue
        return results

    def delete_file(self, project_id: str, rel_path: str) -> bool:
        with self._publication():
            safe_path = self.resolve_safe_path(project_id, rel_path)
            if safe_path.exists() and safe_path.is_file():
                safe_path.unlink()
                return True
        return False

    def execute_command(
        self,
        project_id: str,
        command: list[str],
        timeout_s: float = 30.0,
        env: dict[str, str] | None = None,
    ) -> ExecutionResult:
        project_dir = self.get_project_dir(project_id)
        run_env = os.environ.copy()
        if env:
            run_env.update(env)

        proc = None
        try:
            proc = subprocess.Popen(
                command,
                cwd=str(project_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=run_env,
            )
            stdout, stderr = proc.communicate(timeout=timeout_s)
            return ExecutionResult(
                stdout=stdout,
                stderr=stderr,
                exit_code=proc.returncode,
                timed_out=False,
            )
        except subprocess.TimeoutExpired:
            if proc:
                self._terminate_process_tree(proc)
                stdout, stderr = proc.communicate()
                return ExecutionResult(
                    stdout=stdout or "",
                    stderr=stderr or "Process timed out.",
                    exit_code=-1,
                    timed_out=True,
                )
            return ExecutionResult(
                stdout="",
                stderr="Process timed out.",
                exit_code=-1,
                timed_out=True,
            )
        except Exception as exc:
            if proc:
                self._terminate_process_tree(proc)
            return ExecutionResult(
                stdout="",
                stderr=str(exc),
                exit_code=-1,
                timed_out=False,
            )

    @staticmethod
    def _terminate_process_tree(proc: subprocess.Popen) -> None:
        try:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    capture_output=True,
                    check=False,
                )
            else:
                proc.terminate()
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
