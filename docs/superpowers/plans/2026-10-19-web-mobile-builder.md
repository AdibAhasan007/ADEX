# Implementation Plan: Web & Mobile Builder Specialization (Phase 3, Step 3)

**Date:** 19 October 2026 · Asia/Dhaka  
**Goal:** Implement Web, Android, and iOS builder specializations with autonomous project scaffolding, responsive live previews, preflight diagnostics, build evidence, and interactive Projects view integration.

---

## Proposed Tasks

### Task 1: Builders Module & Platform Scaffolding
- Create `backend/adix/builders/__init__.py`.
- Create `backend/adix/builders/web.py`:
  - `WebBuilder.scaffold(manager, title, prompt)`: Generates semantic HTML5 (`index.html`), rich modern responsive CSS (`styles.css`), and dynamic JavaScript (`app.js`).
  - Writes `manifest.json` with target `"website"` and viewport metadata.
- Create `backend/adix/builders/android.py`:
  - `AndroidBuilder.preflight()`: Checks presence of `flutter`, `adb`, `java`, and `android_sdk`.
  - `AndroidBuilder.scaffold(manager, title, prompt)`: Generates `pubspec.yaml`, `lib/main.dart`, `android/app/build.gradle`, `MainActivity.kt`.
  - Writes `manifest.json` with target `"android"` and preflight results.
- Create `backend/adix/builders/ios.py`:
  - `IOSBuilder.preflight()`: Checks presence of `wsl`, `swift`, `xtool`, and Apple developer signing team.
  - `IOSBuilder.scaffold(manager, title, prompt)`: Generates `Package.swift`, `Sources/App/App.swift`, `Sources/App/ContentView.swift`.
  - Truthful capability reporting: records requirement for physical iOS device (no Windows iOS simulator).
- Create unit tests in `backend/tests/test_builders.py`.

### Task 2: Builder API Endpoints & TaskRunner Integration
- Add endpoints to `backend/adix/app.py`:
  - `GET /api/builders/status`: Aggregated tool readiness across Web, Android, and iOS.
  - `GET /api/builders/projects`: Lists created projects across workspaces with their target type, files, and build evidence.
  - `GET /api/builders/preview/{project_id}`: Serves the live web preview (`index.html`).
  - `GET /api/builders/preview/{project_id}/{asset_path:path}`: Serves linked assets (`styles.css`, `app.js`).
- Update `backend/adix/tasks/runner.py`:
  - Detects target platform from task title/prompt:
    - `"website"` / `"web"` / `"portfolio"` / `"landing page"` -> `WebBuilder`
    - `"android"` / `"apk"` / `"mobile app for android"` -> `AndroidBuilder`
    - `"ios"` / `"iphone"` / `"swiftpm"` -> `IOSBuilder`
  - Runs builder scaffolding and verification check.
- Create API tests in `backend/tests/test_builder_api.py`.

### Task 3: Frontend API & Types
- Update `frontend/src/types.ts`:
  - Add `BuilderStatus`, `BuilderProject`, `BuildEvidence`.
- Update `frontend/src/api.ts`:
  - `getBuilderStatus()`, `getBuilderProjects()`, `getPreviewUrl(projectId)`.
- Update `frontend/src/useAdix.ts`:
  - Add `builderStatus`, `refreshBuilderStatus()`.

### Task 4: Frontend Projects Workspace & Responsive Preview Canvas
- Update `frontend/src/views/Projects.tsx`:
  - Real Project Files rail listing files in the selected project's workspace.
  - Interactive Canvas:
    - For Website: Live iframe rendering `GET /api/builders/preview/{project_id}` with viewport toggles:
      - Desktop (100%)
      - Tablet (768px)
      - Mobile (375px)
    - Code Preview mode toggle.
    - Open in new tab link.
  - Evidence Panel:
    - Live tool readiness indicators populated from `/api/builders/status`.
    - Build evidence checklist (`Source`, `Preflight`, `Build`, `Runtime test`).
- Update `frontend/src/styles.css` with responsive canvas styles, device frames, and preview toggles.
- Create tests in `frontend/tests/Projects.test.tsx`.

### Task 5: Full Verification & Documentation
- Run verification commands:
  - `pytest backend/tests -q`
  - `ruff check backend`
  - `npm.cmd --prefix frontend test -- --run`
  - `npm.cmd --prefix frontend run build`
- Update `Documatiation.md`, `docs/IMPLEMENTATION-STATUS.md`, and `docs/PROJECT-HANDOFF.md`.
