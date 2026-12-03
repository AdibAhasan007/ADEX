# Constrained worker admission Implementation Plan

> **For agentic workers:** Use executing-plans and non-overlapping ownership. Preserve the dirty existing checkout; no reset/stage/commit/push. Routine implementation choices are delegated by the user/AGENTS.

**Goal:** Add a truthful Windows isolated-worker policy/readiness unit and eliminate the dormant host Python verifier, without admitting unaccepted client-code execution.

**Architecture:** New cohesive build_worker modules define an immutable, non-runnable container policy and explicit bounded metadata inspection. Exact setup-only routes and a lazy Settings panel expose prerequisite/evidence state. Existing task/gateway execution stays locked until live isolation and owner acceptance are implemented.

**Tech Stack:** Existing Python/FastAPI, asyncio subprocesses, React/TypeScript; no dependency or runtime installation.

**Spec:** ADEX-DECISIONS D05/D08/D10/D14/D15, execution guide R3 and current PROJECT-HANDOFF. Recon: Windows11 Pro/hypervisor present, Docker CLI/service absent, vmcompute stopped; existing Ollama untouched. WSL existence does not prove a constrained build worker.

## Design ruling and alternatives

Use Docker Desktop's local Linux-engine boundary as the first proposed runtime.
WSL/cwd/subprocess jobs alone do not establish filesystem/secret/network isolation;
a cloud worker would add source-upload consent and spending requirements. Windows
Sandbox is another future backend but has no installed/proven adapter here. Do not
install/start services, pull images, upload sources or change OS features in this unit.
Cost: live isolation acceptance cannot be completed on this workstation yet.

The current unit performs metadata inspection only; a correctly pinned image and
successful metadata check must still report isolation unaccepted/execution false.
Do not add a Run tool or acceptance-toggle API. Keep fixed acceptance requirements
for filesystem, host secrets, network, resource enforcement, timeout and cleanup.
Source publication and per-utterance authority remain separate later gates.

## Public contract

GET /api/builders/worker/status is passive. POST /api/builders/worker/check accepts
no user configuration/paths/commands and requires a strictly empty JSON object.
Both need current native Windows setup identity; POST retains Origin/CSRF. Unknown
run/execute/config/acceptance paths stay locked. No source/task/file/provider reads.

Status JSON is exactly:
schema_version:1, backend:"docker_desktop_linux", state:one of
runtime_missing/inspection_required/runtime_unavailable/runtime_invalid/
image_not_configured/image_missing/image_invalid/isolation_unaccepted/check_failed,
runtime_detected:boolean, image_pinned:boolean, inspection:not_run/passed/failed,
execution_allowed:false, acceptance:"not_run", checked_at:string|null,
reason_code:one of those state values, required_checks:[filesystem,host_secrets,
network,resources,timeout,cleanup]. No raw paths, stdout/stderr, daemon metadata,
image IDs, environment values or private inputs in responses/errors/logs.

## Review focus

1. Passive status/mount never executes a process or silently starts/pulls/installs anything.
2. Inspection ignores DOCKER_HOST/CONTEXT/config credential helpers and never sends host secrets to a child environment.
3. Native identity/CSRF/body validation cannot become an execution or acceptance grant.
4. Stop/timeout/overflow/cancel cannot leave a late ready result or overlap inspections.
5. An actual direct call to the legacy Python verifier must not run generated tests on the host.

## Task1: Immutable policy contract (bounded worker ownership)

Create ONLY backend/adix/build_worker/{__init__.py,policy.py} and
backend/tests/test_build_worker_policy.py. Root owns every other file.

Expose REQUIRED_CHECKS tuple per contract, WorkerPolicyError.code and frozen
WorkerPolicy(image_id:str) validating exactly sha256:64lowerhex. Its
create_args(run_id:str) returns a tuple of arguments ONLY, never runs them.
Canonical UUID run ID, name adex-build-<uuid>, pinned image, fixed entrypoint
/usr/local/bin/adex-worker, user65532:65532, network none, read-only, cap-drop ALL,
security-opt no-new-privileges:true, pids-limit64, memory512m/memory-swap512m,
cpus1, restart no, log-driver none, pull never, init, interactive, workdir/work,
tmpfs/work rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532,mode=0700,
tmpfs/tmp rw,noexec,nosuid,nodev,size=16m,uid=65532,gid=65532,mode=0700.
No mounts/volumes/host PID/IPC/devices/ports/privileged/env/command overrides.
The arguments are a reviewed future candidate, not live-proven isolation.

- [x] Write missing-module/bad pin/bad ID/mutability/exact no-host-access flags REDs.
- [x] Implement bounded pure policy, no subprocess/file/private imports.
- [x] Run isolated focused checks/Ruff;31pass0.13s, release files to root.

## Task2: Readiness service/API (root)

Create readiness.py; root integrates app.py/access.py and API regression tests.
Windows standard Docker CLI path only for default discovery; no PATH lookup.
Explicit constructor injection is for fixtures/future reviewed backend configuration,
never HTTP or saved preferences. Image pin optional; no implicit image/tag chosen.
Only exact local named-pipe Docker info and pinned image inspect metadata commands
are admitted on explicit check. Empty temporary CLI config, isolated cwd/minimal
Windows environment, shell false, bounded stdout/stderr64KiB each and total8s.
One inspection at a time; late cancellation never publishes success. Passive state
starts inspection_required if executable exists else runtime_missing. Native
physical Stop invalidates/cancels current inspection. No operational build adapter.

- [x] Read existing stop/lifetime/status patterns and write API/native identity/
  safe-input/no-effects REDs plus service mode/timeout/overflow/cancel/concurrency tests.
- [x] Implement strict state/result validation and metadata-only subprocess ownership.
- [x] Remove dormant host pytest from TaskRunner._verify_project; direct Python
  verification returns execution_sandbox_required without spawning. Preserve other
  structural/mobile behavior; adapt obsolete direct-spawn fixtures truthfully.
- [x] Run focused backend and record actual RED/GREEN; keep task/gateway denials.

## Task3: Settings readiness panel and final verification (root/UI worker)

New lazy frontend/src/components/BuildWorkerReadinessPanel.tsx and dedicated tests;
root owns types/api/Settings integration. Props connected:boolean,
identityVerified:boolean. API getBuildWorkerStatus(signal?) and
checkBuildWorker(signal?). Panel validates the exact safe contract, fetches passive
status only when authorized, performs check only on explicit click, aborts/ignores
stale requests and never offers install/run/unlock. All required live checks stay
not run. Show setup gaps and separate toolchain presence from isolation acceptance.

- [x] Add shared types/API; standalone RED malformed/stale/no-auto-check cases.
- [x] Add Settings System & Diagnostics lazy panel and retain existing settings.
- [x] Fresh source review, meaningful regressions; full isolated backend/frontend,
  strictTS/build/Ruff and packaging. No real Docker/cloud/mic/client execution claims.
- [x] Update handoff/status/capabilities/README with exact files/checks/limitations
  and explicit next setup/live-isolation acceptance requirements.

## Final ledger

Missing modules/API7RED/direct-host verifier RED; fresh review cancelled-request
recovery and enum REDs fixed. Swallowed-timeout RED also fixed. Targeted reviewer
recheck found no remaining important issue in this source scope. Focused57backend
7.35s and20related UI1.20s. Full1439backend202.35s,293frontend/39files8.72s,
20packaging7.14s; strictTS/Vite1604modules379ms and Ruffpass. Existing AnyIO warning.
Actual passive/explicit check returned runtime_missing without a process. Docker
runtime/image/protocol, executable lifecycle and six live isolation probes remain
pending; this is admission only, not an operational/accepted build worker. Source
report and selected16file manifest saved under docs; no private runtime included.
