# Phase 3, Step 2: Task Execution Runner & Scoped Workspace Operations Plan

## Objective
Implement a secure, bounded task execution engine and scoped workspace manager that picks up queued tasks from SQLite, performs code generation and isolated workspace file operations, executes verification commands with timeout protection, records verified artifact evidence, and allows live inspection and cancellation from the frontend Activity view.

---

## Proposed Changes

### 1. Workspace Subsystem
- **Create `backend/adix/workspace/manager.py`**:
  - `WorkspaceManager` managing `%LOCALAPPDATA%/ADIX/workspace/{project_id}`.
  - Path canonicalization with strict `.is_relative_to()` validation.
  - `write_file()`, `read_file()`, `list_files()`, `delete_file()`.
  - `execute_command()`: subprocess execution with stdout/stderr capture, exit code, timeout (`30s`), and Windows process tree kill.
- **Create `backend/tests/test_workspace_manager.py`**:
  - Validates write/read/list in isolated workspace.
  - Validates rejection of traversal attempts (`../secret`, absolute paths `C:\Windows`, symlinks).
  - Validates execution timeout and cancellation.

### 2. Store Extensions
- **Update `backend/adix/store.py`**:
  - Migrate `tasks` schema: add `artifacts_json TEXT`, `updated_at TEXT`.
  - Add methods:
    - `get_task(task_id: str) -> dict | None`
    - `update_task(task_id: str, status: str, stage: str, artifacts: list[str] | None = None) -> dict | None`
    - `get_next_queued_task() -> dict | None`
  - Update `tasks()` query to return artifacts and updated timestamps.

### 3. Task Execution Engine
- **Create `backend/adix/tasks/runner.py`**:
  - `TaskRunner` coordinates task execution in background asyncio loop.
  - State machine: `queued` -> `running` (`Analyzing`, `Scaffolding`, `Generating`, `Testing`) -> `completed` / `failed` / `cancelled`.
  - Domain-specific execution:
    - Web / HTML prototype generation.
    - Python script / automation with verified execution.
    - Markdown / document drafting.
  - Physical Stop integration: `cancel_all()` stops all running subprocesses immediately.
- **Create `backend/tests/test_task_runner.py`**:
  - Test task execution from queue to completed with artifacts.
  - Test task failure and bounded repair attempt.
  - Test task cancellation and subprocess termination.

### 4. API Endpoints
- **Update `backend/adix/app.py`**:
  - Background task runner management in FastAPI lifespan.
  - Endpoints:
    - `GET /api/tasks/{task_id}`
    - `POST /api/tasks/{task_id}/cancel`
    - `GET /api/tasks/{task_id}/artifacts`
    - `GET /api/tasks/{task_id}/artifacts/{rel_path:path}`
  - Physical Stop in `POST /api/control` cancels all runner processes.
- **Create `backend/tests/test_task_api.py`**:
  - Test task querying, cancellation, artifact retrieval, and unauthorized access prevention.

### 5. Frontend Activity & Mission Control
- **Update `frontend/src/types.ts`**:
  - Add `artifacts?: string[]` and `updated_at?: string` to `Task`.
- **Update `frontend/src/api.ts`**:
  - Add `cancelTask(id)`, `getTaskArtifacts(id)`, `getArtifactContent(id, path)`.
- **Update `frontend/src/views/Activity.tsx`**:
  - Display live status and stage badges.
  - Add "Cancel" button for running/queued tasks.
  - Add Artifact Evidence Inspector showing file list and contents.
- **Update `frontend/tests/Activity.test.tsx`**:
  - Test task filtering, cancellation action, and artifact evidence viewing.

### 6. Verification & Documentation
- Run verification commands:
  - `.venv/Scripts/python.exe -m pytest backend/tests -q`
  - `.venv/Scripts/python.exe -m ruff check backend`
  - `npm.cmd --prefix frontend test -- --run`
  - `npm.cmd --prefix frontend run build`
- Update `Documatiation.md`, `docs/IMPLEMENTATION-STATUS.md`, and `docs/PROJECT-HANDOFF.md`.
