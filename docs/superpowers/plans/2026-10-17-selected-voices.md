# Selected voices implementation plan

> **For agentic workers:** Use superpowers:executing-plans inline. Keep the existing non-Git workspace and all user assets.

**Goal:** Settings can persist a male/female profile and the fixed offline speech lab actually synthesizes English Puck/Heart and Bengali Tapan/Rashmi.

**Architecture:** One cancellable speech worker runs in the existing isolated Voice Python environment, containing both the selected neural engines and Whisper. No nested inference processes. Gender is validated and captured at run start. Bengali uses verified local Indic Parler assets, CUDA bfloat16 and bounded generation; Hindi remains explicitly labelled baseline. Existing user-initiated playback and physical Stop remain in charge.

**Tech stack:** FastAPI/SQLite, Python 3.12, existing local speech models, React/TypeScript.

**Spec:** `Documatiation.md`, `docs/voice-preferences.json`, user-approved voice selections and current instruction to start remaining work. The existing male profile remains the initial style; both selected female voices are available via Settings.

## Constraints and review focus

- No cloud calls, runtime downloads, owner enrollment, microphone capture, arbitrary synthesis API or command gate changes.
- English male Puck / female Heart; Bengali male Tapan / female Rashmi; no unsupported Heart Bengali mapping.
- One worker interpreter is resolved to its real Python executable on Windows, avoiding a venv launcher child that could survive Stop.
- Model and tokenizer digests must match pinned assets. Missing assets fail clearly; no silent Bengali robotic fallback.
- Profile changes while a speech check runs return 409. Reports retain the profile used, even after subsequent preference changes.
- Stop/timeout must terminate the real inference process, including cancellation during spawn.

## Tasks

### Task 1 — Validated profile selection and worker configuration

- [x] Add failing API/persistence tests for `voice_gender` male/female, invalid values, restart, and changes during a running speech check.
- [x] Add selected profile mapping, schema/store migration defaults, capture selection in SpeechChecks.start, and forward it as a fixed worker argument.
- [x] Verify selected interpreter/environment and existing cancellation tests; invalid profile cannot become a path or command.

### Task 2 — Selected neural synthesis and explicit setup

- [x] Add failing adapter tests for invalid inputs, changed assets and exact voice routing.
- [x] Implement local-only bounded Bengali adapter and selected dispatch. Reuse one speech worker with no nested inference workers.
- [x] Install speech dependencies into the existing isolated Voice environment explicitly; record versions. Run actual male and female fixed checks and a real cancellation.

### Task 3 — Settings controls, verification and status

- [x] Add a frontend test for profile selection, disabled controls while busy/running and completed-run labels.
- [x] Add the profile selector and update speech lab copy to the real engines. Reuse current save/rollback and playback lifecycle.
- [x] Run backend/frontend suites, build, dependency checks, and live API checks; complete current browser verification through the approved browser tool.
- [x] Update README/status/voice preferences with implemented scope and remaining microphone/owner work. Complete self-review and fresh independent review.

## Execution ledger

- Pre-flight: Task 1 produces validated `voice_gender`; Task 2 consumes it in selected synthesis; Task 3 saves the same field through the existing settings API. Default male preserves the current male style. No conflicting interface names.
- Workflow adaptation: user has already delegated routine implementation and asked to start remaining work. No extra approval round or new Git repository/worktree. Keep this plan as the durable ledger.
- Resource choice: Bengali runtime uses bfloat16 to share the 8GB GPU with the local LLM. Audition files remain available as the original float32 comparisons; runtime measurements will identify their precision.
- Runtime fixes: base Python `-S` isolates Voice packages from global torchvision; first Bengali CUDA synthesis precedes Whisper/CTranslate2 initialization to avoid the reproduced Windows cuDNN symbol failure.
- Stop regression: a real harmless helper inheriting pipes reproduced a >5s timeout before the fix. Capturing owned descendants before termination fixes the hang. Fresh actual inference cancellation checked both parent and console helper identities; both stopped, response 0.125s. All pipe-drain waits are bounded.
- Review: fresh independent review completed despite earlier historical quota failure. Corrected missing Parler package readiness, empty-directory readiness, stale setup/copy; added resource/audio-boundary and selector-locking coverage.
- Verification: 78 backend / 29 frontend passing; TypeScript/Vite build, Ruff and both pip checks clean. Explicit isolated runtime probe passed. Both real profiles completed; latest female run began in the IAB UI. Browser Play produced a nonzero meter value, and physical Stop returned idle; current 554×871 viewport kept Stop visible with no horizontal overflow or console warnings/errors.
- Completion scope: selected profiles are integrated into the fixed speech lab. Bengali/Hindi recognition remains below the required quality, and trusted enrollment/microphone/commands are still pending. No claim of a completed assistant.
