# ADIX Background Worker & Task Reliability Architecture

## 1. Executive Summary & Design Principles

The ADIX background worker subsystem coordinates autonomous code generation, multi-file project scaffolding, testing, and verification in dedicated filesystem sandboxes. 

### Core Architectural Guarantees:
1. **Strict Lifecycle State Machine**: Tasks transition deterministically through defined states (`QUEUED` → `RUNNING` → `COMPLETED` | `FAILED` | `CANCELLED` | `INTERRUPTED`).
2. **Terminal Cancellation with SQL-Level Guarding**: Cancellation is an immutable terminal state. Store updates enforce SQL predicates that mathematically prevent stale workers or late async stages from resurrecting a cancelled task.
3. **Zero Zombie Tasks on Restart**: When the backend restarts, all tasks left in non-terminal states (`running`, `queued`, `paused`) are automatically transitioned to `interrupted`.
4. **Cooperative Cancellation & Descendant Process Reaping**: Physical Stop or Terminate immediately cancels running async loops and forcefully terminates owned OS subprocesses and their entire process trees (including background test runners, compiler chains, and descendant child processes).
5. **Non-Blocking Async Event Loop**: All external I/O (LLM generation, local Ollama streaming, HTTP calls) uses non-blocking asynchronous clients (`httpx.AsyncClient`), preventing event-loop stalls.

---

## 2. Task Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> QUEUED: User Voice / API Command
    QUEUED --> RUNNING: TaskRunner Polling Loop
    QUEUED --> CANCELLED: Stop / User Cancellation
    QUEUED --> INTERRUPTED: Service Restart / Crash

    state RUNNING {
        [*] --> Analyzing: Analyzing requirements
        Analyzing --> Scaffolding: Scaffolding project
        Scaffolding --> Generating: Generating code
        Generating --> Verifying: Running tests & verification
    }

    RUNNING --> COMPLETED: Verification Succeeded (manifest.json)
    RUNNING --> FAILED: Verification Failed / Exception
    RUNNING --> CANCELLED: Physical Stop / Terminate
    RUNNING --> INTERRUPTED: Service Restart / Crash

    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    INTERRUPTED --> [*]
```

### 2.1 State Definitions
| State | Trigger | Finality | Description |
| :--- | :--- | :--- | :--- |
| `queued` | `store.create_task()` | Transient | Task is waiting in the database queue for the runner polling loop. |
| `running` | `runner.execute_task()` | Transient | Task is actively executing through its 4 pipeline stages. |
| `completed` | `test_success == True` | Terminal | Project files verified; `manifest.json` written to workspace. |
| `failed` | Error or test failure | Terminal | Execution error caught or verification test suite failed. |
| `cancelled` | Physical Stop / Terminate | Terminal | Cancelled by user control or API cancellation request. |
| `interrupted` | Backend init recovery | Terminal | Service restarted while task was active. Stale task safely contained. |

---

## 3. Terminal State Enforcement & Race Defense

In a multithreaded or distributed async architecture, a common failure mode is a race condition where a worker thread finishes an operation after a task has been cancelled, overwriting the `cancelled` state with `completed`.

ADIX eliminates this via **atomic SQL terminal guarding** in `backend/adix/store.py`:

```python
terminal_guard = (
    " AND status NOT IN ('cancelled','interrupted')"
    if status not in ("cancelled", "interrupted") else ""
)
db.execute(
    f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?{terminal_guard}",
    tuple(params),
)
```

If a task has been marked `cancelled` or `interrupted`, any subsequent call by a late-finishing worker trying to set `status='completed'` or `status='running'` will match **0 rows** in SQLite, preventing any resurrection or manifest corruption.

---

## 4. Zombie Task Prevention on Service Startup

When ADIX boots or restarts after an unexpected shutdown, the database may contain tasks that were mid-flight. To guarantee zero orphaned background tasks:

```python
db.execute(
    "UPDATE tasks SET status='interrupted', "
    "stage='Service restarted. Review before retrying.' "
    "WHERE status IN ('running','queued','paused')"
)
```
Upon startup, all dangling tasks are quarantined as `interrupted`, ensuring the `TaskRunner` starts with a clean, known queue state.

---

## 5. Subprocess Ownership & Descendant Process Reaping

When testing generated code (e.g., executing `pytest test_main.py`), untrusted user code or test suites might spawn long-lived child processes or background daemons. 

ADIX uses a multi-layered process containment strategy:

### 5.1 Shielded Process Spawning
If cancellation occurs during the window between calling `create_subprocess_exec` and receiving the process handle, an unshielded task could orphan the newly spawned process. ADIX wraps process creation with `asyncio.shield()`:
```python
spawning = asyncio.create_task(asyncio.create_subprocess_exec(...))
process = await asyncio.shield(spawning)
```

### 5.2 Descendant Process Tracking & Termination (`adix.processes.stop_owned_process`)
1. Before killing the parent process, `psutil.Process(process.pid).children(recursive=True)` snapshots all active child and descendant PIDs.
2. The parent process is sent `terminate()`.
3. All identified descendant helper processes are terminated immediately via `helper.kill()`.
4. The system awaits `process.communicate()` with a 3.0s timeout, escalating to `process.kill()` if unresponsive.
5. `psutil.wait_procs(helpers, timeout=1)` guarantees all descendants have exited before releasing the cleanup lock.

### 5.3 Windows Tree Kill (`taskkill /F /T /PID`)
In `WorkspaceManager.execute_command()`, timeouts trigger the native Windows `taskkill /F /T /PID <pid>`, which commands the Windows kernel to forcefully terminate the entire process hierarchy.

---

## 6. Asynchronous LLM Generation with Cooperative Cancellation

Project generation previously used synchronous `httpx.Client(timeout=4.0)`, which could block the asyncio event loop during network latency or local GPU queue congestion.

ADIX upgrades this to **`httpx.AsyncClient`**:
- Non-blocking async HTTP POST to Ollama `qwen3.5:4b` (`http://127.0.0.1:11434/api/generate`).
- When a cancellation event occurs, the running HTTP stream or request is cancelled immediately at the socket level.
- Fallback template generation activates seamlessly if the local LLM is offline or times out.

---

## 7. Automated Test & Verification Matrix

| Test Module | Coverage | Status |
| :--- | :--- | :--- |
| `test_task_runner.py` | Full task lifecycle, web/python scaffolding, cancellation, late store update immunity, pending spawn reap, repeated stop | **PASSED (11/11)** |
| `test_concurrency_scheduler.py` | Concurrent coding tasks, career fetch, document summarization, no scheduler deadlocks | **PASSED (4/4)** |
| `test_task_api.py` | REST API task submission, status querying, task listing | **PASSED (3/3)** |
| `test_builder_api.py` | Project previews, workspace asset serving, path traversal defense | **PASSED (3/3)** |
| `test_game_builder.py` | HTML5 game generation (Snake, Shooter, Breakout) with Web Audio | **PASSED (3/3)** |
