# ADIX Desktop Foundation Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement task by task. Track progress below.

**Goal:** Deliver a runnable local foundation following the approved ADIX designs, with persistent preferences, real readiness checks, and fail-closed command intake.
**Architecture:** React/Vite UI calls a loopback FastAPI service. SQLite stores preferences and task history outside OneDrive. A minimal Tauri shell loads the same frontend; packaging and trusted voice enrollment follow separately.
**Tech Stack:** TypeScript, React, Vite, Python 3.12/FastAPI/SQLite; Rust/Tauri shell source.
**Spec:** ADIX-UI-Design.md and Documatiation.md.

## Global Constraints
- No paid services, cloud inference, automatic model downloads or invented tasks.
- Owner-only and typed-input-disabled policies enforced in backend. No client-issued verification evidence accepted.
- No microphone capture until trusted enrollment and verifier are implemented.
- Settings/navigation/import preview are physical setup/browse actions, never task authorization.
- Preserve dark teal palette, stable ADIX center, seven navigation items, mission/conversation and voice dock.
- User explicitly authorized coding on 16 October. Execute inline without another approval round.

## Review Focus
- Backend unavailable: clear offline status, no optimistic saved setting or fake readiness.
- Forged owner evidence / cross-origin mutations: rejected before any persistence or tools.
- Restart: preferences persist; microphone remains off; unfinished tasks become interrupted.
- Small screens / reduced motion: controls remain reachable, no horizontal overflow.
- Import replacement / unsupported files: revoke object URLs and report errors without uploading data.

## Task 1: Local service and policy
Files: backend/adix/{app,store,diagnostics,schemas}.py, backend/tests/test_api.py, backend/pyproject.toml.
Interfaces: GET /api/session, /api/snapshot, /api/diagnostics; PATCH /api/settings; POST /api/control and /api/requests.
- [x] Write API tests for persistence, rejected command forgery, CSRF/origin gates, control cancellation and recovery; observe failures.
- [x] Implement validated SQLite settings, safe Stop controls, local tool/model probes and empty truthful snapshot.
- [x] Run complete backend tests.

## Task 2: React application
Files: frontend/src/{App,api,types}.tsx/ts, components/, views/, styles.css, frontend/tests/.
Interfaces: snapshot is the backend authority; no client task creation or editable command input.
- [x] Write component behavior tests for disconnected state, settings persistence and navigation; observe failures.
- [x] Build shell, live readiness dashboard, geometric ring UI, all seven views, project target tabs and settings sections.
- [x] Add user-selected text/PDF/media preview without uploads; use actual playback controls/metadata.
- [x] Verify tests/typecheck/build and browser flows, desktop/mobile, compare reference and screenshot.

## Task 3: Run and handoff
Files: scripts/start.ps1, scripts/setup.ps1, desktop/, README.md, docs/IMPLEMENTATION-STATUS.md.
- [x] Provide repeatable isolated setup, single loopback production server and optional Tauri development commands.
- [x] Validate shell configuration; document unavailable native toolchain honestly.
- [x] Run all tests/builds, review code and record fidelity evidence + remaining phases.

## Execution notes
- Initial directory is not a Git repository; work in place without creating a repository/worktree or commits. Preserve all design assets.
- Implementation performed inline. A fresh read-only reviewer was delegated specifically as required by requesting-code-review; no parallel implementation agents.
- Phase 1 here is foundation only: trusted owner enrollment, wake/STT/TTS, autonomous builders, startup/tray packaging require later milestones. No claim of full assistant delivery.


## Completed evidence and review
- Backend initial missing-module RED, then policy/persistence/control suite GREEN. Malformed Ollama response regression reproduced a TypeError, fixed with payload validation.
- Frontend initial missing-App RED, then navigation/offline/save suite GREEN. Browser directly exposed the missing mobile safety dock; fixed and checked at 390x844 across seven views.
- Native compile unavailable: Rust/Cargo missing. Tauri CLI recognizes the configuration; WebView2/MSVC detected. No native build success claimed.
- Source launcher started successfully on 127.0.0.1:8765. Setup script reran successfully; pip check and npm audit clean.
- Independent review: foundation_review identified PDF active-content boundary (P2), stale polling rollback (P3), and rejected-media duration reset (P3). All four regression cases observed failing, then passing after fixes; no unresolved review finding retained.
- PDF compatibility correction: IAB native iframe stayed blank, so replaced with lazy local PDF.js canvas rendering. Real one-page PDF rendered at 918x1188 with clean console; no active PDF HTML iframe remains. All supporting font/cmap/wasm assets are local.
- Final suite: 13 backend + 13 frontend tests. One upstream test-only Starlette/AnyIO deprecation warning is documented, not suppressed.
- Intentional scope boundaries: no Git/commits, paid services, microphone capture, model downloads, actual autonomous tools, native installer or startup registration. These are later milestones, explicitly surfaced in the UI/docs.
