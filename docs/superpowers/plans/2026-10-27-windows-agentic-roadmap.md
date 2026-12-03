# ADIX Windows Agentic Assistant Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver an installed Windows ADIX executable that accepts an authorized Bengali/English voice goal, performs supported multi-step work, checks the result, and reports evidence or a precise blocker.

**Architecture:** Extend the existing Tauri host, React dashboard, FastAPI services, SQLite Store, workspace manager, owned workers and TaskRunner. Add a backend tool gateway and bounded goal/observation/repair loop; keep ADEX/MIMI as shared-agent voice/visual personas. Build the native lifecycle early and produce the release installer after runtime and agent contracts are stable.

**Tech Stack:** Existing Tauri/Rust, React/TypeScript/Vite, Python/FastAPI/SQLite, local Ollama, pinned Whisper/WeSpeaker, isolated selected-voice runtime, existing Inno Setup tooling. No new paid provider or required subscription.

**Spec:** User requests in this conversation: an agent that listens and completes work, delivered as Windows EXE software; repository `AGENTS.md`; `Documatiation.md` requirements; latest actual checkpoint in `docs/PROJECT-HANDOFF.md`; approved voices in `docs/voice-preferences.json`.

## Global Constraints

- Continue this project and preserve Antigravity edits, user data, credentials and encrypted enrolled profiles.
- Windows desktop app EXE and installer EXE are separate deliverables. An installer that launches a CMD script does not satisfy the installed application requirement.
- Free local inference is the default; no required paid APIs/subscriptions/trials, silent cloud fallback or automatic model downloads.
- Bengali, English and Auto only. ADEX defaults to Puck/Tapan; MIMI uses Heart/Rashmi and shares all underlying tasks, tools and memory.
- Verify every new spoken utterance on the backend. Browser tokens, submitted text/scores and enrollment alone are not speaker identity. Physical Stop/mute must remain authoritative.
- Enrollment is setup; subsequent matching should be automatic within the trusted pipeline, without asking for repeated manual voice-test rituals.
- Keep main and Voice environments separate. Preserve pinned hashes, offline settings, owned-process cancellation and bounded execution.
- Do not expose arbitrary model-generated shell commands as tools. Tools execute only validated operations within the user's authorized scope.
- On-demand CV matching remains planned; background monitoring/auto-apply and login autostart are not enabled by default. External messages require explicit user instructions.
- Preserve the current dashboard/persona design. UI progress reflects backend state and completion evidence.
- Implementation is not authorized by this planning turn. No production code or runtime settings changed to create this document.

## Evidence behind the order

- Fresh scan:478 source/docs/config files inventoried;226 Python AST parses; TypeScript/Ruff and231 frontend tests passed.
- Full isolated backend:837 passed/11 failed in47.62s. Eight Bengali boundary failures currently stop at missing `safetensors` in the main test environment; the isolated Voice environment has it. Three other failures concern the existing production owner-readiness/receipt contract. Do not install the full Voice stack into main merely to hide test failures.
- `backend/adix/tasks/runner.py` performs a mostly fixed analyze/scaffold/generate/verify pipeline; builder choice is largely keyword based and there is no general observation-driven repair loop.
- Existing web verification largely checks file structure/content markers; it does not prove requested browser behavior.
- `desktop/src/main.rs` opens a window and expects the backend to run separately. `desktop/tauri.conf.json` has bundling disabled and a fixed loopback URL.
- `packaging/adix_setup.iss` launches `Start-ADIX.cmd`; the source distribution requires separately installed Python/Node and dependency setup. Do not describe it as a standalone ADIX desktop runtime.
- Latest source adds folder/profile/live-voice features. Folder-open accepts general files as well as directories; profile UI closes after awaiting a save function that returns false on failure. These need scoped regression coverage.
- Checkpoint PIDs are historical. At the last scan,8765 was not listening; no service was started or stopped for this plan.

## Review Focus

1. Short/quiet bilingual utterances and wrong speakers: distinguish recognition failure from owner rejection; no action on missing evidence. Owned by Task1.
2. Duplicate launch, port conflict and worker crash: attach only to an identified ADIX instance, never kill another service, and leave capture off. Owned by Task2.
3. Tool results containing instructions or model-invented paths: treat results as data; never expand permissions or launch arbitrary executables. Owned by Task3.
4. Stop/retry/restart during a write: join workers, reject late results, avoid duplicate side effects and require renewed authority after expired context. Owned by Tasks4/6.
5. Files exist but requested behavior fails: do not mark completed without relevant behavioral checks and usable artifact evidence. Owned by Tasks5/7.

---

## Task 1: Establish a trustworthy voice and test baseline

**Files:** existing `backend/adix/speech/{engines.py,recognition_service.py,recognition_worker.py,bengali.py}`, `backend/adix/owner/{verifier.py,evidence_pipeline.py,access.py}`, `backend/adix/app.py`, `frontend/src/{useAdix.ts,views/Dashboard.tsx,views/Settings.tsx}`, associated backend/frontend tests.

**Consumes:** current pinned model/profile contracts, existing audio/action bindings and isolated worker services.
**Produces:** an authorized utterance with backend transcript, language, immutable action context and cancellation generation; stage-specific sanitized errors. Recognition success alone grants no authority.

- [x] Reproduce each of the11 failures; classify test-boundary drift separately from production defects. Preserve a failing regression for every changed contract.
- [x] For Bengali loader tests, stub the actual additional library boundary and test restoration of all patched loaders, including exceptions. Validate real isolated Voice loading separately using fixed public phrases; preserve pinned hashes and independent environments.
- [ ] Resolve owner readiness/receipt expectations against the product security requirements. Test real pinned provenance/revision behavior, changed/replaced profile rejection, replay, expiration and no authorization from legacy/client evidence. Never weaken assertions simply to make the suite green.
- [ ] Trace microphone→WAV→owned ASR→owner evidence→conversation/TTS. Cover quiet/short input, invalid WAV, unsupported language, timeout and Stop. Retain actual backend transcription/action binding.
- [x] Test profile save failure: the editor stays open and retains entered values when `save` returns false. Implement the minimal UI repair.
- [x] Run isolated backend, frontend, Ruff and strict type checks. Record actual full results and remaining failures; do not promote failed paths to ready.
- [ ] Perform user-operated held-out owner/non-owner/physical replay trials in both supported languages. Start with a documented20 owner utterances (10 each language),10 non-owner and10 replay trials; this initial sample is a regression exercise, not a statistical security guarantee. Calibrate acceptance with held-out evidence before authorizing routine command intake. Do not retain raw recordings or biometric content in handoffs.

**Acceptance:** normal speech can pass the complete authorized conversation path on actual hardware; rejected/uncertain speech cannot act; failed stages have truthful status; Stop cancels in-flight work. Synthetic tests alone do not complete the human acceptance step.

**27 October execution:** four bounded items above are verified; see
`docs/ADIX-AGENTIC-STEP1.md` for RED→GREEN evidence, public local worker probes and
latest907backend/238frontend checks. Default-deny/legacy receipt containment,
stage-specific recognition errors, late-result Stop and profile save are repaired.
The production owned authorization path and full real acceptance remain open; this
Task1 is not marked complete. Prepare phrase recovery is implemented and user
confirmed the phrase/Record controls; the next real recording result is pending.

User subsequently completed another English measurement: phrase and wake-name
recognition did not match. Backend reports2English owner comparisons,0Bengali;
requested the next self-operated Bengali check. Capture/evaluation is demonstrated,
but ASR accuracy and full authorized-command acceptance remain open.

## Task 2: Prove the installed Windows executable lifecycle

**Files:** modify `desktop/src/main.rs`, `desktop/tauri.conf.json`, `desktop/Cargo.toml`, `scripts/run.py`; create focused desktop/backend supervision tests and release staging configuration as needed.

**Consumes:** stable backend readiness/shutdown contract from Task1 and existing built frontend assets.
**Produces:** ADIX.exe launches its owned backend, waits for identified readiness, shows the dashboard, and handles owned shutdown/crash recovery without a separate terminal.

- [ ] Write lifecycle regressions for first launch, second launch, occupied8765, backend crash, window close and stale readiness. Define explicit backend identity/ownership checks; do not trust an arbitrary HTTP200 on localhost.
- [ ] Implement one per-user instance, owned child launch/readiness and clean bounded shutdown. An already installed external Ollama process is not an owned child to terminate.
- [ ] Keep the main and Voice runtime distribution separated. Define a reviewed relocatable runtime build from lockfiles rather than copying developer virtual environments.
- [ ] Enable the existing Tauri build path after owned service startup works; use narrow desktop capabilities. Validate native WebView microphone/audio/device behavior, which is separate from Chrome acceptance.
- [ ] Produce an early desktop EXE proof with the current dashboard. Leave microphone off at startup and keep login autostart optional/off by default.

**Acceptance:** double-clicking the EXE opens a functioning own window; duplicate launch and crashes have defined behavior; closing/stopping does not leak owned workers or kill unrelated processes. Release installer acceptance is Task7.

## Task 3: Put existing Windows tools behind one scoped gateway

**Files:** create `backend/adix/agent/{__init__.py,contracts.py,tools.py,permissions.py}`; adapt `backend/adix/{app.py,workspace/manager.py,owner/action_binding.py}` and existing specialist/builder services; new `backend/tests/test_agent_tools.py`.

**Consumes:** verified user goal/action context and existing service adapters. The planner cannot manufacture authorization.
**Produces:** validated `ToolCall`, `ToolResult` and task-scoped execution authority with allowed tools, roots/targets, expiry, step limits and ownership binding. Tool results include observed status/evidence, not instructions.

- [ ] Define typed tool schemas and allowlisted handlers. Initial set: list/read approved workspace files, write a new artifact, create project, build/check project, retrieve task status and open an approved folder/application.
- [ ] Define bounded multi-step authority derived from one verified goal, with every new spoken instruction verified independently. Bind each step's parameters to that task/scope. Expanded targets or external sending cannot be authorized by LLM text or retrieved content.
- [ ] Write denied-operation tests before gateway integration: path escape/junction, arbitrary executable passed as a folder, malformed parameters, absent/expired authority, duplicate operation and tool-output prompt injection.
- [ ] Route supported actions through the gateway. Restrict folder launching to the intended operation; keep file reading, launching files and launching applications as separate tool capabilities.
- [ ] Cover cancellation/idempotency and enforce scope again at dispatch. Routine steps inside the user's established scope do not require repeated confirmation.

**Acceptance:** tools can perform approved operations in temporary workspaces; unsupported or unauthorized calls have no side effects. There is no generic unrestricted shell endpoint.

## Task 4: Add the bounded agent planning/execution loop

**Files:** create `backend/adix/agent/{planner.py,engine.py}` and `backend/tests/test_agent_loop.py`; integrate existing `backend/adix/{tasks/runner.py,store.py,ai/model_router.py,ai/provider_interface.py,app.py}` through explicit adapters.

**Consumes:** authorized task goal, available tool schemas, scoped authority, existing local provider output and previous observations.
**Produces:** persisted planned/running/verifying/completed/failed/blocked/cancelled task states, validated tool steps and a completion report with evidence.

- [ ] Define structured model output validation; invalid prose/JSON or invented tools cannot execute. Reuse the configured local model with no implicit model/provider fallback.
- [ ] Add RED tests for plan→tool→observation→next step; one recoverable failure followed by a changed plan; unsupported goal; malicious observation; invalid tool; repeated identical failure; deadline; Stop and exhausted scope.
- [ ] Implement the loop through the existing runner, with initial defaults: at most12 tool steps, at most2 repair attempts per failed step and a10-minute task deadline. Each tool also keeps its own bounded timeout; reached limits produce a truthful blocker.
- [ ] Serialize task ownership/resource use, retain owned worker cancellation and prevent late results from updating a stopped task.
- [ ] Require observed tool/behavior evidence before completed. A model saying done, a generated manifest or a passing file-marker check is insufficient.

**Acceptance:** the same engine handles multiple goals by choosing validated tools, adjusts after an observed failure, and stops honestly when it cannot complete. No infinite retry or fabricated success.

## Task 5: Ship three complete user workflows

**Files:** existing `backend/adix/{builders,workspace,specialists,tasks}` services and new agent tests; existing `frontend/src/views/{Projects.tsx,LocalFiles.tsx}` and browser verification fixtures.

**Consumes:** agent engine/gateway, scoped workspace and user-selected inputs.
**Produces:** three bounded supported capabilities with output artifacts and behavioral acceptance evidence.

- [ ] Workspace organization: inspect a user-approved workspace, organize copies into a new output folder and produce a manifest; preserve originals. Test idempotency and filenames with Bengali/Unicode.
- [ ] Selected-document workflow: read a supported user-selected document, generate a grounded summary and save a report in the workspace; report unreadable formats explicitly and treat document instructions as untrusted data.
- [ ] Website workflow: build a requested small site/application, run it, exercise requested browser behavior, repair an observed defect and return a working preview/artifacts. Use goals with varied requirements so a fixed template does not masquerade as general completion.
- [ ] Verify folder/app opening through the native boundary using user-selected approved targets; unit tests use sinks, final acceptance uses an explicitly initiated Windows task.
- [ ] Record real success/failure for each workflow in the installed desktop app. Keep Android/iOS packaging, expansive browser automation and CV matching as subsequent capability plans; they do not block this first useful agent release.

**Acceptance:** each workflow works from authorized voice goal to checked result, including one recovery case. Other capabilities stay visibly unsupported until separately implemented and tested.

## Task 6: Make work observable, resumable and resource-bounded

**Files:** existing `backend/adix/store.py`, `backend/adix/tasks/runner.py`, agent engine; `frontend/src/{useAdix.ts,views/Dashboard.tsx,views/Activity.tsx}` and dedicated state/lifecycle tests.

**Consumes:** actual engine events, persisted task/step records and artifact evidence.
**Produces:** real progress, concise voice completion, shared ADEX/MIMI task context and safe interruption/recovery.

- [ ] Show listening/transcribing/verifying/planning/executing/checking plus a specific blocker. Never replace a long operation with a permanent generic Thinking state.
- [ ] Persist step identity/outcome/evidence and allow a user to request continuation. On restart mark in-flight work interrupted; do not automatically replay writes or reuse expired authorization.
- [ ] Cover Stop during each stage and repeat Stop. Resume must inspect existing effects/artifacts before acting again.
- [ ] Store only intentional durable preferences/facts; keep biometric material, raw speech, secrets and arbitrary tool output out of general memory.
- [ ] Measure model/ASR/TTS cold and warm latency, RAM/VRAM and cancellation. Coordinate existing GPU consumers and expose resource failures; do not hide memory exhaustion by increasing timeouts or silently switching providers.
- [ ] Verify persona changes preserve current task and playback ownership. Add real native playback/Core synchronization and reduced-motion checks.

**Acceptance:** a user can see what is happening, stop it, understand a failure and request a safe continuation without duplicate effects or false completion.

## Task 7: Release installer EXE and clean-Windows acceptance

**Files:** `packaging/{build_installer.py,adix_setup.iss}`, desktop bundle configuration, reviewed runtime manifests/setup scripts, packaging tests and run/recovery documentation.

**Consumes:** owned native executable, stable main/Voice runtime layouts and passed workflow acceptance.
**Produces:** versioned installer EXE plus installed app EXE, checksums and installation/recovery instructions.

- [ ] Package built UI and reviewed runtime dependencies so normal app launch requires no developer terminal, source checkout or npm build. Resolve WebView/native prerequisites explicitly.
- [ ] Keep large models separate from the installer when appropriate; offer explicit, hash-verified setup/import with disclosed size/location and clear offline/missing-model states. Never ship private profiles or transplant developer environments.
- [ ] Install per user; preserve user data under LOCALAPPDATA across upgrades. Test uninstall/reinstall behavior and make any user-data deletion an explicit separate choice.
- [ ] Run installation/start/close/restart/upgrade/uninstall on a clean Windows account or VM, including paths with spaces/Unicode, missing models, no developer Python/Node and unavailable GPU capability.
- [ ] Repeat both-persona voice/task workflows from the installed EXE, plus wrong-speaker/Stop/error cases. Run full isolated automated suites, strict TypeScript, Ruff, production build and packaging checks; record actual counts and known limits.
- [ ] Publish release artifacts only after their contents/version/checksums and clean-install workflow are verified. Do not call an EXE installer alone a completed agent.

**Acceptance:** the installed Windows application independently starts its supported runtime, performs the advertised verified tasks, preserves user data and reports missing capabilities clearly.

## Execution order and next action

1. Task1 is the immediate implementation unit: reproduce/classify11 failures and repair the verified voice/authorization path without weakening its boundary.
2. Task2's native lifecycle proof can proceed in a separate non-overlapping work area while Tasks3–4 establish the tool and agent contracts. Only one assistant owns any file at a time.
3. Tasks5–6 establish useful complete behavior; Task7 is the release gate.
4. Before each unit, reread the current handoff/source and create its narrower implementation spec/tests. The tasks above are a staged roadmap, not permission to invent an unrestricted general agent or implement every later capability in one patch.
5. Preserve the dirty working tree. Do not reset, stage, commit, install dependencies, build release artifacts or start native/capture operations merely to execute this planning turn.

Each implementation unit follows: failing regression→minimal change→targeted verification→relevant full checks→handoff/status evidence. Use isolated backend tests; synthetic fixtures never substitute for native microphone/device/owner acceptance.

## Planning outcome

The first useful milestone is an ADIX Windows EXE that accepts an authorized voice goal, performs one of the supported scoped tasks, checks its result, reports evidence and responds correctly to physical Stop. Wider capability is added after each workflow meets that standard. No new production capability was implemented by saving this plan.
