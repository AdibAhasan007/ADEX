# ADIX dashboard redesign: architecture audit and implementation record

26 October 2026 · existing workspace E:/ADEX/AI Agent.
Audit performed before redesign implementation. Approved references: blue/cyan
ADEX and purple/pink/gold MIMI energy command centers supplied in this conversation.
Reference screenshots are design evidence, never application backgrounds.

## Architecture and data flow

React19 + TypeScript5.9 + Vite8, Lucide icons and existing Three0.186. App.tsx owns
the single useAdix hook and in-memory View navigation. Shell surrounds Assistant,
Projects, Career, Documents, Media, Activity and Settings. No URL router required.
useAdix polls /api/snapshot every5s and owns request state, preferences, cancellation,
audio state and playback metering. Dashboard owns microphone/camera streams,
push-to-talk/live mode, transcript display, conversation playback and tool dialogs.
Dashboard telemetry/window polling is separate. No WebSocket implementation found.

FastAPI app.py hosts built frontend/dist and localhost REST endpoints. Origin/host
checks, a local CSRF token and owner/access.py request classification guard calls.
The token does not establish speaker identity. Store uses SQLite for settings,
tasks, conversation, core memory and custom skills. Workspace files and runtime
data live outside source under LOCALAPPDATA/ADIX. DPAPI encrypts voice profiles and
provider credentials separately. Private runtime contents were not copied or read
into this document. Source launch: Start-ADIX.cmd / scripts/run.py --no-browser.
Main .venv and isolated Voice/.venv remain independent.

UI action -> api.ts fetch/session token -> FastAPI access classification -> selected
service -> Store/workspace/result -> useAdix snapshot -> Dashboard and audio/Core.
Actual microphone PCM RMS/frequency bins feed ringLevel/spectrumData; actual TTS
playback PCM RMS uses audio/playbackMeter.ts. Preserve both and their cleanup.

LocalModel (ai/adapter.py) talks to local Ollama/qwen3.5:4b with serialization and
local-weights validation. provider_registry.py/model_router.py implement Ollama,
OpenAI, Claude, Gemini, DeepSeek and custom endpoints with local/cloud/hybrid modes
and usage budgets. Source support does not establish configured cloud accounts;
credentials were not inspected. No new provider or dependency is needed here.

## Feature baseline from actual code

| Feature | Existing implementation and limitation |
|---|---|
| Conversation | Real voice interaction route/history/local AI/TTS. Main voice path currently accepts client text; audio-only transcription is incomplete. |
| Voices/languages | speech/profiles.py maps male am_puck/Tapan and female af_heart/Rashmi. Bengali/English/Auto preference. ConversationSpeechService owns isolated workers and validates voice/WAV evidence; assets alone do not prove successful synthesis. |
| Microphone | Explicit browser permission, PTT/live capture and real RMS. Readiness/verification must remain enforced; enrollment capture has separate lifecycle. |
| Owner matching | Pinned256 and legacy192 profiles exist. New production readiness exception is current behavior; do not broaden it. Pinned receipt revision is incorrectly compared to the legacy store. |
| Wake | Optional acoustic_spotter.py exists; app creates WakeWordDetector without it. Continuous acoustic wake is not operational. |
| Core | Existing dynamic SVG/CSS VoiceRing is reusable and audio reactive. Legacy AgentVisualization male/female modes render portrait PNGs/human particles; do not use those for new personas. |
| Memory/skills | Real SQLite GET/list/add/delete/execute handlers and UI dialogs. Production writes/execution remain access-locked where classified so. |
| Camera/screen | Explicit browser camera preview and vision/screen APIs exist. Production analysis/capture writes remain locked; retain errors and permissions. |
| Projects | Real builders/workspace/queue and preview UI. Existing Quick Launch gets default403; source viewer passes project ID to task route; relative preview assets/CSP have existing issues. |
| Mission Control | Real task states/cancel/history in Store/TaskRunner. Some current AGENT/NOTES UI claims are hardcoded placeholders; exclude these claims from new presentation. |
| Settings | Existing language, voice_gender, glow, reduced-motion, provider, startup and security setup. Retain all values and credential stores. |
| Native host | Tauri source exists but browser/source launcher is current verified entry. Clean installer/device acceptance not established by this redesign. |

## Fresh pre-change checks

- Isolated backend: **788 passed,3 failed,55.64s**. Existing failures are both
  test_normal_source_factory_never_unlocks_from_enrollment cases and
  test_legacy_facade_cannot_mint_pinned_model_receipts in test_default_runtime_lock.py.
  Their expectations disagree with the pre-existing production exception/native
  pinned inference. Preserve this baseline; do not weaken tests/security to hide it.
- Frontend: **201 passed /28 suites,9.48s**.
- Ruff backend/scripts/packaging: pass.
- Strict TypeScript + Vite: pass,1605 modules,679ms; existing ParticleScene917kB
  chunk warning. Production build is not actual microphone/owner acceptance.
- Prior read-only inventory:384 source/documents,218 Python AST parses without
  syntax errors. Git now exists with many uncommitted/untracked changes; preserve.

## UI problems and reusable units

Main dashboard currently stacks circuit chips, Core buttons, PTT, media controls,
telemetry, mission panel and a second VoiceDock. Shell has a heavy sidebar and an
unconditional owner badge; provider status incorrectly follows service connectivity.
Saved avatar modes are separate from voice_gender and may show portraits. Keep
legacy assets/preferences but use an explicit energy-only persona presentation.

Preserve Dashboard lifecycle/handlers and existing memory/skills dialogs; VoiceRing
geometry/animation; audio/playbackMeter; useAdix revision/abort/Stop protections;
API contracts, View routes, SQLite stores, provider settings and native hotkeys.
Do not reset preferences, install models, read credentials or start capture on load.

## Implementation plan and ownership

1. Complete this audit and baseline before UI changes (done).
2. Add runtime ADEX/MIMI persona metadata and strict bilingual intent parsing after
   the existing authorized voice gate. ADEX is session default; do not rewrite saved
   voice_gender. Validate approved voice synthesis before committing a switch.
   Failed activation leaves the previous persona active. Do not claim a voice
   switch succeeded based only on a selected dropdown or LLM text.
3. Add central theme.adex/theme.mimi tokens at App root. Shell, notifications,
   dialogs, modules and dock inherit colors; smooth nonblocking transitions and
   reduced-motion support. Keep layout consistent between personas.
4. Retain existing live SVG Core in a portrait-free energy wrapper. ADEX cyan;
   MIMI purple/pink with gold orbital particles. Pass real state/level/spectrum.
   Idle/listening/verifying/thinking/speaking/error map to requested agent states.
5. Replace only Dashboard presentation with symmetric six-module command center.
   Memory/skills/camera/screen/system/projects use existing handlers. Move real
   Mission Control, conversation/history and details into accessible drawers.
   Compact dock uses existing capture handlers; physical Stop stays accessible.
6. Thin Shell navigation exposes persona/provider/verification state, Settings and
   all existing routes through compact menus. Regroup Settings without data reset.
7. Add meaningful persona transaction/intent/UI regression tests. Run checks,
   compare exact baseline failures, render both themes at desktop/small sizes,
   inspect console and interactions, record unavailable real-device flows honestly.

Parallel ownership: backend agent owns persona backend/app/tests; visualization
agent owns VoiceRing/new EnergyCore/tests; dashboard agent owns Dashboard/new
command-center component/CSS/tests. Root owns App/Shell/theme/useAdix/api/types,
Settings integration, audit/handoff and final verification. No overlapping edits.

## Untouched boundaries / known pre-existing blockers

No change to owner enrollment/biometric storage, receipt security, tool permissions,
provider credentials, filesystem scope, startup registry, external AI process or
model downloads. Persona voice commands cannot bypass the existing authorization
gate. Legacy generic voice switching saves gender before synthesis and later uses
stale settings: replace only the persona-specific path with a transaction rather
than reproduce that behavior. Real microphone authorization, continuous wake,
toolchain/device and clean-install acceptance require separate evidence.

## Implementation and final verification

### Delivered architecture · 27 October 2026

App owns centralized `theme.adex` / `theme.mimi` tokens and follows the server's
committed persona. Shell is a thin sticky navigation bar with actual configured
engine mode, persona activation state, backend voice readiness, Settings, all
existing workspace routes and physical Stop. CommandCenterStage renders six real
module actions around EnergyCore, contextual workspace actions and one floating
voice/tools/persona dock. Dashboard retains the capture/playback/tool lifecycle.
Mission Control, conversation and measured system details live in drawers. Memory,
Skills and explicit Camera setup retain their existing services in focused dialogs.
Settings contains the requested eight sections; existing values and controls remain.

EnergyCore reuses VoiceRing's dynamic SVG geometry. ADEX is cyan/navy; MIMI changes
the full dashboard to violet/pink with gold orbital rings/particles. CSS ambience,
connections, modules, dock, notifications and dialogs inherit persona tokens.
The reference images are not shipped or used as backgrounds. No human avatar is
rendered by the dashboard; historical assets/preferences remain untouched.
Listening/speaking level/spectrum come from the retained real audio meters; idle
bars do not pretend to be speech. Understanding, thinking and errors have distinct
states. Reduced motion, hidden-document pause, narrow-screen particle reduction,
glow preference and listener cleanup are retained. No 60FPS benchmark is claimed.

`persona_intent` in backend/adix/personas.py:23 matches whole bilingual commands
and rejects quotes, negations and unrelated mentions. PersonaCoordinator:62 starts
each backend session on ADEX without rewriting saved voice_gender. It uses the
existing isolated ConversationSpeechService and its voice/language/hash evidence,
then validates the returned WAV before atomic activation. Failure preserves the
previous persona. Only the requested language is proved by each activation.
The UI reports that language-specific result; the paired voice is configuration.

GET /api/persona/status, POST /api/persona/switch and POST /api/persona/cancel are
additive API contracts. Manual persona choice is a CSRF-protected voice preference,
not command authority. The voice route app.py:985 obtains owned backend ASR for
audio-only/persona candidates, validates its source digest/model revision, then
uses the existing owner gate before the deterministic persona handler. A Stop/mute
epoch prevents delayed recognition from starting/committing activation. Exact UUID
tombstones cover cancellation arriving before the switch; failed client cancellation
keeps the UUID and blocks another attempt until Retry Stop confirms cancellation.
Theme changes leave current audio playback alone. A voice command's response uses
the existing conversation playback path. No microphone starts with the application.

### Source inventory for this redesign

Created:
- backend/adix/personas.py; backend/tests/test_personas.py; test_persona_api.py.
- frontend/src/personaTheme.ts; personaTheme.css; commandCenter.css.
- frontend/src/components/CommandCenterStage.tsx; EnergyCore.tsx; energyCore.css.
- frontend/tests/CommandCenter.test.tsx; EnergyCore.test.tsx; PersonaState.test.tsx;
  SettingsRedesign.test.tsx; this audit document.

Modified/integrated:
- backend/adix/app.py; schemas.py; owner/access.py (additive persona setup routes).
- frontend/src/App.tsx; api.ts; types.ts; useAdix.ts; components/Shell.tsx;
  VoiceRing.tsx; views/Dashboard.tsx; views/Settings.tsx.
- Existing frontend App, VoiceInteraction, Activity, FloatingOverlay, OwnerIdentity,
  OwnerProfile, SettingsStartup and TranscriptReview tests for new navigation/types.
- README.md, PROJECT-HANDOFF.md, IMPLEMENTATION-STATUS.md and voice-preferences.json
  for current implementation/validation notes. Other dirty/untracked Git files
  predate or belong to separate user work; this is not a whole-working-tree diff.

No dependency, model, credential, saved preference or private-profile migration was
needed. Existing SQLite/API/tool/provider contracts remain; no installer was rebuilt.

### Final checks and actual runtime probes

| Check | Actual outcome |
|---|---|
| Full isolated backend | **840 passed, 3 failed**,73.51s; exact same three baseline test_default_runtime_lock failures |
| New persona backend cases | **52 passed**,2.93s; includes denied voice requests, synthesis failure, cancellation/tombstones, changed authorization context and delayed ASR after Stop/mute |
| Full frontend | **231 passed /32 files**,14.79s; no failures |
| Packaging | **19 passed**,13.29s |
| Ruff backend/scripts/packaging | Pass |
| Strict TypeScript + production Vite | Pass;1600 modules,674ms final build; no new dependency; old917kB Three visualization chunk no longer imported by the main dashboard |
| Browser console | No captured error/warning entries in the final QA tab |
| Desktop/tablet/mobile | 1440x900,1280x720,768x1024,390x844,319x740 inspected; repaired Core centering, overflow, inherited bottom padding, narrow header and workspace dock offset |
| Interactions | Actual ADEX→MIMI and MIMI→ADEX selection, Settings categories, System/Mission/Conversation, Memory/Skills, Camera introduction and Projects navigation verified |
| Keyboard | Drawers/dialogs initial focus, Escape, trap/restore covered; real browser Escape/restore exercised; persistent physical Stop remains reachable |

Real loopback API/browser activation used fixed public acknowledgment phrases and
the installed local speech engines, with no microphone or speaker sample involved:

| Persona/language | Verified configured voice | Evidence |
|---|---|---|
| ADEX English | am_puck (Puck) | Returned WAV2.28s; activation8.34s |
| ADEX Bengali | Tapan | Returned WAV4.52s; activation48.61s |
| MIMI English | af_heart (Heart) | Browser activation succeeded; coordinator validates selected voice/WAV before commit |
| MIMI Bengali | Rashmi | Returned WAV4.25s; activation35.70s |

Before/after microphone capture remained false. Saved language and voice_gender
matched before/after. No diagnostic result establishes real owner/liveness/ASR
accuracy or subjective voice quality. No active audio was interrupted for switches.

Screenshot evidence (outside source, JPEG; screenshots are QA output only):
`C:/Users/prant/.codex/visualizations/2026/10/27/adix-dashboard/ADEX-desktop.jpg`,
`MIMI-desktop.jpg`, `ADEX-mobile.jpg`. Reference comparison preserves the symmetric
six-module composition and persona palette; intentionally retains the working SVG
reactor rather than recreating the reference's photoreal energy rendering. Mobile
uses compact module rows; all underlying navigation remains available.

### Remaining limitations and next work

The dashboard/persona implementation is integrated; the entire assistant is **not
declared production-ready**. The three baseline security-contract failures remain
unchanged. Current production enrollment readiness exception and pinned-versus-legacy
receipt revision mismatch require a separate owner-pipeline repair; the existing
header's VOICE MATCH READY reflects backend readiness, not demonstrated owner
acceptance. Real spoken persona switching therefore has controlled integration
coverage, not a successful physical-owner trial. No safety bypass was added.

Continuous acoustic wake is still not injected/operational. Real microphone/VAD/
speaker/non-owner/replay trials, camera preview/device permissions, screen capture/
vision execution, cloud provider calls, tool writes/builders and installer/device
acceptance were not exercised by this redesign. Existing access-denied operations
and project preview/source-viewer defects remain as recorded in the baseline.
Local Bengali activation is slow; controls/Stop stay responsive while it runs.
No silent cloud fallback, new models or fabricated availability was introduced.

Run current source with Start-ADIX.cmd or
`.venv/Scripts/python.exe scripts/run.py --no-browser`, then open
http://127.0.0.1:8765. Source mode uses the rebuilt frontend/dist. Existing release
EXE/ZIP files predate this redesign. Exact next engineering task: resolve the
existing owner receipt/readiness contract with isolated regression coverage before
claiming physical spoken command readiness; preserve enrolled private data and
require actual user-operated microphone acceptance evidence.
