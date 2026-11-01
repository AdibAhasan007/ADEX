# ADIX project repair · 24 October 2026

User requested finding and fixing project bugs and a usable project. This is a
verified bug-fix checkpoint; green automated checks cannot establish all hardware,
biometric, toolchain or clean-install acceptance gates. Preserve existing source,
runtime/profile data, local defaults and approved Bengali/English voices.

## Verified continuation · 24 October 2026

The latest source checkpoint is **566 backend + 172 frontend + 19 packaging = 757
passing tests**. The complete 566-test backend suite also passed independently in a
clean locked environment; this is not counted twice. Existing-environment run:
38.53s; clean run:39.00s; packaging:6.04s. Ruff passed for backend/scripts/packaging,
strict TypeScript/Vite production build passed (1603 modules), and 187 Python files
parsed with zero syntax errors. Clean environment pip check and prerequisite-only
setup passed. AnyIO rewrite, newer Starlette deprecated alias and large Vite chunk
warnings remain.

This continuation repaired the following verified defects:

| Unit | Reproduced failure | Verified result |
| --- | --- | --- |
| Owner profile/evidence lifecycle | Invalid vectors saved, receipts survive reset/retry, malformed arrays crash; 21 initial failures plus 2 concurrency/bounds failures | 35 new owner evidence tests; exact action/parameter binding, profile revision revocation, bounded storage, copied vectors |
| Speaker diagnostic provenance | Unpinned ONNX loaded automatically; full quadratic correlation | Both regressions reproduced; unpinned load removed, diagnostic-only status and only required lags |
| Mobile task Stop | Four phases blocked event-loop heartbeat | Owned worker/Windows Job family;48 related tests before common-helper/ASR integration; no real native build |
| Backend offline ASR | Missing component/contract;7 initial missing-contract failures | Bounded stdin/output worker, pinned model checks, exact audio/revision/language evidence, Auto bn/en, late-spawn/Stop/deadline cleanup;50 ASR/recognition/mobile tests |
| Startup/file UI | Five startup and six file-flow failures plus unhandled OCR rejection | Single startup mutation; visible errors; honest unsupported controls; bounded/stale OCR/media and clipboard fixes;172 full frontend tests |
| Dependency/source restore | Stale absolute Voice paths and missing vendor snapshots; polluted env marked ready | Clean58-pin backend restore/pip check; existing104 Voice pins/pip check; explicit Voice/browser restore;19 packaging tests |
| Career extraction |19 initial negative/network-boundary failures |34 related fixtures: validated DNS, IP-pinned TLS, redirects/size/deadline/cleanup; static-only, no scripts/subresources |
| Native/legacy dictation | Four legacy and eight native Stop/delay/concurrency failures |36 related fixtures; shared checked engine, partial counts, no fake non-Windows success, serialized bounded delivery/physical Stop |

Changed source groups: owner profile/verifier/trials/new action binding and API wiring;
new shared Windows Job helper; task mobile worker/runner; new speech recognition
service/worker and existing transcriber; native/legacy dictation; career extraction;
frontend Settings/LocalFiles/API types and tests; setup/Voice/backend manifests;
packaging/source staging. New/updated regression tests are under backend/tests,
frontend/tests and packaging/tests. Continuity is in PROJECT-HANDOFF.md.

No personal biometric profile was inspected/reset. Audio/typing/native build checks
used temporary fixtures and controlled stdlib workers. No real microphone, model/GPU
inference, SMTP/cloud action, startup mutation, browser binary download/live career
navigation, installer execution or device acceptance was performed. Internal agents
stopped on workspace credits after saving work; root inspected actual files and
completed unfinished ASR/browser/native integration. No independent review result is
claimed for the interrupted read-only reviewer.

**Current limits:** production capture/intake stays locked. ASR is now a bounded
backend component and action integrity is enforced, but a pinned trusted speaker
model, enrollment provenance, complete ASR→speaker→dispatch integration and real
owner/non-owner/replay acceptance are still needed. Direct builder API ownership,
in-process conversation TTS cancellation, WSL/device/tray lifecycle, general builders
and live job matching remain incomplete or unaccepted. Closing the UI ignores stale
OCR/media results but does not cancel a backend operation already dispatched.

The existing main .venv/browser-use/click conflict was preserved; downgrading click
would conflict with current HuggingFace requirements. Clean dependency restore has
no such conflict. Optional Playwright is declared for future automation; current
static career extraction needs no Chromium and explicitly rejects JavaScript-only/
compressed pages. Old installer/ZIP were not regenerated. The source UI is rebuilt;
last browser rendering evidence is the earlier narrow smoke, not a fresh visual or
hardware acceptance.

## Earlier verified checkpoint and coverage limits

**445 isolated backend + 161 frontend + 12 packaging tests = 618 passed.** Fresh
backend/scripts/packaging Ruff, strict TypeScript/Vite production build (1603 modules)
and parsing of 175 first-party Python files passed. Frontend build also corrected the
interrupted icon import and an invalid test-selector typing option. Remaining warnings:
AnyIO assertion rewriting during fixture startup and Vite's large visualization chunk.

Final IAB smoke: 554×871 viewport, document width 539, dashboard/Settings navigation,
NOT EVALUATED/Unmeasured speech diagnostics, and physical Stop yielding “No active
tasks to stop”. Relevant console warning/error list was empty. Earlier ~493px check
reproduced severe clipping; fixed and rechecked. Icon-only navigation names and fake
missing telemetry defaults were also corrected. Screenshot:
`C:/Users/prant/AppData/Local/Temp/adix-repair-mobile.png`. Owned temporary service/tab
were closed; cleanup found no 8765/5173 listener. No desktop-size, mic or camera test.

This was first-party code repair with source/test/build/fixture evidence, **not a
completed Codex Security scan or proof every bug is gone**. The earlier plugin scan
remains blocked; no replacement security result is fabricated. Third-party dependency
trees, model binaries, private runtime, historical media/archives and installed artifact
execution were not exhaustively reviewed. No existing source/runtime was reset.

**Remaining release gates:** trusted pinned speaker model, backend ASR and action-bound
single-use owner authorization; consented real owner/non-owner/microphone evaluation;
complete mobile-build/native-family cancellation and scheduling; general builder and
live CV/job workflow integration; actual tray/startup lifecycle, devices and clean-machine
installation. Current heuristic speaker extractor and synthetic trials cannot authorize
commands. Production mic/intake remain locked. Existing installer/ZIP were not rebuilt.

`pip check` reports the extra installed browser-use package requires click 8.3.3 while
the project lock/installed click is 8.5.0; no unrequested package removal/download was
performed. New SMTP saves encrypt passwords; existing legacy runtime config is migrated
only on explicit save, never inspected or rewritten by these tests. Early E2E fixtures
could open the loopback dashboard with `webbrowser.open`; final runner also sinks browser
launches. Native typing/capture, SMTP/HTTP and startup boundaries used temp/fake fixtures.

## Work allocation and scope

- Root: API/owner authorization consistency, receipt validation, native dictation,
  backend worker correctness, integrated verification and continuity documentation.
- Frontend unit: frontend source/tests only; intake, Stop, settings and actual file contents.
- AI unit: AI package/provider tests only; per-app settings/credential/registry ownership,
  routing, usage and streaming behavior.
- Setup unit: launch/setup/packaging/manifests/desktop only; relocation and dependency closure.

No external email, real microphone or camera capture, native typing, model download,
installation, login registry mutation or cloud inference is authorized as a test fixture.
Use `scripts/test-backend-isolated.py` to separate tests from personal/native/network state.

## Evidence and active fixes

1. Saved synthetic trial report plus Windows setup identity advertised production
   command readiness and permitted mic arming despite locked middleware. Regression
   `test_saved_trials_cannot_arm_microphone_or_claim_command_readiness` reproduced
   **1 failed, 36 passed** before the fix. Production capability now stays false
   pending a trusted speaker model, backend transcription and action-bound evidence.
2. AI settings and credentials are per-app but registry/provider reads were global;
   assigned to AI unit. App integration is pending.
3. Settings avatar choice and renderer keys differ; PDF operations submit invented
   filename content; assigned to frontend unit.
4. Moved environment's editable `adix` import points at old source; clean setup
   dependencies/payload need repair; assigned to setup unit.

## Verification

Full isolated backend baseline: **376 passed in 46.06s**. Readiness regression:
**37 command-lock tests passed** after repair.

Second root unit reproduced **10 failed, 2 passed**: nonfinite audio accepted, invalid
audio type crashed, receipts accepted absent/subset transcripts, native typing ignored
SendInput failures, non-BMP characters were truncated and implicit focus changes were
ignored. Fixed finite input/type/embedding validation, complete transcript matching,
atomic receipt consumption, checked native delivery, UTF-16 surrogate pairs and per-character
focus checks. Related owner/command/native suites: **72 passed in 5.53s**. Native input
tests use a fake Win32 boundary; they do not type into a real window.

Frontend first unit: agent reproduced five intake/recognition/avatar failures and
reports **21 targeted tests passed** after fixes; integrated verification is pending.

Final integrated counts and remaining limitations will be recorded as units complete.
No full-project readiness claim yet.

## Further completed units

- App-owned provider registry/credentials/router and startup/saved budget limits:
  both integration regressions failed before the app wiring and **2 passed** after it.
  AI agent repairs cover local-only routes, model selection, disabled providers,
  partial-stream accounting, atomic settings/secret writes and malformed stream data.
- Synthetic trials no longer replace the live owner cache or issue live receipts;
  latest-report GET no longer runs/writes benchmarks. Native emergency shortcut now
  calls the same task/microphone/speech controls as Stop. **3 RED failures**, then
  **11 related tests passed in 4.85s**. Real keyboard listener hardware is untested.
- SMTP password now uses Windows DPAPI within atomically saved config; legacy password
  is migrated only on an explicit save. Empty recipients and missing attachments are
  rejected; SMTP closes on delivery failure. **4 RED failures**, then **20 related
  tests passed in 4.09s**. All email checks use mocked transport and temp config.
- First integrated run: **421 passed, 2 failed**. Both failed tests expected a
  transcript-free acoustic diagnostic receipt to authorize arbitrary text. Fixtures
  now explicitly reject that path and simulate a bound server transcript for wiring.
  Those suites then **15 passed in 5.63s**. The isolated runner now supplies a silent
  WAV fixture for conversation HTTP/file wiring instead of invoking real TTS workers.
- Frontend: **160 tests passed / 26 files**. Strict build initially found a missing
  `RefreshCw` icon import in the interrupted enrollment edit; corrected, and strict
  TypeScript/Vite production build passed (1603 modules). Existing large-chunk warning
  remains. No real browser/mic/device acceptance has been performed yet.
- Setup/packaging agent reports 12 fixture tests, syntax/lint and prerequisite-only
  checks passed. Source staging replaces nonportable copied-venv packaging. Existing
  installer/ZIP were not rebuilt; independent integrated review is pending.

Parallel agents stopped with a workspace-credit error after saving their changes.
Root is inspecting those actual files and completing integration; no unverified
agent completion is treated as acceptance. Bengali warm-worker bounds and honest
builder completion still need work.

## Worker and task verdict repairs

- Bengali persistent worker: **2 RED failures** reproduced an ignored startup deadline
  and close waiting nearly 10 seconds behind blocked synthesis. Added `-S` isolation,
  bounded queue-based stdout reads, continuous stderr draining, deadline cleanup,
  interruptible close and temporary output publication. **4 tests passed in 0.64s**,
  including no-newline timeout, close during request, stale output protection, stderr
  backpressure and successful warm reuse. Tests use tiny stdlib fake subprocesses,
  not real speech/model inference.
- Task routing: `ui` substring in `build` incorrectly selected web for Android, iOS,
  SwiftUI and Python requests. Explicit mobile routing now takes priority; `UI` uses
  a word boundary. Unknown entry points and failed mobile builds no longer verify
  successfully. **7 RED failures** reproduced those verdict errors.
- Unavailable Python generation silently substituted a generic arithmetic module and
  marked any request complete. An additional RED test reproduced it. Removed that
  fallback: uses the existing local-weight-validating model adapter, requires complete
  source plus test JSON and assertions, and surfaces model/format failure. Application
  shares the local model lock with diagnostics. Positive execution fixtures now inject
  real small source/tests rather than relying on the unrelated fallback. **23 related
  runner/routing/queue tests passed in 4.22s**. Model-generated tests cannot establish
  arbitrary requested functionality or OS sandbox containment.

Independent packaging fixture verification: **12 passed in 4.64s**. Backend/scripts/
packaging Ruff passed. No installer compilation/distribution replacement performed.

## Rendered UI and evidence corrections

The no-report API shape reproduced an enrolled-owner Settings crash from
`null.toFixed` plus enrollment-based command-ready copy. Nullable diagnostics now
display Unmeasured/NOT_RUN and setup reads the explicit backend capability.
**9 owner-profile UI tests passed**. Physical Stop also closes an existing warm
Bengali worker without creating one; this regression failed before hookup, then
**8 Stop/warm-worker tests passed in 1.61s**.

Browser smoke used a temporary-data service with managed runtime/native hotkeys
disabled at `http://127.0.0.1:8765`. At 493px width, an unconditional late desktop grid
override clipped most of the dashboard. Scoped it to desktop and rebuilt: the complete
hero/controls render in one column. Settings/appearance navigation worked; warning/
error logs were empty at that check. Only a narrow viewport was tested so far.

The speech benchmark invented 100% recognition by copying references into absent
hypotheses, and the API served that unproven historical report. **3 RED failures**;
now absent transcripts stay unmeasured and simulated text comparisons are labeled.
Historical evidence remains intact. **7 related tests passed in 0.28s**. Synthetic
adversarial UI copy also now states it does not establish real owner acceptance.

Startup preferences used a different registry key from desktop startup and appended
unsupported `--minimized`. They now share the supported hidden/no-browser launcher
and key, remove the legacy duplicate only on explicit registration changes, reject
auto-listening and surface registry/write failures. **2 RED failures**, then **18
related tests passed in 2.63s** using fake registry fixtures. No real key was changed.

Intermediate full isolated backend: **439 passed in 33.64s** before transcript/startup
additions. `pip check` found an existing browser-use/click environment conflict; no
package change was made. Setup prerequisite-only check passed. Final checks pending.
# Continuation · owner evidence lifecycle

Reproduced 21 failures / 4 passes in new negative tests, followed by 2 additional
concurrency/storage-bound failures. After repair, 68 related isolated tests pass,
including all 27 new cases. Invalid biometric vectors cannot replace an existing
encrypted profile; corrupt loaded vectors fail closed without deleting the file.
Receipts are revoked by profile reset/re-enrollment/external replacement and rejected
retry attempts, including overlapping worker threads; receipt storage is bounded.
Malformed arrays, reference vectors and sample rates reject without a crash. Profile
embedding access returns a copy. New diagnostic profiles no longer falsely say ECAPA.

Changed: `backend/adix/owner/profile.py`, `backend/adix/owner/verifier.py`,
`backend/tests/test_owner_evidence_lifecycle.py`. Only temporary synthetic fixtures
were used; no personal profile was read or reset. Trusted model/ASR/action authorization
is still unfinished, so production capture/intake remains locked. Full integration
checks and parallel continuation units remain pending at this checkpoint.

