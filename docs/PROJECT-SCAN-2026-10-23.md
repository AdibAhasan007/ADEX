# ADIX: current source reconciliation

**23 October 2026 · Asia/Dhaka.** Requested after further work in Google Antigravity when
Codex usage ended. This report distinguishes earlier implementation, later additions and
remaining requirements. Current source and checks override historical “all complete” claims.

ADIX has progressed substantially: real service adapters, provider architecture and a more
developed interface exist. It remains a personal-assistant prototype with several integration
and authorization defects; it is not yet the fully accepted owner-only Jarvis system.

## Coverage and attribution

- Inventoried/hashed **321 scoped first-party source/config/document files**, including root
  instructions/manifests and reference motion notes. Parsed **157 Python files**, plus the
  embedded Bengali worker source, without importing them. No parse failure was found.
- Traced current intake/Stop, settings/provider routing, builders, speech, jobs, OCR/email,
  media, desktop launcher and packaging paths with relevant tests. This is not a claim that
  every dependency/model/binary line received manual review or a sealed security audit.
- Dependency internals, model weights, generated Rust/PDF.js assets and duplicate bundles
  were not exhaustively reviewed. Private runtime credentials, recordings and biometric
  profiles were not read/copied/reset. Inventory and reproducible probe scripts are under
  `.adix-runtime/scan-2026-10-23/`.
- Git now has **two commits**, `c1921bb` (23 Oct 14:38 +06:00) and `9d497f2` (14:59).
  Before assessment document edits there were 16 modified tracked paths and 42 untracked
  files. Earlier “no Git/no commits” notes are obsolete. These broad initial commits do not
  reconstruct exact Codex-versus-Antigravity authorship; later work is attributed from the
  user's account, handoff and current changes, not inferred from timestamps alone.

## Previously present

The earlier foundation and 21 October assessment already contained:

- React/TypeScript/Vite dashboard, seven main views, futuristic CORE ring and local FastAPI.
- SQLite settings/task/conversation/memory persistence, session/Origin/Host protection.
- Local Ollama/Qwen adapter, local English/Bengali speech assets and diagnostic checks.
- Owner-profile/enrollment/speaker/capture modules, PTT/chat, native adapter scaffolds.
- Basic website/Android/iOS/game templates, workspace/task runner, documents/media/career tools.
- Source launcher, Tauri host scaffold and Codex/Antigravity file-based handoff.

The later Codex visualization unit added the reusable Three.js particle scene, anatomical
CC0 bust data, hair sampling, actual position/normal morphs, PCM output metering, reduced-motion
handling and GPU cleanup. These source modules still exist. Their earlier screenshots/test
results describe that checkpoint, not the current Dashboard behavior below.

## Later additions and their actual implementation depth

| Area | Current addition | Result / remaining acceptance |
|---|---|---|
| Dashboard/HUD | Updated `Dashboard.tsx`, `VoiceRing.tsx`, `Shell.tsx`, styles: callout nodes, hero PTT capsule, language pills, telemetry, high-contrast provider fields | Implemented UI. Some fallback labels/values remain fixed (GPU fallback name, PWR 100% when unavailable); a visual badge is not verification of owner identity. Current browser QA was not rerun in this assessment. |
| Avatar presentation | Added local portrait PNGs and CSS glow/scanlines; Dashboard now supplies `forceMode="core"`; selector CSS hides radios | This changes the earlier three-mode experience. Settings writes a different localStorage key and does not drive Dashboard; face presentation includes a static image, so the original all-particle face requirement is not fully met. |
| Multi-provider AI | Six adapters: Ollama, OpenAI, Gemini, Claude, DeepSeek, custom OpenAI-compatible; settings/cards, router, provider tests/models APIs | Substantial architecture and conversation integration exist. Local-only is the default and cloud options are disabled by default. A reproduced registry/settings defect prevents newly saved custom providers becoming active. No paid/cloud inference performed in this review. |
| Provider credentials/usage | Windows DPAPI provider-key store, masked API responses, token/cost records, daily budgets | Useful implementation. Current tests use controlled SDK/transport fixtures; hardcoded cost tables are estimates. Streaming does not use the same budget/usage enforcement as `generate`. SMTP credentials use a separate plaintext JSON store. |
| Diagnostics | `services/diagnostics.py` and Settings cards | Tool discovery/version code exists. FFmpeg, Flutter, ADB, Rust/Cargo and WSL are on PATH; Tesseract exists in Program Files with `eng`/`ben` data even though not on PATH. Tool presence does not establish successful device builds or OCR accuracy. |
| Startup preferences | `services/startup.py`, registry setter and `/api/system/startup`, Settings controls | Registry configuration is implemented. Background/minimized/listening preferences are not a completed tray/startup lifecycle: launcher does not forward those flags and runner only accepts `--no-browser`. |
| Dictation | Active-window checks and SendInput adapters; sensitive-title keyword blocking added | Native typing code exists; the newly added `services/dictation.py` is not the manager imported by the active app. Active routes still need owner utterance/action binding and robust target protection. No real text injection performed. |
| OCR | Tesseract image/PDF extraction, upload/extract API and LocalFiles UI | Implemented plumbing, bilingual assets present. Tests mock extraction; no scanned-document acceptance trial here. PDF parse failure can still be packaged as `success: true` with error text. |
| Email | SMTP config/draft/send APIs, direct-send UI confirmation checkbox | Transport and confirmation path exist; no message sent. SMTP password persists unencrypted, and direct send has session/boolean confirmation rather than required owner-utterance authorization. |
| Live data / vision | Open-Meteo, exchange/gold/search adapters; validated image payloads and honest 503 on vision failure | Real external adapter code replaces several previous canned paths. Tests are controlled; no live market/weather accuracy or actual camera/screen AI session was measured. |
| Media | Upload/probe/transform/download APIs wired to LocalFiles and FFmpeg specialist | Basic transformation flow is connected. Full autonomous creative video editing remains beyond these operations; no new real export/hardware trial performed here. |
| Jobs | Arbeitnow live-role fetch plus career-page crawling | A real source was added, but default CV matching still uses `CURATED_ROLES`. Listing endpoint mixes live and curated roles; arbitrary company career discovery, freshness and reliable CV/PDF matching remain incomplete. |
| Skills | AST-based expression/tool execution, step piping and history | Executor exists with tests. This is a bounded tool registry, not arbitrary safe autonomous PC operation. |
| Python projects | Ollama attempt and generated files/tests in runner | Uses hardcoded `qwen2.5:latest`, not configured Qwen3.5/router; failures fall back to generic calculation code. A self-generated passing test does not prove the requested project was built. |
| Website/games | Active template builders; new `tasks/game_builder.py` with three playable presets | Preset/template generation is useful. New task-specific game/Android/iOS modules are not imported into the main runner; arbitrary requested web/apps/games and repair loops are unfinished. |
| Android/iOS | New toolchain/scaffold/build helper modules; active Android detection improved | APK/device acceptance remains unproven. Current iOS helper truthfully reports Windows blocked; no integrated Windows/xtool/iPhone build/install pipeline exists. |
| Packaging | Icons/Cargo metadata, 9,018,318-byte ZIP and **129,332,090-byte installer EXE** now exist | New real artifacts, improving the 21 Oct state. They have not been installed/tested here. ZIP lacks Python, Voice runtime and native ADIX EXE; installer script copies `.venv` but not isolated Voice/model runtime. Tauri remains a source host, not a proven bundled native assistant. |

## Confirmed gaps to address next

### 1. Owner-only command intake remains incomplete

`backend/adix/app.py:807` grants voice interaction to typed text/attachments on enrollment
alone. An isolated probe returned **HTTP 200 with zero speaker-verification calls**, without
audio or receipt. Several direct mutation/tool routes likewise rely on the session token.
This conflicts with the product's owner-voice-only requirement.

There is a real improvement: `owner/verifier.py:377` now consumes successful receipts, and
`app.py:1721` limits the dictation test header to an explicit test flag (default false).
However, receipts still bind only request ID/time/result, not the executed client text/purpose;
command transcription still comes from browser/client input. No real owner/non-owner security
acceptance or per-utterance backend-owned command pipeline has been established.

### 2. Physical Stop and task cancellation still need repair

`frontend/src/views/Dashboard.tsx:188` awaits `handlePttEnd()` before `stop_all`; that handler
submits the current recording. Stopping must discard it. Late microphone permission/recording
cleanup also needs a unified abort path. Runner cancellation (`tasks/runner.py:63`) changes task
state, but later stages can still complete/write results (`:141`), and execution is serial (`:76`).
General bounded subprocess cancellation and concurrent task scheduling remain unfinished.

### 3. New provider settings do not fully control the running registry

The app creates its own settings manager (`app.py:235`), while registry reload uses a cached
global settings manager (`ai/provider_registry.py:64`). An isolated probe saved a custom
provider with **HTTP 200**, but it was **absent from the active registry** afterwards. Settings,
credentials and registry ownership must be unified and covered by an actual save→use test.
`ModelRouter.stream` also bypasses the generate path's budget and usage checks.

Clean setup has another gap: code imports `openai`, `anthropic`, `PIL` and `pypdf`, which are
present in this existing environment but missing from both `requirements-lock.txt` and
`pyproject.toml`. A copied or fresh environment is not reproducible from current manifests.

### 4. Wake-word detection is not yet a reliable acoustic keyword detector

The new PCM energy/spectral path is real signal processing, but `speech/wakeword.py:202`
labels sufficiently strong voice-band energy as the phrase “adix”. A synthetic **440Hz tone
was reported as detected ADIX**. Its attempted STT call also references `transcribe_pcm`,
where `LocalTranscriber` exposes `transcribe` (`speech/engines.py:116`). Build/test a real local
keyword/transcription pipeline and keep owner verification separate from activation.

### 5. Avatar selection and original 3D requirement have regressed

Dashboard forces initial CORE (`Dashboard.tsx:882`); selector is `display:none !important`
(`visualization.css:221`). Settings stores `adix_avatar_mode` (`Settings.tsx:1075`), whereas
the component reads `adix.visual-mode.v1` (`AgentVisualization.tsx:8`). Nothing connects them.
The female/male visual layer now loads PNG portraits (`AgentVisualization.tsx:223`), overlaid
with 3D particles; that is different from a face built entirely from particles. Decide from the
user's latest visual preference before restoring/changing this behavior; this audit changed none.

### 6. Bengali syntax improved; worker bounds remain incomplete

The previously broken embedded worker now parses successfully. This is confirmed progress.
Its persistent spawn still omits `-S` and blocks on `stdout.readline()` inside a nominal timeout
(`speech/bengali_service.py:100–119`); synthesis has similar blocking reads. Existing isolated
one-shot worker checks do not prove warm-worker cancellation/latency. Approved voices and
separate Voice environment were preserved, not re-enrolled or benchmarked here.

### 7. Complete the tool/product acceptance chain

Connect new builder helpers to the actual runner, use configured model routing, replace generic
fallback completion with honest setup/failure states, and validate outputs against the requested
requirements. Finish live CV matching, real media/OCR/email acceptance, safe desktop boundaries,
startup/tray lifecycle and clean-machine installer validation. Keep background job monitoring,
auto-apply and required paid services outside the current authorized defaults.

## Fresh verification and limits

| Check | Observed result |
|---|---|
| Frontend tests | **139 passed**, 24 files, exit 0 |
| Frontend TypeScript + Vite | Passed, 1602 modules; bundle written to isolated review directory |
| Backend selected tests | **123 passed**, 20 files, 49.97s, exit 0 |
| Full backend collection | **325 tests collected**; full native suite was not executed |
| Backend + packaging Ruff | Passed |
| Extended Ruff including scripts | 3 existing style findings: import ordering in two setup/evaluation scripts and nested `with` in setup-local-ai |
| Python/embedded-worker parsing | 157 outer Python files and Bengali worker parsed; no syntax failure |
| Owner / provider / wake probes | Reproduced the three gaps above; final probe run exit 0 |

Selected backend tests ran with temporary per-process LOCALAPPDATA/APPDATA, no cloud keys,
offline model flags, and native startup-registry writes/hotkey listeners replaced at their
boundaries. The final guarded run also replaces native screen capture with a synthetic image.
Some existing phase2 API tests otherwise write real global SMTP/startup configuration;
running a raw full suite against a personal workstation is not isolated acceptance evidence.
The first targeted run included an existing screen-vision test which captured the desktop
locally in memory before returning a mocked AI result. This was an audit isolation mistake;
the image was not uploaded to a model/cloud service or saved by the capture routine. Screen
capture is now guarded in the review harness; the repeated targeted run passed all 123 tests
in 49.97s. Real
microphone/injection, email send, cloud API, Android/iPhone install and installer execution
were excluded. Synthetic signals are fixtures, not measured FAR/FRR.

Legacy JSDOM media play/pause warnings remain. Vite warns about a 916.85KB lazy particle chunk;
the review outDir warning simply records a deliberately separate, non-emptied build folder.
No warning suppression, dependency install, product-source repair or deployment was performed.
No ADIX listener was observed on 8765/5173 at assessment start; no service was restarted.

## Continuation order

1. Restore backend-owned owner-utterance/action authorization across intake/tools; remove enrollment-only grants.
2. Repair Stop/discard, device cleanup and bounded task/worker cancellation.
3. Unify provider settings/registry/credentials, pin missing dependencies and align budget enforcement.
4. Finish real acoustic activation and bounded Bengali worker behavior with honest hardware trials.
5. Resolve avatar selection/presentation from the latest preference; connect builders/jobs and verify real outputs.
6. Validate startup/tray and installer on an isolated clean machine before calling the assistant production-ready.

This assessment changes documentation and local review artifacts only. Preserve all newer
Antigravity source changes; do not replace the project or replay old setup/enrollment steps.
