# ADEX constrained-worker admission

Updated: 29 October 2026, Asia/Dhaka. This is a source/isolated-verified prerequisite
unit for R3. An operational isolated build worker and its live acceptance are still
pending. Current handoff/status override older readiness claims.

**Later same-day setup:** user approved Docker Desktop installation; runtime and
actual Linux metadata now work. Per-user discovery is fixed, full backend1457pass.
See `ADEX-DOCKER-SETUP-2026-10-29.md`. Runtime-missing statements below describe the
earlier admission checkpoint; worker image/live isolation acceptance remains pending.

## Delivered in the existing application

- An immutable candidate container policy with exact SHA256 image identity and
  fixed resource/network/filesystem/privilege arguments. Constructing the tuple
  never executes it or transfers any project source.
- A passive worker status plus an explicitly requested local metadata inspection.
  Even matching Docker/image metadata reports execution_allowed=false and
  acceptance=not_run. There is no run, install, image-pull, config or acceptance API.
- Settings → System & Diagnostics → Isolated build worker prerequisites. The
  panel requires native Windows setup identity, distinguishes missing runtime/
  image/metadata from live isolation evidence, and shows all six acceptance checks
  as Not run. It loads lazily and preserves the existing settings/navigation.
- Removed the dormant TaskRunner Python-verification path that ran generated
  pytest files directly on the host with inherited environment. A direct call now
  returns execution_sandbox_required without spawning or modifying the source.
  Existing public task/gateway denials and structural/mobile checks remain.

## Historical workstation result before approved Docker setup

Read-only host inspection found Windows11 Pro with a hypervisor, WSL executable
present, the standard Docker Desktop CLI absent, no Docker service detected, and
vmcompute stopped. WSL presence does not establish a build sandbox. The actual
passive and explicit service check both returned runtime_missing, inspection
not_run, checked_at=null, no image pin and execution_allowed=false. No process
was started by this missing-runtime check.

No software/service/Windows feature was installed or enabled. No daemon was started,
image pulled, source uploaded or client/generated code executed. Existing private
runtime, provider settings, voice assets, profiles, recordings, source documents and
external Ollama were not reset, moved or copied.

## How to inspect readiness

1. Run `Start-ADIX.cmd`, or `.venv/Scripts/python.exe scripts/run.py --no-browser`.
2. Verify native Windows setup identity in Settings → Security & Owner Verification.
3. Open System & Diagnostics. The new worker panel reads passive status only.
4. Click Check worker prerequisites to request metadata inspection. Refresh worker
   status only reads the latest prerequisite state. Physical Stop cancels owned
   metadata inspection and invalidates a late result.

Default discovery checks only the standard local Windows Docker Desktop executable;
it never searches PATH or starts a service. A custom installation and image pin
require a future reviewed backend configuration path. This unit does not change
saved preferences or expose executable/image selection in HTTP. An image pin and
matching metadata alone cannot enable execution.

## Boundaries and architecture

`backend/adix/build_worker/policy.py` validates exact lowercase sha256 image IDs
and canonical UUID run IDs, returning immutable fixed create arguments. Candidate
restrictions include user65532, network none, read-only root, all capabilities
dropped, no-new-privileges,64 PIDs,512MiB memory/swap ceiling,1 CPU and bounded
noexec/nosuid/nodev tmpfs directories. No host mounts, ports, devices, socket,
privileged mode, arbitrary environment or command override is exposed. These are
candidate settings, not evidence that a daemon enforces them. noexec compatibility
with any future compiler/runtime also needs acceptance.

`readiness.py` owns only fixed Docker info/image-inspect metadata commands, sent to
the local Docker Desktop Linux named pipe. It creates an empty temporary CLI config
and isolated cwd, passes only Windows SYSTEMROOT/WINDIR when present, closes stdin,
hides the helper window and supplies argument lists without a shell. Inherited
Docker remote contexts, credentials/config helpers and API keys are not passed.
Each output stream is capped at64KiB, with an8-second inspection deadline and
bounded cleanup waits. Delayed spawn/cleanup retains ownership and prevents overlap;
an abandoned request is reaped only when its exact operation completes. A cleanup
failure remains unavailable rather than silently opening another operation.

`routes.py`, `app.py`, `owner/access.py` add exact native-setup GET status/POST check
routes, strict empty-body validation, private-input-free errors, physical Stop and
shutdown cleanup. Unknown execution/configuration routes remain locked. Inspecting
metadata does not create a task, call a model, select a provider or grant authority.

`frontend/src/{types.ts,api.ts,views/Settings.tsx}` and
`components/BuildWorkerReadinessPanel.tsx` provide a strict response contract,
explicit action, stale-response guards and cleanup. No raw daemon/stdout/stderr/
path/environment values are returned to the UI. Errors use fixed safe messages.

## Choice of candidate runtime

The first proposed backend is Docker Desktop's local Linux engine. Docker documents
the Linux VM's role in separating containers from the Windows host; its container
run reference documents the specific network/resource/privilege flags. These are
architecture inputs, not a claim that this workstation is secure or accepted.
See [Windows permissions and Linux VM boundary](https://docs.docker.com/desktop/setup/install/windows-permission-requirements/)
and [container run options](https://docs.docker.com/reference/cli/docker/container/run).

Ruling: WSL, a temporary working folder, or a Windows process job alone cannot satisfy
R3 filesystem/secret/network isolation. A cloud worker would additionally require
explicit source-upload consent and a spending cap. No cloud fallback is introduced.
Windows Sandbox remains a possible separately implemented backend. No paid Enhanced
Container Isolation feature is assumed or enabled by this source unit.

## Verification and review

Observed RED: policy/readiness/UI missing modules,7 API admission failures, direct
host Python verifier,2 lifecycle/deadline failures and malformed frontend inspection
enum. A bad enum also contaminated two subsequent queued mock cases in that RED
run; after the strict guard all15 panel tests passed.

Fresh read-only source review found delayed-cancellation permanent-busy recovery
and the loose frontend enum. Root reproduced and fixed them, added swallowed-
deadline protection, then reviewer rechecked the targeted fixes with no remaining
important issue reported. This is source review, not live isolation proof.

Focused final57 backend tests passed7.35s,20 panel/Settings tests passed1.20s.
Related139 backend passed16.70s before the three new lifecycle tests. Two obsolete
tests that required host pytest execution were removed when that path was removed;
the new direct-call denial test replaces that behavior. Task/mobile cancellation
coverage is retained. Initial Ruff found4 E702 test formatting errors, corrected.

Frozen-source full **1439 backend passed,0 failed202.35s**, **293 frontend passed/
39files8.72s**, strict TypeScript/Vite1604modules379ms, Ruff pass and **20 packaging
passed7.14s**. One existing AnyIO rewrite warning. Main chunk497.71kB; lazy worker
panel5.42kB. No production source changed after these checks. Selected16source/test
hashes: `ADEX-CONSTRAINED-WORKER-SOURCE-2026-10-29.json`, fingerprint
e52e9006756924c1981c8fcb7bf7ecc405a2af3f16ce54fc254417e6d0f6790c.
Logs: `.superpowers/worker-final-{backend,frontend,build,ruff,packaging}.log`.

All backend tests run through `scripts/test-backend-isolated.py`; fixture processes,
synthetic public metadata, temporary files/databases and native identity doubles
do not prove actual Docker, microphone, owner accuracy or installed EXE behavior.
No new rendered-browser acceptance is claimed; the prior Work-settings browser
restriction was not bypassed. No new dependencies or replacement application.

## Exact remaining R3 execution work

1. Review/setup an actual supported local Docker Desktop Linux runtime. Installation
   is a separate workstation/service change, not performed by readiness checks.
2. Implement/review a fixed offline worker image/protocol and explicit immutable
   image configuration. No image ID or availability is invented. No API for clients
   to choose arbitrary runtime commands, mounts, environment or host paths.
3. Add the owned disposable container lifecycle and controlled public acceptance
   probes for filesystem, host secrets, network, enforced resources, timeout and
   cleanup; test interrupted spawn/Stop/restart and actual boundary failures. Keep
   probe evidence distinct from the worker's own claims and stored metadata.
4. Admit only bounded source snapshots/artifacts with fresh backend-owned utterance
   authority, exact task/project/revision bindings, independent artifact verification
   and guarded publication. Typed briefs and scope review cannot mint authority.
5. Browser-accept isolated previews and complete three varied R3 briefs, including
   an injected defect and interruption, before installed Windows release acceptance.

Routine microphone/command/dictation remains locked pending the separate real
owner/non-owner/replay acceptance and accepted per-utterance issuer. ADEX/MIMI live
voice auditions and clean-Windows standalone EXE acceptance remain open.
