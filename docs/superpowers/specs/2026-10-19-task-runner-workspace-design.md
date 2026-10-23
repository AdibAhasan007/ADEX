# Phase 3, Step 2: Task Execution Runner & Scoped Workspace Operations Design

## 1. Problem Statement
ADIX currently records task intents in SQLite via `store.create_task()`, but has no background execution runner to pick up queued tasks, perform bounded code generation and workspace file operations, execute test/build commands, or produce verified artifact evidence. In accordance with `Documatiation.md` (Section 1: "বানিয়ে দাও নির্দেশ দিলে ADIX routine design ও implementation সিদ্ধান্ত নিজে নিয়ে source, build, পরীক্ষা ও usable output পর্যন্ত কাজ চালাবে; ব্যবহারকারীকে প্রতিটি command বা ধাপ পরিচালনা করতে হবে না") and Section 14 (Phase 3: "Queue, scoped files, coding, document read ও browser tools. Artifact/test evidence ছাড়া success নয়; cancelled work যথাযথভাবে বন্ধ"), the system requires a secure, bounded task runner.

## 2. Security Boundaries & Invariants
1. **Scoped Workspace Boundaries**:
   - All file operations (`write`, `read`, `list`, `delete`) must strictly resolve within `%LOCALAPPDATA%/ADIX/workspace/{project_id}`.
   - Any attempt at path traversal (relative `..`, symlinks outside workspace root, absolute Windows drive paths `C:\...`) must be intercepted and rejected with `ValueError` or `400 Bad Request`.
2. **Resource & Concurrency Management**:
   - Conservative limits per `Documatiation.md` Section 2:
     - 1 active code generation / LLM execution at a time.
     - Maximum 2 lightweight I/O or build subprocesses concurrently.
   - Subprocess executions have a strict default timeout (30 seconds) to prevent runaways.
3. **Physical Stop & Cancellation Authority**:
   - Triggering physical Stop (`/api/control` action `stop` or `stop_all`) or cancelling a task authoritatively terminates the active process tree (`taskkill /F /T /PID` on Windows or `terminate()` / `kill()`) and sets task status to `cancelled` with stage `Cancelled`.
4. **Verifiable Artifact Evidence**:
   - A task cannot claim success without producing measurable artifact evidence in its project workspace (manifest, source files, build/test exit codes).

## 3. Architecture & Components

### 3.1 Scoped Workspace Manager (`backend/adix/workspace/manager.py`)
- `WorkspaceManager`:
  - `workspace_root: Path` (defaults to `%LOCALAPPDATA%/ADIX/workspace`).
  - `get_project_dir(project_id: str) -> Path`: validates project ID and ensures directory exists.
  - `resolve_safe_path(project_id: str, rel_path: str) -> Path`: canonicalizes path via `.resolve()` and verifies `.is_relative_to(project_dir)`. Raises `PermissionError` on escape.
  - `write_file(project_id: str, rel_path: str, content: str | bytes) -> Path`
  - `read_file(project_id: str, rel_path: str) -> str`
  - `list_files(project_id: str) -> list[dict]`: returns relative paths, file sizes, and modification timestamps.
  - `execute_command(project_id: str, command: list[str], timeout_s: float = 30.0) -> ExecutionResult`: executes subprocess in `project_dir` with captured stdout, stderr, exit code, and timeout handling.

### 3.2 Task Execution Engine (`backend/adix/tasks/runner.py`)
- `TaskRunner`:
  - Background worker running in FastAPI lifespan or asyncio task.
  - Polls queued tasks from `store`.
  - Stages:
    1. `Analyzing`: parses task goal and intent (e.g. web project, python script, test suite).
    2. `Scaffolding`: creates project directory and file structures.
    3. `Generating`: writes source files and tests into the bounded workspace.
    4. `Testing`: executes tests or syntax checks via `workspace.execute_command`.
    5. `Completed`: writes `manifest.json` with artifact paths and marks task `completed`.
  - Supports bounded autonomous repair: if test fails, attempts one round of error diagnosis and repair before marking `failed`.
  - Subprocess cancellation: tracks running PID per task, cleanly terminates on cancellation.

### 3.3 Database & API Extensions
- `backend/adix/store.py`:
  - Add task fields / methods:
    - `get_task(task_id: str) -> Task | None`
    - `update_task(task_id: str, status: str, stage: str, artifacts: list[str] | None = None) -> Task | None`
    - `get_next_queued_task() -> Task | None`
    - `tasks` table schema migration: add `artifacts_json` and `updated_at`.
- Endpoints:
  - `GET /api/tasks/{task_id}`: full task detail with stage, status, and artifacts.
  - `POST /api/tasks/{task_id}/cancel`: cancels specific running task.
  - `GET /api/tasks/{task_id}/artifacts`: lists files produced by task.
  - `GET /api/tasks/{task_id}/artifacts/{rel_path:path}`: downloads or inspects artifact content.

### 3.4 Frontend Integration
- Update `types.ts` (`Task` with `artifacts`, `updated_at`).
- Update `api.ts` (`cancelTask`, `getTaskArtifacts`).
- Update `views/Activity.tsx`:
  - Show active stage pills.
  - List artifacts in the evidence panel with file viewer/code snippet.
  - Provide inline "Cancel task" button on running/queued tasks.
- Update `views/Dashboard.tsx`:
  - Mission Control links directly to selected task in Activity.

## 4. Acceptance Criteria
1. Bounded filesystem operations strictly prevent path traversal outside `%LOCALAPPDATA%/ADIX/workspace/{project_id}`.
2. Background task runner executes queued tasks, updates stages in real time, and persists results.
3. Subprocesses are bounded by timeout and cleanly killed on task cancellation or physical Stop.
4. Artifacts are generated, recorded, and viewable in the Activity view.
5. All existing and new tests pass (pytest, ruff, vitest, vite build).
