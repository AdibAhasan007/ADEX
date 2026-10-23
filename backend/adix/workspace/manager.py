from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import sys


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
            local_app_data = os.environ.get("LOCALAPPDATA")
            if local_app_data:
                base_dir = Path(local_app_data) / "ADIX" / "workspace"
            else:
                base_dir = Path.home() / "AppData" / "Local" / "ADIX" / "workspace"
        self.base_dir = base_dir.resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _validate_project_id(self, project_id: str) -> None:
        if not project_id or not _VALID_PROJECT_ID_RE.match(project_id):
            raise ValueError(
                f"Invalid project_id '{project_id}'. Must be alphanumeric with '-' or '_'."
            )

    def get_project_dir(self, project_id: str) -> Path:
        self._validate_project_id(project_id)
        project_dir = (self.base_dir / project_id).resolve()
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
        return target_path

    def write_file(self, project_id: str, rel_path: str, content: str | bytes) -> Path:
        safe_path = self.resolve_safe_path(project_id, rel_path)
        safe_path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, str):
            safe_path.write_text(content, encoding="utf-8", newline="\n")
        else:
            safe_path.write_bytes(content)
        return safe_path

    def read_file(self, project_id: str, rel_path: str, max_bytes: int = 1_000_000) -> str:
        safe_path = self.resolve_safe_path(project_id, rel_path)
        if not safe_path.exists():
            raise FileNotFoundError(f"File not found: '{rel_path}' in workspace '{project_id}'.")
        if not safe_path.is_file():
            raise IsADirectoryError(f"Target is a directory, not a file: '{rel_path}'.")
        raw = safe_path.read_bytes()
        if len(raw) > max_bytes:
            raw = raw[:max_bytes]
        return raw.decode("utf-8", errors="replace")

    def list_files(self, project_id: str) -> list[FileInfo]:
        project_dir = self.get_project_dir(project_id)
        results: list[FileInfo] = []
        for root, _, files in os.walk(project_dir):
            for file in sorted(files):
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
