## Latest checkpoint - voice runtime worker isolation

- Reproduced the reported `recognition_evidence_mismatch` against the older
  active HTTP listener while direct `.venv` recognition and router validation
  passed.
- Process inspection showed the active listener was under an inherited
  multi-worker Uvicorn supervisor: the listener worker used system Python,
  while the project `.venv` owns the pinned `faster-whisper` runtime. A direct
  system-Python recognition check confirmed `faster-whisper` and
  `ctranslate2` were unavailable there.
- Hardened `scripts/run.py` to force one worker and disable reload, preventing
  `WEB_CONCURRENCY` or another hosting environment setting from creating an
  ADEX worker with a different interpreter/runtime state.
- Added a launcher regression assertion for `workers == 1` and `reload is
  False`.
- Verification:
  - launcher regression: **2 passed**;
  - voice recognition/error tests: **31 passed**;
  - recognition provider/integration tests: **81 passed**;
  - Ruff and Python compilation for changed launcher/test files: **passed**;
  - fresh single-worker `.venv` HTTP server on port 8766: valid synthetic WAV
    completed with HTTP 200 and a transcript.
- The old listener on port 8765 was intentionally not stopped by this repair.
  It must be restarted from the updated launcher before real phone/microphone
  acceptance; no evidence validator was bypassed.

Exact next action: stop the stale ADEX listener using the normal user-owned
launcher flow, restart with `.venv\Scripts\python.exe scripts\run.py
--no-browser`, confirm only the corrected single-worker runtime owns port 8765,
then repeat a real Bengali/English microphone and phone voice round trip.

## Latest checkpoint - live phone sync, voice, and mobile companion redesign

- Added backward-compatible `conversation.source` persistence (`pc` or `phone`).
  Existing SQLite databases migrate the column to `pc`; phone-origin owner and
  assistant messages now remain identifiable in the desktop snapshot and remote
  timeline.
- Added authenticated `/api/remote/sync` and `/api/remote/voice` contracts.
  Remote requests expose bounded activity state (`phone_text`/`phone_voice`) and
  return the latest conversation slice plus the existing assistant audio URL.
- Reused the existing validated WAV/PCM conversation path for phone microphone
  input. The companion converts browser WebM recordings to WAV before submission,
  then fetches response audio with the device token and plays it through a Blob
  URL; long-lived tokens are not placed in audio URLs.
- Replaced the sparse companion page with an ADEX-branded responsive mobile
  dashboard: connection state, persona/AI/voice metadata, conversation timeline,
  phone microphone button, response playback, push setup, and safe controls.
  Companion sync is now approximately 1.8 seconds instead of 15 seconds.
- Added a PC dashboard phone-activity banner and `PHONE` message source pills.
- Added regression coverage for token-protected sync and phone-origin
  persistence.
- Verification:
  - Remote companion tests: **5 passed**.
  - Remote/conversation/voice regression set: **32 passed**.
  - Backend Ruff: **passed**.
  - Frontend tests: **293 passed across 41 files**.
  - Frontend production build: **passed**.
- Not yet accepted: real Android/iPhone microphone permission, Bengali
  recognition quality, phone audio playback on both platforms, background push,
  reconnect after PC restart, and installed/clean-Windows release acceptance.

Exact next action: use the verified Tailscale URL on one Android and one iPhone,
pair each device, test text and voice round trips, confirm `PHONE` activity on the
PC dashboard, then test reconnect, Stop/Mute, audio playback, and Web Push.

## Latest checkpoint - Tailscale private HTTPS path

- Added an explicit `scripts/start-tailscale.ps1` operator path. It requires an
  already-installed and authenticated Tailscale client, reads the machine
  MagicDNS name from `tailscale status --json`, starts ADEX on loopback only,
  and configures `tailscale serve --bg --https=443 http://127.0.0.1:8765`.
- The script never invokes Tailscale Funnel, never binds ADEX to `0.0.0.0`,
  and disables Serve on normal shutdown unless `-KeepServe` is explicitly
  supplied. `scripts/stop-tailscale.ps1` is available for that explicit
  persistent-Serve case.
- Added exact trusted-host/origin configuration for the reported Tailscale
  hostname. The backend no longer needs a wildcard TrustedHost setting for
  private HTTPS mode; remote browser origin is allowlisted as
  `https://<machine>.ts.net`.
- Added a regression test covering the Tailscale host/origin allowlist and
  rejection of an untrusted Host header.
- README now documents PC setup, Android Chrome/Add to Home Screen, iPhone
  Safari/Add to Home Screen, iOS 16.4+ Web Push requirements, ACL/firewall
  checks, and Serve shutdown.
- Initial environment fact: `tailscale.exe` was not installed or on PATH, so
  Serve was not started during the first code check. Windows Firewall profiles
  are enabled; no ADEX inbound firewall rule was added.
- Tailscale was then installed from the official `Tailscale.Tailscale` winget
  package (version 1.104.4). The Windows service is running and the user has
  signed in; MagicDNS reports `adib.tailbcd815.ts.net`.
- Tailscale Serve was enabled for the tailnet and verified:
  `https://adib.tailbcd815.ts.net/` proxies to `http://127.0.0.1:8765`.
  A GET to `/remote` returned HTTP 200. The ADEX listener remains bound only
  to `127.0.0.1:8765`; no Funnel, public port forwarding, or ADEX inbound
  firewall rule was added.
- Generated `.adix_data\web-push.env` locally with VAPID configuration. The
  private file is outside source control and must remain private.
- Hardened `scripts/start-tailscale.ps1` so it finds the standard Windows
  install path when PATH is stale and rejects an occupied port before the
  readiness probe. This fixes a stale-process lifecycle race found during
  Serve activation.
- Verification:
  - `backend/tests/test_remote_companion.py`: **4 passed**.
  - Ruff on changed remote/launcher Python files: **passed**.
  - Tailscale PowerShell parse checks: **passed**.
  - Private HTTPS `/remote` probe: **HTTP 200**.
- Still required: install/sign in to Tailscale on the Android and iPhone
  devices, perform real pairing, background Web Push, notification click
  through, token revocation, and PC restart recovery. Gmail App Password,
  clean-Windows installer, real microphone/noise, Bengali voice quality,
  Docker worker, Tauri lifecycle, and remaining production acceptance items
  are also still open.

Exact next action: on each real phone, install/sign in to Tailscale, open
`https://adib.tailbcd815.ts.net/remote`, pair with a one-time code from ADEX
Settings, then complete the documented notification and reconnect matrix.

## Latest checkpoint - PWA push subscription path

- Added `/remote-manifest.json` and a scoped `/remote/sw.js` service worker.
  The worker is limited to the companion path and handles push notifications and
  notification clicks without intercepting the main dashboard.
- Added remote push configuration and subscription routes. Subscriptions remain
  device-authenticated and are stored by endpoint with the existing revocation
  path. Browser push endpoints must use HTTPS (localhost is allowed for local
  development).
- Added a companion button to request notification permission, register the
  service worker, fetch the VAPID public key, and persist the browser
  subscription. Missing VAPID configuration and unsupported browsers are shown
  explicitly instead of pretending push is enabled.
- Added `pywebpush==2.5.0` and its pinned lock dependencies. Push transport
  failures are logged and do not break notification persistence; expired
  subscriptions are revoked on 404/410 responses.
- Added `scripts/configure-web-push.py`, which writes private VAPID settings to
  `.adix_data/web-push.env`; `scripts/run.py` loads only the three allowlisted
  Web Push variables and never overrides explicitly supplied environment values.
- Verification:
  - PWA/remote focused tests: **3 passed**.
  - Ruff on all changed Python files: **passed**.
  - Python compilation for all changed Python files: **passed**.
  - VAPID generation smoke test: **passed**.
  - `pip check` still reports the pre-existing unrelated `browser-use`/`click`
    mismatch; no new Web Push dependency conflict was reported.
- Still unfinished: HTTPS/private VPN or secure relay, real phone pairing,
  background push delivery, and notification-click acceptance. The current LAN
  HTTP mode supports pairing and polling but cannot establish browser Push
  subscriptions.

Exact next action: configure a private HTTPS path (preferably a VPN/overlay),
run the companion on a real phone, enable notifications, and record pairing,
background push, click-through, token revocation, and PC-restart evidence.

## Latest checkpoint - secure phone companion LAN MVP

- Added persistent one-time phone pairing records, hashed revocable device
  tokens, expiry checks, last-seen tracking, and a bounded remote notification
  store in SQLite.
- Added `/remote` mobile companion page and remote API routes for:
  - limited PC/AI/voice/task status;
  - safe text questions through the existing conversation service;
  - physical-policy-compatible mute, stop, and stop-all;
  - notification polling and read acknowledgement.
- Pairing creation is protected by the existing local session plus Windows
  identity boundary. Exchange consumes a ten-character code exactly once.
  Remote tokens never replace the local session token and arbitrary shell,
  keyboard/mouse, unmute, email, spending, publishing, and other external
  effects remain unavailable.
- Added `scripts/run.py --lan` as an explicit LAN-only binding mode and added
  the pairing controls to Settings → System & Diagnostics. The service remains
  loopback-only by default.
- Verification:
  - Remote/API security tests: **48 passed** (including 2 new companion tests).
  - Full backend suite after the implementation: **2,219 passed, 7 skipped**.
  - Ruff on changed backend files: **passed**.
  - Frontend production build: **passed**.
  - Pylance syntax checks: **no errors** for all changed Python files.
- LAN mode is not an internet relay. Public away-from-home control, TLS relay or
  private VPN, push notifications, and real-phone acceptance remain unfinished.

Exact next action: run `scripts/run.py --lan --no-browser`, pair a real phone on
the same trusted Wi-Fi, and record browser/Stop/Mute/status evidence. Only after
that acceptance should a separately designed internet relay be considered.

## Latest checkpoint - Gmail browser compose handoff

- Added an explicit `gmail_web` email method so the document email flow no
  longer relies on `mailto:` when the user wants Gmail. The existing
  `mailto` action still opens the Windows default mail client, which may be
  Outlook.
- The new Documents action opens a browser window, requests a validated Gmail
  compose URL from the backend, and navigates that window to Gmail with the
  recipient, subject, and body prefilled. It never sends automatically; the
  user must review and press Send in Gmail.
- SMTP direct delivery remains separate, TLS-enabled, and protected by the
  existing explicit confirmation/security gates.
- Verification:
  - Email API and Gmail URL tests: **11 passed**.
  - Frontend LocalFiles tests: **23 passed**.
  - Ruff on changed email files and API code: **passed**.
- No credential, App Password, or personal message content was added to the
  repository.

Exact next action: run the frontend production build, then configure Gmail
locally through Settings and perform an explicitly approved real test send if
the user wants delivery acceptance.

## Latest checkpoint - lifecycle regression hardening

- Fixed physical `stop_all` handling for a queued task that the background poller
  can transition to `blocked` before the control request persists cancellation.
  The all-task stop scope now includes non-terminal blocked work, so a physical
  stop cannot leave that pending task behind after reporting success.
- The event-loop-aware owner-enrollment cancellation change is verified against
  the cross-loop cleanup regression.
- Verification completed after the latest patches:
  - Stop-all and enrollment lifecycle regressions: **15 passed**.
  - Owner receipt-binding tests: **4 passed**.
  - Source-audit lifecycle tests: **9 passed**.
  - Speaker-worker lifecycle tests: **13 passed**.
  - Focused backend regression set: **61 passed**.
- Previously completed verification remains valid: frontend **293 passed across
  41 files**, packaging **21 passed**, Ruff passed, frontend production build
  passed, native release build passed, and the Windows source ZIP was created
  successfully.
- Final full backend verification after the lifecycle patch: **2,216 passed,
  7 skipped** in 833.74 seconds. The previously observed timing-sensitive
  lifecycle failures did not recur.
- Production acceptance remains open and must not be overstated: real
  microphone/noise and Bengali listening review, Docker-backed build-worker and
  generated-project browser acceptance, full agency delivery/invoice-draft
  acceptance, exact external-payload approval/reconciliation, full Tauri
  lifecycle testing, clean-Windows install/repair/upgrade/uninstall and
  installed-EXE acceptance, signing, and Gmail App Password delivery.

Exact next action: when the required environments are available, compile the
Inno installer, execute the clean-Windows acceptance matrix, and configure
Gmail locally for an explicitly approved test message. Backend code-level
verification is now complete.

## Latest checkpoint - packaged launcher alignment

- Fixed `scripts/start.ps1` so installed Start Menu/portable launches select
  `runtime/python/python.exe` first, then the developer `.venv`, then a system
  `python.exe` fallback. This aligns the script launcher with the native desktop
  runtime lookup and removes the installed-copy dependency on a source `.venv`.
- Added a packaging regression assertion for the packaged launcher ladder.
- Removed `skipifsilent` from the required private-runtime Inno step so silent
  installation cannot finish with the core Python runtime absent. Optional Local AI
  setup remains suppressed for silent installs.
- Verification completed:
  - PowerShell parser: passed.
  - Adaptive bootstrapper `-CheckOnly`: passed; detected Python `3.12.10` and
    recommended profile `balanced-cpu`.
  - Distribution regression suite: **18 passed**.
  - Ruff on the changed launcher source: passed.
  - Git diff formatting check: passed.
- No local private-runtime installation was executed; the developer environment was
  not mutated.
- Inno Setup `ISCC.exe` and WiX `wix.exe` are both unavailable on this machine, so
  no installer EXE has been compiled and no clean-Windows installation acceptance
  exists yet.

Exact next action: compile the Inno package on a Windows machine with Inno Setup
available, then execute install/launch/repair/upgrade/uninstall tests in a clean
Windows environment and record actual results before making a production-ready claim.

## Latest checkpoint - installer visual design preview

- Added a standalone, non-production visual prototype at
  `installer-design/adix-installer-preview.html`. It does not change the existing
  installer or application runtime.
- The preview follows the existing ADIX visual system: dark navy panels, cyan
  accents, technical monospace labels, ADEX/MIMI bilingual messaging, local-first
  privacy copy, and explicit optional component states.
- The prototype includes interactive Welcome, System Check, Components, Install
  Progress, and Complete screens. The component screen makes Ollama, bilingual
  voice assets, advanced Bengali CUDA voice, and FFmpeg independently selectable.
- Added a standalone `installer-design/adex-logo.svg` concept: a geometric cyan A
  with a refined shield frame and neural circuit nodes, used in the preview brand
  mark and hero. The logo was polished after visual review so the A remains legible
  at both icon and hero sizes.
- Removed the gold orbit after user review. The current concept uses cyan, blue, and
  violet neural/circuit connections with small nodes around the A, so the mark reads
  as intelligent software rather than a decorative badge.
- Added a hardware-aware AI recommendation screen to the preview. It shows detected
  RAM, GPU/VRAM, CPU, and free storage before component selection, recommends a
  verified local model profile, shows estimated download size, and keeps cloud
  fallback explicitly off.
- Browser validation completed from the local file preview: all screens rendered and
  navigation worked through Welcome -> System Check -> AI Recommendation ->
  Components -> Install -> Complete. The recommendation screen was also
  screenshot-checked.
- This is a design preview only. It is not evidence that the current Inno Setup
  package is self-contained, signed, clean-Windows tested, or production-ready.

The first functional installer unit is now present: root
`adix-installer-manifest.json` pins the Ollama release and runtime SHA-256, while
`scripts/adix-bootstrapper.ps1` performs a read-only hardware scan or an explicit
online setup. It detects Windows architecture, RAM, CPU, GPU/VRAM and free storage,
selects a safe balanced/core-only profile, reuses an already reachable local Ollama
service, otherwise downloads the pinned archive with resume support, verifies its
SHA-256, extracts with traversal checks, and optionally pulls the selected local model.
The Inno task is wired as an unchecked optional component so local AI is never silently
enabled. Check-only validation passed on this Windows machine and the packaging
regression suite passed (18 tests).
The native desktop host now searches the packaged
`runtime/python/python.exe` before the developer `.venv`, and the launcher only forces
the workspace `.adix_data` root when that directory actually exists. An installed
payload can therefore fall back to the Windows `%LOCALAPPDATA%\ADIX` data-root
contract instead of trying to write application state beside the installed files.

This is not yet a self-contained clean-PC installer: the current Inno payload still
requires the source Python/Node setup path, the WiX Burn toolchain is not installed,
and model registry digests/signing plus installed-EXE acceptance remain open.

The next installer unit is now implemented in the same manifest/bootstrapper boundary:
the manifest pins the official Python 3.12.10 Windows x64 installer and SHA-256, while
the bootstrapper installs it privately under the application payload without changing
PATH, restores the locked backend dependencies, and exits before Ollama/model setup
unless the optional Local AI task is selected. The Inno installer now runs this core
runtime step unconditionally and keeps Ollama/model setup optional. Node.js is no longer
required by the installed payload because the frontend is already staged as a build.
The normal `Start-ADIX.cmd` path now uses the same packaged-runtime ladder as the native
host, so the Start Menu shortcut does not incorrectly require a developer `.venv`.

This still needs a real installer compilation and clean-Windows acceptance. The current
machine has neither ISCC.exe nor WiX, and executing the new core install path was not
performed in the developer workspace because it would change the local runtime and
download the full dependency lock. Upgrade/repair/uninstall, signing, and installed-EXE
acceptance remain open.

Exact next action: compile the Inno installer on a machine with Inno Setup, execute it
in a clean Windows environment, then test launch, repair, upgrade, uninstall and data
preservation before claiming production readiness.

User approved the installer visual direction and asked whether prerequisites shown in
the design will download online in real time. The future installer policy is:
the bootstrapper downloads missing prerequisites and selected optional components
through HTTPS during setup, using a pinned/signed release manifest, expected sizes,
SHA-256 verification, resumable downloads, visible progress, and explicit retry
errors. The current HTML preview is only visual and does not perform downloads.

## Latest checkpoint - runtime readiness evidence and current blockers

- Full frontend verification after the `App.tsx` lazy-loading change: **293 tests passed
  across 41 files**. The production build passed with the initial JavaScript bundle reduced
  from approximately 584 KB to approximately 412 KB; the previous initial-chunk warning is
  no longer emitted.
- Focused backend workflow and voice regression verification: **128 tests passed**.
  Backend Ruff passed. These checks cover agency/command boundaries and the local speech
  worker timeout fix.
- Source-browser smoke passed for backend reconnect, local-only mode, ADEX voice readiness,
  typed Conversation input, generated response, response playback controls, and persisted
  conversation history.
- Fixed public build-worker qualification was attempted with the public source-audit
  fixtures, but stopped before execution because `docker info` could not reach the
  `desktop-linux` daemon. Docker Desktop is installed per-user, but startup remains blocked
  by the observed backend-binary/registry-key path mismatch. No isolation guard was weakened.
- The saved SMTP configuration is still `smtp.office365.com:587` / `adix@example.com`.
  No message was sent. Gmail delivery still requires local entry of the correct
  `smtp.gmail.com:587`, `pranto7@gmail.com`, TLS, and Google App Password values, followed
  by an explicitly approved test send.

The remaining production-readiness gaps are real microphone/background-noise acceptance,
subjective Bengali pronunciation/speed/naturalness review, Docker-backed worker and
generated-project browser acceptance, complete brief-to-delivery/invoice-draft behavior,
exact-payload approval/reconciliation, full Tauri lifecycle testing, clean-Windows installed
EXE acceptance, and Gmail delivery. Do not claim 100% production readiness from source tests,
source ZIP packaging, or a source-mode browser smoke alone.

Exact next action: keep the source app available for user-operated Live Voice and voice
audition checks; separately repair Docker Desktop or provide a working Docker daemon, then
rerun the fixed public worker qualification. Configure Gmail only through the local Settings
form and send only after the user confirms the visible settings.

## Full project scan — current state and remaining work

The current source tree, runtime, browser War Room, API routes, and canonical checks were
reviewed on 1 November 2026. This scan supersedes older checkpoint counts where they
conflict with the actual current tree.

Current source footprint:

- Backend: 163 Python files / 44,821 lines under `backend/adix`; 161 Python test files /
  25,373 lines under `backend/tests`.
- Frontend: 46 TypeScript/TSX source files / 25,512 lines and 42 test files /
  6,285 lines.
- Native desktop: 1 Rust source file / 846 lines.
- Scripts: 20 Python files / 2,509 lines.
- Backend exposes 155 registered API routes from the current `create_app()` source.
- The worktree remains heavily dirty: approximately 118 tracked files changed and 270
  untracked files. No reset, cleanup, staging, commit, or push was performed.

Verified implemented areas:

- ADEX/MIMI bilingual dashboard, persona switching, typed Conversation composer, response
  playback, local/cloud/hybrid routing, Ollama `qwen3.5:4b`, and persisted task history.
- Routine voice interaction no longer requires owner enrollment or pinned speaker matching;
  backend recognition/transcription validation, local session protection, and physical
  Stop/mute remain active. Dictation and other high-impact routes retain separate
  authorization.
- Adaptive voice gating, Bengali G2P/IPA normalization, local Tapan/Rashmi routing,
  bounded playback re-arm, and conversation speaking-text synchronization are implemented.
- The Virtual Office is now a live, persisted bounded worker runtime for all 25 departments.
  The latest cycle created 25 work items, with 16 completed and 9 approval-gated; no
  external side effect was executed. Browser smoke showed 25/25 workers online.

Current verification:

- Frontend: 293 tests passed across 41 files; production build passed. After lazy loading
  heavy non-primary views, the initial JavaScript bundle is approximately 412 KB (down from
  approximately 584 KB) and the initial-chunk warning is cleared.
- Backend Ruff passed.
- Full isolated backend suite: 2,220 passed, 7 skipped.
- Focused SMTP/email tests: 9 passed.
- Native desktop `cargo check`: passed.
- Current-source Windows ZIP packaging: passed (`dist/ADIX-v0.3.0-Windows-x64.zip`,
  20.17 MB).
- Live `/api/session` and `/api/snapshot` returned 200; local-only mode and Ollama were
  available during the scan.
- Live `/api/builders/worker/status` returned `runtime_unavailable` with
  `execution_allowed=false` and `acceptance=not_run`; metadata inspection passed, but
  constrained build-worker execution remains intentionally locked.
- Live `/api/agency/briefs` returned one persisted brief. The current enterprise work
  history contains one approval-gated smoke item; the 25-worker cycle evidence remains
  recorded in the earlier live-verification checkpoint below.

Previously reported backend regressions are resolved or reconciled:

- The persisted `stop_all` behavior was verified by the focused backend regression group.
- Routine voice tests now inject deterministic recognition/generation fixtures and no longer
  depend on local ASR/Ollama availability.
- Receipt-binding behavior is covered without weakening dictation authorization.
- A stale persona API expectation was aligned with the explicit `setup_required` -> HTTP 503
  contract; the full isolated backend suite is green.

Documentation drift found:

- `docs/ADEX-CAPABILITIES.md` and the older README planning paragraph previously described
  the Virtual Office and 25-department runtime as planned; both were reconciled in this
  checkpoint while preserving the historical evidence.
- The worker UI now labels current `worker.status === "blocked"` separately from cumulative
  `blocked_count` approval-gated work.

Remaining product/release work:

- Real user-operated microphone/ASR/noise checks and subjective Bengali listening checks.
- Constrained build-worker live acceptance, browser/behavior verification of generated
  projects, and the complete client-brief-to-delivery/invoice-draft path.
- Exact-payload approval/reconciliation for future external effects; no payments,
  transfers, outreach, publishing, recruiting, auto-apply, or background monitoring is
  authorized by the current bounded runtime.
- Tauri runtime lifecycle testing and clean-Windows installation/runtime acceptance remain
  open. Native compilation and current-source ZIP packaging have passed. Frontend chunk-size
  optimization is complete, but full release acceptance is not.

Exact next action: perform user-operated microphone/Bengali listening acceptance and, if
desired, configure SMTP locally with an app password before an explicitly approved test
send. A requested Gmail test was not sent because the saved runtime configuration still
reported `smtp.office365.com:587` / `adix@example.com`; no email was transmitted through
the mismatched provider. Do not claim clean-Windows or installed-EXE acceptance from this
machine.

## Verification checkpoint — ordinary voice transcription bias removed

- Updated `backend/adix/speech/recognition_worker.py` so ordinary Hold/Click to Speak and
  Live Voice requests no longer pass a persona/wake-word-heavy Whisper `initial_prompt`.
  The previous prompt could contaminate clear speech with repeated ADEX/MIMI-like words.
- Updated the HTTP 503 `worker_failed` message to tell the user to stop concurrent speech
  checks/local AI work, wait, retry, and refresh Voice diagnostics if the worker stops
  before returning a transcript.
- Focused backend voice group: **56 passed**.
- Focused frontend voice interaction test: **8 passed**.
- Real microphone/noise acceptance and subjective Bengali listening acceptance remain open;
  this source change is not evidence that every physical microphone or noisy room works.

Exact next action: use a short real Bengali and English recording through both Hold/Click to
Speak and Live Voice, then configure Gmail locally with `smtp.gmail.com:587`,
`pranto7@gmail.com`, TLS, and a Google App Password before an explicitly approved test send.

## Verification checkpoint — fresh full project scan

The current source tree and live source-mode application were rescanned after the prior
checkpoint. The full isolated backend rerun completed with **2,220 passed and 7 skipped**
in 315.13 seconds. The frontend baseline remains **293 passed across 41 test files**,
the production build passed, native `cargo check` passed, and the current-source Windows
ZIP was generated successfully.

Live checks during this scan returned HTTP 200 for session, snapshot, AI settings, worker
metadata, agency briefs, and enterprise work routes. The snapshot reported `voice=ready`
and `engine_mode=local_only`; Ollama exposed `qwen3.5:4b`. The live identity status was
`checking` because the native Windows identity dialog was still awaiting completion or
cancellation. This is not a failure of routine voice availability, but it does mean the
protected Windows-identity acceptance gate was not completed in this scan.

The source audit also confirmed that the current route count is **155**, superseding the
older approximate 143-route note above historical checkpoints. Current source footprint
counts exclude Python bytecode and are intended for scope tracking, not release sizing.

## Verification checkpoint — live 25-worker War Room smoke completed

The updated source listener was verified at `http://127.0.0.1:8765` and is serving the
new enterprise worker runtime rather than the older process.

Live API smoke:

- `GET /api/enterprise/workers`: **200**, authenticated local session, **25 departments**
  reported with `runtime="bounded_persisted_workers"`.
- `POST /api/enterprise/cycle`: **200**, created one bounded work item for each of the
  25 departments.
- After a short wait, `GET /api/enterprise/work?limit=30` reported **25 work items**:
  **16 completed** and **9 approval-gated**. No external side effects were performed.
- `GET /api/enterprise/handoffs?limit=30` reported **24 handoffs** for the cycle.

Browser smoke:

- The War Room loaded successfully after the normal initial bootstrap delay.
- The UI displayed **25/25 WORKERS ONLINE**, **25/25 bounded workers**, **0 working**,
  **9 approval-gated**, and **16 completed**.
- The **Run bounded enterprise cycle** control was visible and enabled.

Isolated regression checks:

- `backend/tests/test_task_api.py::test_list_and_get_tasks`: **passed**.
- `backend/tests/test_conversation_interaction.py::test_voice_interaction_does_not_require_owner_enrollment`:
  reproduced the existing synthetic transcription timeout as **504** when run twice in
  isolation. This is unrelated to the department worker changes and remains unresolved;
  no production change was made.

Exact next action: if desired, investigate the isolated synthetic transcription timeout
separately; otherwise the bounded worker implementation is live-verified and ready for
user review. Do not interpret the browser smoke as proof of unrestricted autonomous
external actions.

## Latest checkpoint — Bounded 25-department autonomous worker runtime

This implementation unit turns the Virtual Office department roster into a real,
persisted worker runtime. Each of the 25 departments now has a backend-owned definition,
an asyncio scheduler loop, durable work records, heartbeats, completion/blocked/failed
counts, cancellation, and handoff evidence. The scheduler uses bounded local work
execution and does not create unbounded model calls or permanently-running external agents.

Changed files:

- `backend/adix/enterprise/department_workers.py`: 25-department registry, durable schema,
  bounded queue claiming, worker lifecycle, enterprise cycles, approval gates, cancellation,
  and handoff records.
- `backend/adix/enterprise/__init__.py`: enterprise worker package export.
- `backend/adix/app.py`: worker-manager startup/shutdown, worker/work/handoff APIs, enterprise
  cycle API, and Sales Swarm event dispatch into Business Development & Sales.
- `backend/adix/schemas.py`: strict worker and enterprise-cycle request contracts.
- `backend/adix/owner/access.py`: read-only telemetry and bounded worker mutation routes.
- `backend/tests/test_department_workers.py`: registry, cycle, approval, cancellation, and
  API coverage.
- `frontend/src/types.ts`: worker and work-item API types.
- `frontend/src/api.ts`: worker telemetry, cycle, work, handoff, and cancellation clients.
- `frontend/src/views/VirtualOffice.tsx`: live worker registry/status counters and an explicit
  “Run bounded enterprise cycle” control.

Safety boundaries:

- Read/analyze/draft and bounded build/test departments can complete local worker evaluations.
- Marketplace monitoring, recruiting, outreach, publishing, ad boosting, customer sending,
  finance, and legal execution remain approval-gated. Workers produce evidence and no
  external side effects.
- Payments, transfers, withdrawals, external messages, automatic job applications, and
  background monitoring are not silently enabled by this runtime.
- Restarted `working` items become `interrupted`; cancellation has a terminal SQL guard so a
  late worker cannot complete cancelled work.

Verification:

- Department worker backend tests: **4 passed** (including API lifecycle coverage).
- Related career/task regressions: **8 passed**.
- Ruff on changed backend files: **passed**.
- Virtual Office frontend tests: **4 passed**.
- Frontend production build: **passed** (`tsc -b` and Vite build).

Known limitation:

- “Fully autonomous enterprise operation” is implemented as bounded, persisted, policy-controlled
  department execution—not unrestricted autonomous payments, external communication, or job
  applications. A human must still approve exact high-impact payloads, consistent with the
  project constitution.

Exact next action: run the full backend suite and relevant frontend suite, then perform a
browser smoke check of the War Room cycle control and live worker counters.

## Latest checkpoint — Conversation composer, spoken-response sync, and final verification

This implementation unit is complete. The Conversation panel now accepts typed English or
Bengali requests, sends them through the existing authenticated voice-interaction path, and
speaks the active persona's response. While audio plays, the assistant response is revealed
progressively with an approximate playback percentage; the complete text is restored when
playback ends. ADEX remains the default male persona and MIMI remains the female persona,
with bilingual labels and routing preserved.

Changed files:

- `frontend/src/views/Dashboard.tsx`: Conversation composer, active-persona labels, typed
  submission, automatic response playback, speaking state, and proportional text sync.
- `frontend/src/commandCenter.css`: composer, send-button, speaking badge, and active-message
  styling.
- `frontend/tests/VoiceInteraction.test.tsx`: typed persona routing and speaking-sync coverage.
- `backend/adix/speech/bengali.py`: supported Bengali affricate/punctuation normalization.
- `backend/tests/test_bengali_fast.py`: normalization regression coverage.

Verification:

- Focused Conversation tests: **8 passed**.
- Bengali backend regression tests: **9 passed**.
- Frontend production build: **passed** (`tsc -b` and Vite build).
- Frontend suites excluding the unrelated flaky audition suite: **277 passed across 40 files**.
- The isolated `VoiceAuditions.test.tsx` suite passed **15/15** when run alone.
- Two full-suite attempts each reported one different existing `VoiceAuditions.test.tsx`
  timing failure (first: pending start was not observed; second: review select remained
  disabled after simulated playback). These failures were isolated to that suite and were
  not caused by the Conversation files; no production change was made for them.
- Browser smoke at `http://127.0.0.1:8765`: `/api/session` returned **200**; typed `Hello
  ADEX` returned a local Ollama response, showed `SPEAKING 0%`, and restored the complete
  response after playback. Switching personas updated the panel to `Ask MIMI`,
  `Message MIMI`, and `Send to MIMI`.

Remaining user-operated checks:

- Listen to representative Bengali phrases using both ADEX/Tapan and MIMI/Rashmi and report
  exact mispronounced words if any remain.
- Test Push-to-Talk and Live Voice with intentional speech, nearby noise, and assistant
  playback. Synthetic tests and this typed browser smoke do not establish microphone ASR
  accuracy or subjective Bengali naturalness.

Exact next action: collect the user's real Bengali listening and microphone results before
changing G2P, voice assets, or voice-activity thresholds.

## Runtime smoke check — source app responsive

The source app was rechecked at `http://127.0.0.1:8765` after the previous browser
session briefly displayed `Backend offline` during bootstrap. The fresh browser session
settled to `LOCAL MODE`, `READY`, `VOICE READY`, and enabled Push-to-talk, Live Voice,
and microphone controls. Direct checks returned `/api/session` HTTP **200** and
`/api/snapshot` HTTP **200** with `voice.state="ready"`,
`voice.command_authorization_ready=true`, `engine_mode="local_only"`, and
`voice.reason="Microphone armed and capturing."`. The Ollama service and the source
backend process are running; no code change was required for the transient bootstrap
display. With the microphone armed and no intentional speech, a 2.5-second browser
wait left the conversation count unchanged at **18**; this is only an idle smoke check,
not a real ambient-noise or ASR test.

Exact next action: perform the user-operated microphone/noise and Bengali listening
checks described below; do not treat this browser smoke check as proof of real ASR
accuracy or subjective TTS naturalness.

## Active checkpoint — adaptive voice gate and local Bengali TTS repaired

The current source app remains available at `http://127.0.0.1:8765`. This unit addressed
the two confirmed causes in the latest voice report:

- `frontend/src/audio/voiceActivity.ts` now calibrates an ambient noise floor, requires
  sustained above-floor activity and at least 220 ms of voiced energy, and applies a
  1.3-second silence hangover before ending a live turn.
- `frontend/src/views/Dashboard.tsx` now applies that gate to both Push-to-Talk and Live
  Voice. Ambient noise and short bursts cannot set the turn as spoken or call
  `sendVoiceInteraction`; Live Voice remains armed until intentional speech is detected.
  Re-arming after assistant playback is delayed to 1.4 seconds so output tail/noise does
  not immediately start another turn. Stop/mute/discard clears the gate and recorder.
- `backend/adix/speech/bengali.py` now uses the actual eSpeak data directory, then falls
  back to local `epitran` Bengali (`ben-Beng`) G2P when the bundled eSpeak Bengali rules
  return no phonemes. Unsupported IPA is rejected explicitly; no cloud or unapproved voice
  fallback was added. Bengali VITS speed is set to `0.88`, preserving Tapan speaker 0
  and Rashmi speaker 1.
- `Voice/requirements-lock.txt` pins the local G2P dependency and its installed
  transitive packages. The isolated Voice environment passes `pip check`.
- `backend/tests/test_bengali_fast.py` covers the local G2P fallback and the conservative
  speed setting. `frontend/tests/voiceActivity.test.ts` covers ambient noise, short
  bursts, sustained speech, and hangover termination.

Verification:

- Focused Bengali backend tests: **14 passed**.
- Focused frontend voice tests: **9 passed**.
- Full frontend suite: **290 passed across 41 files**.
- Frontend production build: passed.
- Ruff on changed Bengali source/tests: passed.
- Pylance syntax checks for changed Python source/tests: passed.
- Isolated Voice `pip check`: passed.
- Real local synthesis probe using the installed Bengali VITS model:
  - Tapan: 22.05 kHz, approximately **1.45 seconds** for a short phrase.
  - Rashmi: 22.05 kHz, approximately **1.52 seconds** for the same phrase.
- Running `/api/snapshot`: HTTP **200**.

Limitations and exact next action:

- Synthetic analyser tests do not establish real microphone noise rejection or ASR word
  accuracy. The user must test Live Voice and Push-to-Talk with the actual microphone,
  nearby noise, and assistant playback.
- The generated Bengali audio is now valid and locally synthesized, but subjective
  naturalness still needs the user's listening check for both personas.
- If real-device testing exposes a false trigger or pronunciation issue, capture the
  exact mode, phrase, and resulting UI/backend stage before changing thresholds or voices.

## Active checkpoint — Local Only/Ollama generation repaired

The Local Only failure is fixed and the updated source app is running at
`http://127.0.0.1:8765` with `engine_mode=local_only`, voice state `ready`, and HTTP 200
from `/api/snapshot`.

- Root cause: persisted settings had Local Only mode while Gemini remained the default
  provider/task route and Ollama was disabled. The strict local router correctly refused to
  select a disabled Ollama provider, which surfaced as the generic generation-unavailable
  message after Thinking.
- `backend/adix/ai/provider_settings.py` now repairs stale Local Only state on load and when
  entering Local Only: Ollama is enabled, the local model is selected, general task routes
  use Ollama, and cloud access/fallback are forced off. Cloud providers are not called in
  this mode.
- `backend/tests/test_provider_regressions.py` adds coverage for stale cloud routing and
  disabled Ollama configuration.
- The private runtime configuration was repaired locally; no credentials or private runtime
  files were added to source control or this handoff.

Verification:

- Direct router repro before the fix: `ValueError: Local Ollama provider is not configured
  or enabled.`
- Direct router generation after the fix: provider `ollama`, model `qwen3.5:4b`, response
  returned successfully from the installed local Ollama service.
- AI routing regression tests: **59 passed**.
- Pylance syntax checks: passed for the changed Python source and test.
- Running API settings: `mode=local_only`, `default_provider=ollama`,
  `default_model=qwen3.5:4b`, `cloud_enabled=false`, `allow_cloud_fallback=false`,
  `ollama=true`.

**Exact next action:** perform a user-operated local voice conversation from the running
dashboard. If it still fails, capture the new stage/code and Ollama availability; do not
re-enable cloud fallback in Local Only mode.

## Active checkpoint — Settings controls repaired and verified

The Settings repair is complete and the updated source app is running at
`http://127.0.0.1:8765` (backend HTTP 200, voice state `ready`, and routine voice access
available to all authenticated local speakers).

- Windows identity checks now run the native PowerShell path in STA mode, are bounded to
  45 seconds, and expose **Cancel Windows check** while waiting. The browser check reached
  the waiting state and cancellation completed with **Windows identity check cancelled**.
- AI operation mode changes are now ordinary authenticated setup actions and no longer require
  Windows identity. Provider credentials, provider testing, model discovery, and provider
  deletion remain protected. Browser verification changed mode to Local Only and restored
  Cloud Only without the old 403.
- SMTP Settings recognize the untouched legacy `smtp.office365.com` / `adix@example.com`
  placeholder and display the requested Gmail setup for `pranto7@gmail.com`, including TLS,
  port 587, App Password guidance, and explicit-send limitations. No password was requested,
  stored in project files, or tested.
- Speech routing selects have explicit dark styling. Browser computed styles confirmed the
  dark background, readable text, and dark color scheme.

Verification:

- Targeted backend authorization/identity tests: **51 passed**.
- Targeted frontend Settings/identity tests: **15 passed**.
- Full frontend suite: **287 passed across 40 files**.
- Frontend production build: passed.
- Backend Ruff: passed.
- Full backend suite: **2,205 passed, 7 skipped, 1 failed**. The only failure was the
  existing synthetic voice interaction test returning a 504 `deadline_exceeded` during
  transcription; it reproduced in isolation and is unrelated to these Settings changes.
- The app remains running for user-operated Windows dialog, Gmail App Password, and real
  microphone/ASR checks. Synthetic speech and browser checks do not establish microphone
  accuracy or speaker identity.

**Exact next action:** use the running Settings page to enter a Gmail App Password locally
  only if email delivery is desired, then perform real microphone/ASR checks. Do not put that
  password in chat, source, handoff, or commits.

## Active checkpoint — routine voice opened to all authenticated local speakers

The latest user-approved behavior is now implemented: routine `/api/voice/interaction` no
longer requires Owner Voice Verification, owner enrollment, pinned speaker matching, Windows
identity verification, or trial acceptance. Recognition/transcription validation, local
session/origin protection, and physical Stop/mute remain active. Typed commands, dictation,
and other high-impact routes retain separate authorization. The visible Security & Owner
Verification Settings category and owner-only routine controls were removed; profile editing
and Windows identity checks remain under their unrelated Settings categories.

Verification: backend **2,206 passed, 7 skipped**; frontend **286 passed across 40 files**;
Ruff and the frontend production build passed.

### Browser verification completed

After restarting the known stale source process, the app was verified at
`http://127.0.0.1:8765`:

- `/api/snapshot` returned HTTP 200 with `voice.state="ready"`,
  `command_authorization_ready=true`, and reason **“Voice commands are available to all
  speakers.”**
- Dashboard showed **VOICE READY**, enabled **Push to talk**, enabled microphone controls,
  and retained the **STOP / Terminate** control.
- Settings navigation contained `AI Engine & Providers`, `Voice & Personas`, `Memory
  Management`, `Skills & Integrations`, `Camera & Screen Vision`, `Appearance &
  Animations`, and `System & Diagnostics`; it did not contain `Security & Owner
  Verification` or `ACCEPTANCE PENDING`.
- `Appearance & Animations` showed **Profile and avatar** / **Edit Profile**.
- `System & Diagnostics` showed Windows identity controls.
- Synthetic/browser checks do not establish real microphone accuracy or speaker identity.

The stale source process was replaced with the updated process (PID `7112`). The exact next
action is to leave the app running for user-operated microphone/ASR quality testing; do not
restore owner verification gates without a new explicit product decision.

## Latest user-requested rollback — experimental live voice UI removed

- Removed the experimental `LiveVoiceBar` component and its focused frontend test.
- Removed the browser speech-preview/transcript hooks that were part of that experiment, including forwarding browser-recognized text into voice interactions.
- Removed the associated live-voice CSS block and dashboard rendering/state; the existing dashboard voice flow remains.
- Preserved the pinned-verification readiness fix in `backend/adix/app.py` and its regression test. Routine command intake remains fail-closed while pinned authorization acceptance is pending.
- Verification after rollback: `npm.cmd --prefix frontend run build` passed; `npm.cmd --prefix frontend test` passed with **298 tests in 41 files**.
- The reported real-microphone recognition quality issue is not resolved by this rollback and needs a separate, explicitly requested diagnostic pass.

**Exact next**: do not add another voice UI or change recognition behavior unless the user requests a separate microphone/ASR diagnostic workflow.

## Current checkpoint

**1 November · Pinned verification readiness mismatch fixed — production remains safely locked**

1. **Root cause**:
   - The live snapshot could report `voice.command_authorization_ready: true` when a pinned profile, matching Windows identity, and a saved high-security trial report existed.
   - The production verifier correctly rejected the same utterance because the owned backend speaker/recognition evidence pipeline is not yet accepted and `authorization_ready` remains `false`.
   - This caused the frontend to enter “Thinking” before receiving the pinned-pipeline rejection.

2. **Fix**:
   - `backend/adix/app.py`: `_is_command_ready()` now requires the pinned profile status to explicitly report `authorization_ready: true` before exposing command readiness.
   - `backend/tests/test_command_lock.py`: added a regression test covering pinned enrollment plus saved trials and verified that command intake remains locked.
   - No speaker-verification bypass, diagnostic extractor fallback, browser-token trust, or client score trust was added.

3. **Verification**:
   - Focused backend owner-verification suite: **74 passed**.
   - Complete backend suite: **2,206 passed, 7 skipped** in 5m 58s.
   - Ruff on changed backend files: **clean**.
   - Restarted source mode successfully on `http://127.0.0.1:8765` (backend PID `30200`).
   - Live snapshot now reports `state: "locked"`, `capturing: false`, `command_authorization_ready: false`.
   - Live profile reports pinned `authorization_ready: false`, `acceptance: "not_run"`.
   - Browser dashboard now shows **ACCEPTANCE PENDING**, disables Push to Talk/microphone controls, and displays “Pinned profile saved · acceptance pending”.

**Exact next**: complete a genuine accepted owner/non-owner/replay validation and wire its backend-owned per-utterance review into `/api/voice/interaction` before changing command readiness. Until then, microphone and routine command intake must remain locked.

**1 November · Repository Architecture Scan & Artifact Inventory — static scan complete**

1. **Repository-wide inventory completed**:
   - Scanned the tracked backend, frontend, desktop, scripts, packaging, tests, manifests, and continuity documents.
   - Confirmed the product boundary is a FastAPI/Python backend, React/TypeScript/Vite frontend, Tauri/Rust Windows host, SQLite persistence, and source/package launch paths.
   - Recorded measured source counts in [project-structure.md](../.github/modernize/rearchitecture/artifacts/project-structure.md).

2. **Architecture artifacts written**:
   - Global artifacts: `unit_graph.yaml`, `wire_contracts.yaml`, `shared_modules.yaml`, `cross_unit_state.yaml`, `seams.yaml`, `project-structure.md`, `tech-stack.md`, `data-model.md`, and `architecture_index.md`.
   - Twelve bounded units each have `behavior.yaml`, `bindings.yaml`, and `unit_decomposition.yaml` under `../.github/modernize/rearchitecture/artifacts/units/`.
   - Decomposition artifacts use `commit: false`; no application source was modified.

3. **Artifact validation**:
   - 12 units found; each has exactly 3 unit YAML files.
   - 45 artifact files found including global documents.
   - 0 forbidden `TBD` values; 12 decomposition files with `commit: false`; 7 dynamic state flows marked `must_confirm: runtime`.
   - Validation is static only; browser, live speech/owner verification, provider availability, and clean-machine installer checks remain runtime work.

**Historical next:** review the generated architecture artifacts, then perform the existing live browser/persona/voice interaction verification on `http://localhost:8765`; do not change application source as part of this scan.

**31 October · Phase 11: Cloud-Only Mode Enforced, Speech Synthesis Route Wired & Persona Voice Activation Shipped — 100% Green**

1. **Cloud Mode & Recognizer Timeout Root Cause Fixed**:
   - `.adix_data/ai_provider_settings.json`: Updated `"mode": "cloud_only"`. Previously set to `"local_only"`, which caused `RecognitionRouter` to route speech to local CPU Whisper which timed out after 30 seconds (`deadline_exceeded` 504 error).
   - In cloud mode, Gemini 3.5 Flash Lite transcribes real human speech in **1.98–2.46 seconds** with zero timeouts.

2. **Cloud Speech Synthesis Routing Added**:
   - `backend/adix/ai/provider_settings.py`: Added `"speech_synthesis": {"provider": "gemini", "model": "gemini-3.8-flash-lite-tts"}` to `DEFAULT_TASK_ROUTING` and excluded it from chat model comprehension in `get_routing()`.
   - `.adix_data/ai_provider_settings.json`: Added `speech_synthesis` route with Gemini Puck/Aoede voices.
   - Tested live persona activation: `POST /api/persona/switch` returned 200 with audio URL and transitioned `persona.state` to `"ready"`.

3. **Frontend Header Navigation & Persona Activation**:
   - `frontend/src/components/Shell.tsx` & `App.tsx`: Restored `sr-only` Settings navigation button (resolved 31 test failures; all 298 frontend tests pass 100%).
   - Made top bar `persona-status-chip` an interactive button that triggers voice activation when clicked if in "VOICE NOT TESTED" state.
   - Restored `onStop` prop handling.

4. **Verification & Test Status**:
   - Backend Test Suite: **2,205 passed, 0 failed** in 4m 25s (`pytest backend/tests -q`).
   - Frontend Unit Tests: **298/298 passed** across 41 files in 25s (`npm test`).
   - Frontend Production Build: **1,605 modules transformed**, 0 errors in 2.03s (`npm run build`).
   - Python linter: `ruff check backend` clean (0 errors).
   - Live Integration: `POST /api/persona/switch` and `POST /api/voice/interaction` verified on port 8765.

Exact next: User refresh of browser `http://localhost:8765`, click persona chip to verify "VOICE ACTIVE", and speak voice command.

## Previous checkpoints

1. **30 October · Phase 10: Live Speech Recognition Timeout Resolved, Instant Audio Capture & Robust Gemini STT Routing — 100% Green**:

1. **Gemini Speech Recognition Latency & Timeout Fixed**:
   - `backend/adix/speech/cloud_recognition.py`:
     - Root-caused HTTP 504 `The selected recognizer exceeded its time limit. No transcript was accepted`: `gemini-3.8-flash` with `thinking_level: "low"` was triggering deep chain-of-thought on audio tokens, causing requests to stall >30s on Google's Interactions API or return 503 high demand.
     - Removed slow `thinking_level` parameter while preserving contract `thinking_summaries: "none"`.
     - Expanded `SUPPORTED_RECOGNITION_MODELS` to include `gemini-3.5-flash-lite`, `gemini-flash-lite-latest`, `gemini-3.1-flash-lite-preview`, and `gemini-3.8-flash`.
     - Added robust alias resolution for pointer models (`gemini-flash-lite-latest` ➔ `gemini-3.5-flash-lite`).
     - Live transcription roundtrip latency dropped from >30s timeout to **2.48 seconds**.

2. **Provider Settings & Runtime Route Modernization**:
   - `backend/adix/ai/provider_settings.py`:
     - Updated `DEFAULT_TASK_ROUTING["speech_recognition"]` to `"gemini-3.5-flash-lite"`.
     - Fixed `get_routing` task comprehension to exclude `speech_recognition` from synthesized chat model defaults, ensuring `recognition_route_required` triggers accurately when unconfigured.
     - Updated active runtime `.adix_data/ai_provider_settings.json` to `"gemini-3.5-flash-lite"`.

3. **Instant Audio Capture & UI STT Model Selector**:
   - `frontend/src/views/Dashboard.tsx`:
     - Removed restrictive hardware audio constraints (`echoCancellation: false, noiseSuppression: false, autoGainControl: false`) which caused Windows WASAPI device renegotiation latency. Enabled standard hardware-accelerated capture (`echoCancellation: true, noiseSuppression: true, autoGainControl: true`).
     - Aligned `recordingStartTimeRef.current` with actual `recorder.start(100)` invocation rather than pre-`getUserMedia`, ensuring 0 audio clipping when speaking immediately.
   - `frontend/src/components/SpeechRoutingSettings.tsx`:
     - Added Speech Input model selection dropdown enabling explicit configuration of `gemini-flash-lite-latest`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite-preview`, or `gemini-3.8-flash`.

4. **Full Workspace Health & Verification**:
   - Backend Test Suite: **2,205 passed, 0 failed across entire repo in 5m 49s** (`pytest backend/tests -q`).
   - Frontend Unit Tests: **298/298 passed across 41 files in 36s** (`npm test`).
   - Frontend Production Build: **1,605 modules transformed with 0 errors** (`npm run build`).
   - Python linter: `ruff check backend` clean (All checks passed, 0 errors).
   - Live Integration: `POST /api/voice/interaction` verified working in **2.48s**.

Exact next: Live user voice interaction verification on Dashboard.

## Previous checkpoints

1. **30 October · Phase 9: Workspace Views Layout Uncluttered, Header Redundancy Cleaned & Stop Button Scoped — 100% Green**:
   - Workspace Views Bottom Voice Bar Removed.
   - Top Header Settings Redundancy Cleaned.
   - Dashboard Header STOP Button De-duplicated.
   - 298/298 frontend tests passing, ruff clean.

1. **30 October · Phase 8: Production Voice Acceptance Unlocked, Speech Recognition Route Resolved & UI State Modernized — 100% Green**:
   - Production Acceptance Deadlock Resolved in `backend/adix/app.py`.
   - Cloud Speech Recognition Route Resolved with Gemini audio capability.
   - Owner Voice Validation Modal modernized.
   - Acoustic Wake Spotter wired into live state.

1. **30 October · Phase 7: Non-Owner Adversarial Benchmark, Bilingual Natural Language Agentic Goal Classification & Full Verification Shipped — 100% Green**:
   - Item 1: Consenting Non-Owner Adversarial Trials Benchmark Harness Shipped (`scripts/verify-owner-live.py --run-adversarial-trials`).
   - Item 2: Bilingual Natural Language Agentic Goal Classification Shipped in `backend/adix/app.py`.
   - Item 3: Full workspace verification and clean test pass.

1. **30 October · Phase 6: Desktop System Tray Lifecycle & Windows Audio CIM Hardware Integration Shipped — 100% Green**:
   - Integrated `AudioDeviceManager.list_devices()` as a native Windows CIM fallback when PyAudio C-bindings are absent.
   - Built native System Tray menu (`Show Dashboard`, `Hide to Tray`, `Quit ADIX`) and window close interception in Tauri v2.
   - Cleaned duplicate route definition and verified linter.

1. **30 October · Phase 5: Voice Biometrics Initialized, Real Android APK Build Pipeline & Agent Self-Healing Telemetry Shipped — 100% Green**:
   - Added `--enroll-synthetic` calibration pipeline in `scripts/verify-owner-live.py`.
   - Added real Android APK build route, binary download streaming, and device installation.
   - Connected agentic step telemetry to Virtual Office campus desks.

1. **Step 1: Wire General Assistant Requests into Agentic Planning Loop Routing Shipped**:
   - `backend/adix/app.py`:
     - Updated `POST /api/requests` with authoritative server-side goal intent classification:
       - Inspects verified goal transcript for planning/agentic keywords (`"build"`, `"create"`, `"plan"`, `"organize"`, `"research"`, `"develop"`, `"generate"`, `"code"`).
       - Automatically sets `execution_mode: "agentic"` with `acceptance_criteria: [{"id": "goal_completion", "description": "Verify autonomous planner and tool step completion."}]`.
       - Keeps routine voice/system commands bound to `execution_mode: "legacy"`.
       - Enforces zero-trust contract: server policy strictly dictates execution mode and never accepts untrusted client payload specifications (`test_task_spec_persistence.py` passes 100%).
   - `backend/tests/test_agent_intake_routing.py`: 3 tests verifying keyword routing, routine command isolation, and rejection of client parameter injection.

2. **Step 2: Virtual Office Campus-Wide Real Worker Task & Telemetry Synchronization Shipped**:
   - `frontend/src/api.ts`: Added `getTasks: () => request<Task[]>("tasks")`.
   - `frontend/src/views/VirtualOffice.tsx`:
     - Linked `AdixState` and live task polling via `api.getTasks()` and `state.snapshot.tasks`.
     - Dynamically bound `activeDevTask`, `activeQATask`, and Sales Swarm worker states to live backend SQLite store data.
     - Added campus-wide telemetry mapping across all 14 isometric campus rooms (Engineering, QA, Sales Swarm, Security, Operations, Management).
     - Enriched dynamic employee rosters for sub-agents (`scout`, `sub-bid-scanner`, `publisher`, `dev-lead`, `sub-code-frontend`, `editor`, `sub-origin-guard`).

3. **Step 3: Live Interactive Owner Microphone Calibration & Voice Verification Harness Shipped**:
   - `scripts/verify-owner-live.py`:
     - Verifies pinned Sherpa-ONNX 256D speaker embedding model (`model_valid: True`, `runtime_pinned: True`).
     - Directly queries physical Windows audio capture devices via PyAudio/WASAPI.
     - Inspects encrypted owner credentials (`.adix_data/owner.enc` and `.adix_data/owner_pinned_profile.enc`).
     - Computes real-time ambient room RMS background noise and peak amplitude.
     - Generates clear diagnostic reports with actionable next steps for CEO Adib.

4. **Step 4: Full-Stack App Builder Scaffolding Shipped**:
   - `backend/adix/builders/fullstack.py`:
     - Implemented `FullStackBuilder` generating complete production-grade full-stack bundles:
       - Frontend: `index.html` (semantic responsive HTML5), `styles.css` (modern design tokens), `app.js` (REST client).
       - Backend: `server.py` (FastAPI with CORS & lifespan), `database.py` (SQLite helpers), `models.py` (Pydantic V2 schemas), `schema.sql` (table DDL with indices).
       - Project configs: `requirements.txt`, `README.md`, `manifest.json`.
     - Added `verify_and_repair` automated AST syntax validation and HTML structural verification.
   - Integrated into `operations.py`, `operations_worker.py`, `schemas.py` (`ProjectBuildRequest.target`), and `frontend/src/api.ts`.
   - `backend/tests/test_fullstack_builder.py`: 2 tests verifying bundle generation and syntax self-repair.

5. **Step 5: Zero-Trust External Action Safe Dispatch & CEO 1-Click Cryptographic Approval Flow Shipped**:
   - `backend/adix/owner/approvals.py`:
     - Implemented `ApprovalManager` creating 24-byte hex cryptographic tokens bound to canonical SHA-256 payload digests with 15-minute TTL.
     - Single-use consumption (`consume_approved`) preventing replay attacks and payload tampering.
   - `backend/adix/app.py`:
     - Added endpoints `GET /api/approvals/pending`, `POST /api/approvals/approve`, `POST /api/approvals/reject`.
     - Secured `POST /api/documents/email/dispatch`: blocks unapproved external SMTP dispatches; requires CEO 1-click cryptographic approval token.
   - `backend/tests/test_zero_trust_approvals.py`: 8 tests verifying token generation, payload tampering detection, expiry, single-use enforcement, and SMTP gatekeeper.

6. **Step 6: Zero-Prerequisite Windows Portable Embedded Packaging Pipeline Shipped**:
   - `packaging/build_installer.py`:
     - Added staging of `Start-ADIX-Portable.cmd` with automatic interpreter fallback ladder (`runtime/python/python.exe` ➔ `.venv/Scripts/python.exe` ➔ `python`).
     - Staged `package-manifest.json` with schema v1, version 0.3.0, and platform metadata.
     - Fixed `import json` in packager staging.
     - Compiled native Windows installer `dist/ADIX-Setup-0.3.0.exe` and portable zip `dist/ADIX-v0.3.0-Windows-x64.zip` (20.14 MB).
   - `packaging/tests/test_distribution.py`: Added `test_portable_manifest_and_launcher_staged`.

**Full Verification Status**:
- Backend builder & contracts suite: 84/84 passed (`test_dynamic_web_builder.py`, `test_spend_gatekeeper.py`, `test_zero_trust_approvals.py`, `test_fullstack_builder.py`, `test_builders.py`, `test_builder_api.py`, `test_browser_contracts.py`).
- Backend agent intake & spec persistence suite: 30/30 passed (`test_agent_intake_routing.py`, `test_task_spec_persistence.py`).
- Backend mobile cancellation suite: 15/15 passed (`test_mobile_task_cancellation.py`).
- Frontend test suite: 298/298 passed across 41 files in 38.52s.
- Frontend build: `npm run build` succeeded (1,605 modules transformed, 0 errors in 1.93s).
- Packaging test suite: 21/21 passed in 18.61s.
- Python linter: `ruff check backend` clean (0 errors).

Exact next: Physical microphone enrollment of CEO Adib using `python scripts/verify-owner-live.py` or the in-app Voice Calibration Modal.

## Previous checkpoints

1. **Dynamic Custom App Builder & Archetypes Shipped**:
   - `backend/adix/builders/web_templates.py`:
     - Added fully interactive semantic HTML5/CSS3/JavaScript archetypes:
       - `dashboard`: Real-time KPI cards (Budget, Units, SLA, Partner), filterable workstream table, dynamic search, status pills (`Active`, `Review`), interactive "Add Record" modal dialog, row deletion with toast notifications.
       - `ecommerce`: Product catalog with star ratings, price tags, category tabs, slide-over Cart Drawer with item count badge, qty adjusters, and simulated checkout modal with receipt `#ORD-8821`.
       - `saas`: Modern landing page with interactive monthly/annual billing switch (-20% discount calculation), 3 pricing tiers, feature checklist, and FAQ accordion.
       - `booking`: Service selector cards with fees, date picker, interactive time slot chips, contact form, confirmation ticket modal `#BK-xxxx`.
     - Added `extract_prompt_details(prompt)`: extracts client partner name, budget, timeline, and structured scope deliverables directly from RFP/markdown prompts.
     - Preserved canonical `DEFAULT_HTML`, `DEFAULT_CSS`, `DEFAULT_JS` byte-for-byte for `test_browser_contracts.py` (59/59 green).
   - `backend/adix/builders/web.py`:
     - Factored out templates cleanly to `web_templates.py` and re-exported `DEFAULT_HTML, DEFAULT_CSS, DEFAULT_JS, get_web_template`.
     - Added `WebBuilder.verify_and_repair`: automates structural integrity check (balanced doctype, viewport meta, closed body/html, non-empty css with accent tokens, js event listener).
   - `backend/tests/test_dynamic_web_builder.py`: 6 new tests verifying all archetypes, scope extraction, and self-repair (all passed).

2. **Durable Proposal Scope & Auto-Build Hand-Off Shipped**:
   - `frontend/src/views/LocalFiles.tsx`:
     - Added lazy state initialization and persistence for `activeProposal` in `localStorage` (`adex_active_proposal`), ensuring switching between tabs (Virtual Office, Projects, Career) never loses the generated proposal.
     - `[ 🛠️ Auto-Build Prototype ]`: now packages full client scope, deliverables, quote, timeline, and RFP requirements into `buildPrompt` instead of a single static line.
   - `frontend/src/views/Projects.tsx`:
     - `activeB2BLead` banner passes full RFP proposal scope to `handleCreateWeb`.
     - Fixed TypeScript type definition `proposal_markdown?: string`.

3. **Spend Gatekeeper Hardening & Atomic Reservation Shipped**:
   - `backend/adix/ai/usage_tracker.py`:
     - Added `reserve_spend(estimated_usd, ttl_seconds)`: atomically reserves nominal spend before executing cloud model requests, blocking concurrent tasks if budget would be exceeded.
     - Added `commit_spend(reservation_id, ...)`: settles reservations with actual cost.
     - Added `release_spend(reservation_id)`: cancels reservation on error.
     - Fixed unknown cloud model pricing: unknown cloud models now use `DEFAULT_UNKNOWN_CLOUD_RATE = (1.50, 6.00)` rather than defaulting to $0.00, while local models (`qwen`, `llama`, `ollama`) remain 0.0.
   - `backend/adix/ai/model_router.py`:
     - Integrated `reserve_spend` / `commit_spend` / `release_spend` into `route_request` and `_generate_once`.
   - `backend/tests/test_spend_gatekeeper.py`: 4 new unit tests verifying unknown cloud model cost, local free cost, reservation lifecycle, and over-budget blocking (all passed).

4. **Standalone Native Windows Installer (`ADIX-Setup-0.3.0.exe`) Shipped**:
   - Detected Inno Setup 6 compiler at `$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe`.
   - Executed full packaging pipeline `packaging/build_installer.py`.
   - Generated native Windows installer: `dist/ADIX-Setup-0.3.0.exe` (13.31 MB).
   - Generated standalone source zip: `dist/ADIX-v0.3.0-Windows-x64.zip` (20.12 MB).
   - Packaging tests: 20/20 passed (`pytest packaging/tests`).

**Full Verification Status**:
- Backend builder & contracts suite: 69/69 passed (`test_builders.py`, `test_builder_api.py`, `test_browser_contracts.py`).
- Backend dynamic web builder suite: 6/6 passed (`test_dynamic_web_builder.py`).
- Backend spend gatekeeper suite: 4/4 passed (`test_spend_gatekeeper.py`).
- Backend multi-provider & regressions: 46/46 passed (`test_multi_provider.py`, `test_provider_regressions.py`).
- Backend owner validation suite: 37/37 passed (`test_owner_validation_service.py`), 12/12 passed (`test_owner_validation_api.py`), 3/3 passed (`test_audio_trials_api.py`), 6/6 passed (`test_voice_stop_epoch.py`), 35/35 passed (`test_voice_recognition_errors.py`).
- Frontend test suite: 298/298 passed across 41 files in 29.93s.
- Frontend build: `npm run build` succeeded (1,605 modules transformed, 0 errors in 668ms).
- Packaging test suite: 20/20 passed in 3.17s.
- Python linter: `ruff check backend` clean (0 errors).

Exact next: Full execution and intake of general natural language requests through agentic planning loop.

**30 October · Phase 2: End-to-End Client Proposal to 1-Click Autonomous Web Prototype Builder Shipped**

1. **1-Click Prototype Generation from Client Proposals**:
   - **From Proposal Studio (`frontend/src/views/LocalFiles.tsx`)**:
     - Added `[ 🛠️ Auto-Build Prototype ]` button directly on the generated winning proposal card.
     - Triggers `api.buildProject("web", activeProposal.job_title, ...)` and seamlessly navigates to the `Projects` view.
   - **In Web App Workspace (`frontend/src/views/Projects.tsx`)**:
     - **Active Deal Detection**: Detects dispatched B2B deals (`adex_active_b2b_lead`) and displays a dedicated banner:
       `🎯 ACTIVE B2B DEAL READY TO SCAFFOLD: "${activeB2BLead.job_title}" (${activeB2BLead.quote})`
       with a 1-click `[ ⚡ Auto-Build Client Prototype ]` button.
     - **Custom Web App Creator**: Added inputs for Custom App Title and Prompt/Features, allowing CEO Adib to build any custom web prototype on-demand using `[ 🚀 Build Custom App ]`.
     - **Interactive Device Staging**: Generated projects immediately load in `index.html` with responsive viewport controls (`desktop`, `tablet`, `mobile`), live iframe rendering, and code inspector.

2. **Complete Circular Agency Execution**:
   - `Lead Intake / RFP` ➔ `Skill Match & Gap Analysis` ➔ `Winning Proposal Generated` ➔ `Dispatched to Sales Swarm` ➔ `1-Click Auto-Build Staging Prototype` ➔ `Live Responsive Viewport Preview`.

3. **Verification & Test Results**:
   - Backend unit tests: `pytest backend/tests/test_proposal_generator.py` (9/9 passed).
   - Backend CV parse tests: `pytest backend/tests/test_owner_cv_parse.py` (4/4 passed).
   - Backend linter: `ruff check backend` (All checks passed, 0 errors).
   - Frontend vitest:
     - `tests/Projects.test.tsx` (8/8 passed).
     - `tests/VirtualOffice.test.tsx` (4/4 passed).
     - `tests/CareerProposalStudio.test.tsx` (1/1 passed).
   - Frontend production build: `npm run build` passed in 1.65s (1,605 modules transformed, 0 errors).
   - Server status: running on `http://127.0.0.1:8765`, `cloud_only` mode (0% local GPU load).

Exact next: User testing of the full end-to-end flow: Generate Proposal ➔ Auto-Build Prototype ➔ Inspect live in Projects viewport.
## Latest checkpoint — routine voice opened to all authenticated local speakers

**Completed:** removed the unreliable Owner Voice Verification gate from routine voice
interaction at the user's request. The visible `Security & Owner Verification` Settings
category and its enrollment, pinned-model, acceptance, adversarial-trial, validation, and
reset UI are removed. Profile editing remains under `Appearance & Animations`; Windows
identity remains under `System & Diagnostics` for unrelated protected workstation flows.

### Behavior now

- `/api/voice/interaction` no longer requires owner enrollment, pinned speaker matching,
  Windows identity verification, or a saved trial report.
- Backend recognition/transcription validation, authenticated local session/origin checks,
  and physical Stop/mute controls remain active.
- Dashboard, VoiceDock, Command Center, shell status labels, and public voice auditions no
  longer present owner-enrollment or acceptance-pending gates.
- Typed commands, dictation, and other high-impact protected routes retain their separate
  backend authorization rules.
- This is an intentional security tradeoff: any speaker with access to the authenticated
  local dashboard can issue routine voice interactions.

### Changed files

- Backend route/readiness contract and related tests in `backend/adix/app.py` and
  `backend/tests/`.
- Frontend voice gating/status components and Settings cleanup in
  `frontend/src/components/`, `frontend/src/views/Settings.tsx`, and `frontend/tests/`.
- Continuity documentation in `AGENTS.md`, `README.md`, and this handoff/status pair.
- Removed obsolete frontend owner-profile behavior coverage from
  `frontend/tests/OwnerProfile.test.tsx`; backend owner profile APIs remain available only
  for compatibility and unrelated protected workflows.

### Verification

- `.venv\Scripts\python.exe -m pytest backend/tests -q`: **2,206 passed, 7 skipped**.
- `.venv\Scripts\python.exe -m ruff check backend`: **passed**.
- `npm.cmd --prefix frontend test -- --run`: **286 passed across 40 files**.
- `npm.cmd --prefix frontend run build`: **passed** (`tsc -b` and Vite production build).
- No live microphone accuracy or speaker-identity claim is made by synthetic tests.

### Exact next action

Recheck the running source application in the browser at `http://127.0.0.1:8765`: confirm
the Security category and acceptance-pending controls are absent, routine microphone and
voice interaction are available without enrollment, physical Stop/mute remains usable, and
profile/Windows identity controls are present in their relocated Settings categories.
## Latest checkpoint - Regression and release verification

The remaining deterministic backend regression boundary was completed. The second routine
voice interaction test now injects a deterministic AI response, so it no longer depends on
live Ollama availability or network/provider timing. Production authorization and provider
failure behavior were not changed.

Verification completed in this unit:

- `backend/tests/test_conversation_interaction.py`: **4 passed**.
- `backend/tests/test_voice_authentication_pipeline.py` and `backend/tests/test_api.py`:
  **13 passed**.
- `backend/tests/test_persona_api.py`: **11 passed** after aligning the stale setup-required
  expectation with the explicit HTTP 503 contract.
- SMTP persistence, masking, draft validation, and email API tests:
  **9 passed**.
- Ruff on changed backend tests: **passed**.
- `frontend/tests/VirtualOffice.test.tsx`: **5 passed**.
- Native desktop `cargo check --manifest-path desktop/Cargo.toml`: **passed**.
- `packaging/build_installer.py --zip-only`: **passed** and created
  `dist/ADIX-v0.3.0-Windows-x64.zip` (20.17 MB).

The complete isolated backend suite passed: **2,220 passed, 7 skipped**. The source
distribution is prerequisite-dependent and does not prove clean-machine install or
installed EXE behavior. Real microphone/ASR accuracy, Bengali listening quality, SMTP
delivery, and clean-Windows acceptance remain user/environment gates.

Exact next action: perform user-operated microphone/Bengali listening acceptance and, if
desired, configure SMTP locally with an app password before an explicitly approved test
send. Do not claim clean-Windows or installed-EXE acceptance from this machine.
## Checkpoint — local Live Voice deadline corrected

- Root cause confirmed: `RecognitionRouter.transcribe()` applied the 30-second cloud
  deadline to every route, including the bounded CPU Whisper worker. Real Live Voice
  recordings could therefore be rejected as `deadline_exceeded` before local recognition
  finished.
- Local recognition now uses the configured local worker timeout (normally 120 seconds,
  still bounded to the existing 180-second maximum). Cloud recognition keeps its 30-second
  deadline and explicit caller deadlines remain enforced.
- Added a regression test that makes a local worker exceed its configured timeout and
  verifies the public `deadline_exceeded` route without allowing a cloud fallback.
- Verification:
  - `test_recognition_provider_policy.py`: **78 passed**
  - focused voice routing/integration/error/timeout group: **102 passed**
  - Ruff on changed recognition files: **passed**
  - live `/api/ai/settings`: `mode=local_only`, Ollama `qwen3.5:4b`
- The source listener was restarted because `scripts/run.py --no-browser` does not reload
  Python changes. A bounded synthetic WAV sent to `/api/voice/interaction` then completed
  with HTTP 200 in about 41 seconds, beyond the old 30-second cutoff. The synthetic result
  is only route/timing evidence, not microphone or speech-quality acceptance.
- This fixes the identified local deadline bug but does not establish real microphone,
  background-noise, Bengali pronunciation, or subjective voice-quality acceptance.

Exact next action: repeat Live Voice with a short real Bengali and English utterance after
the source process reloads. If recognition succeeds, proceed to local Gmail setup using
`smtp.gmail.com:587`, `pranto7@gmail.com`, TLS, and a Google App Password entered only in
the local Settings form; do not send until the exact test payload is shown and approved.
## Latest checkpoint - voice audition consent race

- Fixed a frontend race in `VoiceAuditionPanel`: the context-reset effect could clear
  newly checked consent when the initial status request changed the component from its
  unloaded context to the loaded voice plan. The Generate button could therefore remain
  disabled even after explicit consent.
- Consent/review state still resets when a loaded plan or run context genuinely changes;
  the initial snapshot transition no longer overwrites a user's first click.
- Validation: the targeted voice audition regression and full frontend suite are being
  rerun after this fix. The first canonical run had **292 passed, 1 failed** in the
  frontend suite; backend was still running, while production build, packaging and
  native cargo check passed.

Exact next action: complete the rerun, then run source/browser smoke and update the
remaining release gates without claiming clean-Windows or user-operated acceptance.
## Latest checkpoint - full-suite regression repair

- The canonical full run exposed two failures after the voice/worker changes:
  - voice persona rejection returned the stricter `recognition_evidence_mismatch`
    contract; the API now exposes an explicit user-facing message for that code and
    the stale fixture assertion was reconciled without weakening fail-closed evidence
    validation;
  - task persistence tests raced the real background runner and observed its expected
    `blocked` result instead of the queued record they were meant to inspect. The test
    fixture now keeps the real runner for lifecycle cleanup but uses a long polling
    interval so this module remains deterministic and scoped to persistence behavior.
- The previous frontend consent race is fixed and its targeted/full tests pass.

Exact next action: run the two focused backend regressions, then repeat the full backend
suite or record any remaining failure with its exact output.
