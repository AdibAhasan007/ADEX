# Design: Web & Mobile Builder Specialization (Phase 3, Step 3)

**Date:** 19 October 2026 · Asia/Dhaka  
**Author:** ADIX Engineering  
**Scope:** Autonomous Web, Android, and iOS project scaffolding, responsive live preview, preflight toolchain diagnostics, build evidence generation, and interactive Projects view integration.

---

## 1. Context & Objectives

In Phase 3, Step 2, ADIX established a secure, sandboxed workspace manager (`%LOCALAPPDATA%/ADIX/workspace/{project_id}`) and an autonomous task queue execution runner (`TaskRunner`) with stage transitions and artifact evidence tracking.

In Phase 3, Step 3, we specialize this autonomous builder system across three primary target platforms requested in `Documatiation.md` §§1, 3, 15:
1. **Web Builder**:
   - Generates fully responsive modern web applications with rich aesthetics (dark mode palettes, glassmorphism, flex/grid layouts, micro-interactions, clean semantic HTML5, CSS3, and JavaScript).
   - Serves live previews through a scoped HTTP endpoint (`GET /api/builders/preview/{project_id}`).
   - Provides responsive viewport toggles (Desktop 100%, Tablet 768px, Mobile 375px) in the frontend `Projects` workspace canvas.
2. **Android Builder**:
   - Scaffolds clean Android/Flutter project structures (`pubspec.yaml`, `android/app/build.gradle`, `MainActivity.kt`).
   - Conducts thorough preflight toolchain diagnostics (`flutter`, `adb`, `java`, `android_sdk`, `gradlew`).
   - Executes real build commands (`gradlew assembleDebug` or `flutter build apk`) when tools are available, or factual preflight reports when tools are missing.
3. **iOS Builder (xtool / WSL)**:
   - Scaffolds SwiftPM-compatible native iOS projects (`Package.swift`, `App.swift`, `ContentView.swift`).
   - Runs xtool/WSL preflight checks (`wsl`, `swift`, `xtool`, Apple Developer Team ID).
   - Truthful capability reporting: strictly reports that Windows does not offer native iOS simulation; physical device tethering is required. Never claims fake build completion when prerequisites are absent.

---

## 2. Architecture & Components

```
+-----------------------------------------------------------------------------------+
|                                  Frontend UI                                      |
|                                                                                   |
|  Projects View:                                                                   |
|   +--------------------+  +--------------------------------+  +----------------+  |
|   | Project Files Rail |  | Canvas:                        |  | Build Evidence |  |
|   |  - index.html      |  |  [Desktop | Tablet | Mobile]   |  |  - Source      |  |
|   |  - styles.css      |  |  +--------------------------+  |  |  - Preflight   |  |
|   |  - app.js          |  |  | Live iframe preview     |  |  |  - Build       |  |
|   |  - manifest.json   |  |  | (GET /preview/{id})      |  |  |  - Runtime     |  |
|   +--------------------+  |  +--------------------------+  |  |  Tool Readiness|  |
|                           +--------------------------------+  +----------------+  |
+-----------------------------------------------------------------------------------+
                                         |
                                         | HTTP /api/builders/...
                                         v
+-----------------------------------------------------------------------------------+
|                               Backend Services                                    |
|                                                                                   |
|  Endpoints:                                                                       |
|   - GET  /api/builders/status          -> Preflight diagnostics across targets     |
|   - GET  /api/builders/projects        -> Lists projects with target & artifacts   |
|   - GET  /api/builders/preview/{id}    -> Serves project's index.html preview      |
|                                                                                   |
|  Builders Module (`backend/adix/builders/`):                                      |
|   - `web.py`: WebBuilder (templates, responsive CSS, preview generator)          |
|   - `android.py`: AndroidBuilder (Flutter/Gradle preflight, scaffolding)          |
|   - `ios.py`: IOSBuilder (xtool/WSL preflight, SwiftPM package generator)         |
|                                                                                   |
|  Integration with TaskRunner:                                                     |
|   - Automatically delegates task execution based on target detection              |
|   - Writes output files into `%LOCALAPPDATA%/ADIX/workspace/{project_id}`        |
|   - Records build evidence in `manifest.json`                                     |
+-----------------------------------------------------------------------------------+
```

---

## 3. Detailed Specifications

### 3.1 Web Builder (`backend/adix/builders/web.py`)
- **Generation Logic**:
  - Semantic HTML5 structure with responsive viewport meta, accessibility tags, and clean layout hierarchy (`header`, `main`, `section`, `footer`).
  - Embedded/linked modern CSS featuring custom color variables, dark theme (`#060D11`, `#0B151B`, `#44DCE2`, `#93A9AF`), grid/flex layouts, glassmorphism card styling, responsive media queries (`max-width: 768px`, `max-width: 480px`).
  - Interactive JS for navigation, modal/drawer actions, interactive buttons, or dynamic cards.
  - Manifest file (`manifest.json`) recording target `"website"`, files created, viewport compatibility, and timestamp.
- **Preview Endpoint**:
  - `GET /api/builders/preview/{project_id}`:
    - Verifies `project_id` safety via `WorkspaceManager.resolve_safe_path()`.
    - Serves `index.html` with Content-Type `text/html; charset=utf-8` and CSP headers ensuring isolation.
    - If relative assets (`styles.css`, `app.js`, images) are linked, served via `GET /api/builders/preview/{project_id}/{asset_path:path}`.

### 3.2 Android Builder (`backend/adix/builders/android.py`)
- **Preflight Diagnostics**:
  - Checks:
    - `flutter`: `shutil.which("flutter")`
    - `adb`: `shutil.which("adb")`
    - `java`: `JAVA_HOME` environment or `shutil.which("java")`
    - `android_sdk`: `ANDROID_HOME` or `%LOCALAPPDATA%\Android\Sdk`
  - Returns `ready: bool`, `details: Dict[str, bool]`, and `missing: List[str]`.
- **Scaffolding**:
  - Creates Flutter or native Gradle structure:
    - `pubspec.yaml`
    - `lib/main.dart`
    - `android/app/build.gradle`
    - `android/app/src/main/kotlin/com/adix/app/MainActivity.kt`
    - `android/app/src/main/AndroidManifest.xml`
- **Build Execution**:
  - If tools are missing, records status `"tools_missing"` with exact missing prerequisites.
  - If tools are detected, executes bounded command (`flutter build apk --debug` or `gradlew assembleDebug`) with 120s timeout and records output in `build_log.txt` and `manifest.json`.

### 3.3 iOS Builder (`backend/adix/builders/ios.py`)
- **Preflight Diagnostics**:
  - Checks:
    - `wsl`: `shutil.which("wsl")`
    - `swift`: execution of `wsl swift --version` (if WSL exists)
    - `xtool`: execution of `wsl xtool --version` (if WSL exists)
    - `apple_team`: environment variable or configuration for Apple Developer Team ID
  - Truthful capability assertion:
    - Windows does NOT support native iOS simulators.
    - Physical device tethering + USB debugging is required for runtime testing.
    - If WSL or xtool is absent, reports truthful prerequisite steps.
- **Scaffolding**:
  - Creates SwiftPM package:
    - `Package.swift` (Swift 5.9+, `.iOS(.v16)`)
    - `Sources/App/App.swift` (`@main struct App: SwiftUI.App`)
    - `Sources/App/ContentView.swift` (Responsive SwiftUI layout)
- **Validation**:
  - Validates Swift package syntax and outputs manifest with preflight diagnostics.

### 3.4 Integration with TaskRunner
- When a task has title/prompt matching web ("website", "portfolio", "landing page", "web app"):
  - Calls `WebBuilder.scaffold_and_build(manager, title, prompt)`.
- When matching android ("android", "apk", "mobile app for android"):
  - Calls `AndroidBuilder.scaffold_and_build(manager, title, prompt)`.
- When matching ios ("ios", "iphone app", "swiftpm"):
  - Calls `IOSBuilder.scaffold_and_build(manager, title, prompt)`.
- Fallback for general code/automation uses the standard task runner engine.

### 3.5 Frontend Projects Workspace Updates
- **Projects View (`frontend/src/views/Projects.tsx`)**:
  - Loads projects from `GET /api/builders/projects` or snapshot tasks.
  - Real Project Files rail listing files in the selected project's workspace.
  - Interactive Canvas:
    - For Website: Live iframe rendering `GET /api/builders/preview/{project_id}`.
    - Viewport controls: Desktop (100%), Tablet (768px), Mobile (375px) with visual device frame.
    - View Code / View Preview toggle button.
    - Open in New Tab action.
  - Evidence Panel:
    - Live tool readiness indicators populated from `/api/builders/status`.
    - Build evidence checklist (`Source`, `Preflight`, `Build`, `Runtime test`).

---

## 4. Security & Safety Boundaries
- **No Path Traversal**: All preview and asset endpoints strictly resolve via `WorkspaceManager.resolve_safe_path()`, rejecting `..` or absolute paths.
- **Preview Isolation**: Preview iframes are served with `sandbox="allow-scripts allow-same-origin"` and isolated cookies.
- **Truthful Status**: Never mock successful APK build or iOS signing if the respective toolchain is missing.

---

## 5. Verification Plan
1. Backend unit tests:
   - `backend/tests/test_builders.py`: verifies WebBuilder, AndroidBuilder, and IOSBuilder generation, preflight diagnostics, and manifest metadata.
   - `backend/tests/test_builder_api.py`: verifies `/api/builders/status`, `/api/builders/projects`, and preview endpoints.
2. Frontend integration tests:
   - `frontend/tests/Projects.test.tsx`: verifies target switching, project loading, responsive viewport toggling, live iframe preview, code viewing, and tool readiness displays.
3. System check:
   - Full pytest run, ruff linting, vitest suite, and vite production build.
