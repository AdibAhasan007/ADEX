# Project structure

Scan date: 2026-11-01. The inventory covers tracked application, test, configuration, and documentation files. Source evidence excludes `.venv/`, `Voice/.venv/`, `frontend/node_modules/`, `dist/`, `desktop/target/`, `.adix_data/`, `.adix-runtime/`, caches, generated files, and vendored test assets.

## Project classification

- **Type:** Full-stack Windows desktop application with a local HTTP backend, React frontend, Tauri host, CLI/source launcher, and optional isolated workers.
- **Primary runtime:** Python 3.12+ FastAPI/Starlette backend on `127.0.0.1:8765`.
- **UI runtime:** React 19 + TypeScript + Vite, served from the backend in source mode and hosted by Tauri in desktop mode.
- **Persistence:** SQLite through `backend/adix/store.py`; private runtime data is selected by `ADIX_DATA_DIR`, workspace `.adix_data`, or platform defaults.

## Measured source inventory

| Area | Files | Lines | Evidence |
|---|---:|---:|---|
| Backend Python package | 121 | included in 20,579 Python lines | `git ls-files backend/adix` and source line count |
| Backend tests |  | included in 20,579 Python lines | `git ls-files backend/tests` |
| Scripts/packaging Python | 12 | included in 20,579 Python lines | `scripts/`, `packaging/` |
| Frontend TypeScript | 26 | 7,998 TypeScript lines | `frontend/src`, tests and config |
| Frontend TSX | 32 | 11,600 TSX lines | `frontend/src`, tests |
| Tauri Rust | 2 | 383 Rust lines | `desktop/src` |
| CSS | 2 | 6,725 CSS lines | `frontend/src` |

## Module and layer breakdown

### Backend (`backend/adix`)

- **Application/API layer:** `app.py` owns FastAPI construction, lifecycle, middleware, authentication/session token boundary, and the large route surface. `agency/routes.py` and `build_worker/routes.py` add focused route modules.
- **Schema/config layer:** `schemas.py`, `ai/config.py`, `ai/provider_settings.py`, speech/owner asset manifests, and runtime settings.
- **Persistence layer:** `store.py` owns SQLite schema creation, migrations, task lifecycle, conversation, core memory, custom skills, and agency deal persistence.
- **AI/provider layer:** `ai/adapter.py`, `ai/model_router.py`, `ai/runtime.py`, provider registry/interfaces, provider implementations, credentials, usage tracking, and hybrid routing.
- **Speech layer:** `speech/` contains local/cloud recognition, TTS, routing, persona speech, audio validation, auditions, wakeword, transcript review, and cancellation.
- **Owner/security layer:** `owner/` contains profile storage, enrollment, verification receipts, action binding, trials, protected setup, and model workers.
- **Agent/task layer:** `agent/` defines task specs, planner/engine, tool gateway, authority/permissions, and verification; `tasks/runner.py` persists and executes bounded tasks.
- **Build layer:** `builders/` and `tasks/` handle web, game, Android, iOS, full-stack, and operations workflows; `build_worker/` handles constrained worker admission and transport.
- **Specialist/service layer:** career, email, media, documents, OCR, live data, diagnostics, desktop, workspace, and notifications.

### Frontend (`frontend/src`)

- **Application shell/state:** `App.tsx`, `components/Shell.tsx`, `useAdix.ts`, `api.ts`, and `types.ts`.
- **Pages:** Assistant dashboard, Virtual Office, Projects, Career/Documents/Media local workspaces, Activity, and Settings.
- **Shared components:** Voice dock/ring, persona branding, overlays, provider/speech settings, owner enrollment/validation, diagnostics, and primitive controls.
- **Visualization/audio:** Three.js particle/avatar scene, morphing and geometry helpers, playback meter, and speech playback.

### Desktop and launch

- `desktop/src/main.rs` locates the workspace and Python runtime, removes inherited test bypass, checks port ownership, enforces single-instance behavior, and supervises the backend process.
- `scripts/run.py`, `Start-ADIX.cmd`, and packaging files provide source-mode launch/install paths; they are not evidence of clean-machine installer acceptance.

## External entry points

- FastAPI JSON/streaming API at `/api/*`, with approximately 149 route declarations found in `backend/adix/app.py` plus focused route modules.
- React page entry through `frontend/src/App.tsx` and view selection (`Assistant`, `Virtual Office`, `Projects`, `Career`, `Documents`, `Media`, `Activity`, `Settings`).
- Tauri desktop entry at `desktop/src/main.rs`.
- Source CLI entry at `scripts/run.py`; Windows wrapper `Start-ADIX.cmd`.
- Build-worker HTTP/status endpoints and worker subprocess/container boundaries.

## Functional areas

1. Session, snapshot, preferences, diagnostics, filesystem, controls, and safe Stop.
2. Persona activation, speech recognition/synthesis, auditions, wakeword, and conversation.
3. Owner profile/enrollment/validation and backend-owned authority for commands.
4. Agentic requests, task lifecycle, artifacts, verification, and bounded cancellation.
5. Web/game/full-stack/mobile builders and constrained build-worker qualification.
6. AI provider registry, credentials, task routing, hybrid mode, budgets, and usage.
7. Agency briefs, proposals, career matching, live job data, and dispatch drafts.
8. Documents, email drafts/dispatch, approvals, media/vision/live data, OCR, and desktop integration.
9. React dashboard, Virtual Office, Projects, local-file workspaces, Activity, Settings, and Tauri host.

## Scan boundary

The scan records existing structure and behavior. It does not claim that mocked tests, static inventories, source launchers, or local runtime artifacts establish production owner verification, real microphone accuracy, clean-machine installer readiness, or arbitrary generated-code safety.
