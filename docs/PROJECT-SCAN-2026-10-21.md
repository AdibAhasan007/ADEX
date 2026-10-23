# ADIX current project assessment

Date: 21 October 2026 · Asia/Dhaka. Scope: reconcile the existing workspace after work in
Google Antigravity, identify additions and remaining work, and prepare a reliable Codex resume.

ADIX has grown from the original UI/local-AI/offline-speech foundation into a substantial
assistant prototype. New screens, persistence, native adapters and specialist modules exist.
Owner authorization, stop/cancellation, truthful verification and several end-to-end tool
integrations still need repair before the requested owner-only assistant is ready.

## How to read this assessment

- **Implemented:** source contains the described behavior; a fresh check is stated separately
  when one was run. This is not a claim of complete live-hardware acceptance.
- **Partial/template:** useful code exists, but important integration or autonomous behavior
  is missing. A completed task row or HTTP 200 alone is insufficient evidence.
- **Broken:** a concrete current-source defect was confirmed by inspection or a stated check.
- **Pending/unverified:** the requested outcome has not been demonstrated here.

This document is a project reconciliation, not a sealed security audit or a replacement for
the formal scan's canonical report. No completion percentage is assigned: test counts and
feature presence do not measure acceptance of the full requirements.

## Coverage, history and limits

The scan inventoried the folder tree, including ignored dependencies, Voice files, assets,
runtime output and generated distributions. The reviewable first-party text/config/source
inventory contained **259 files** before these documentation updates. Runtime areas, relevant
tests, launchers, packaging, roadmap and handoff evidence were examined. This count does not
mean every line of all 259 files received a complete independent security audit.

Inventory totals at scan time: backend 249 files; frontend 8,089; Voice 45,847; main `.venv` 23,213;
docs 62; assets 25; desktop 6; packaging 2; scripts 12; dist 340. These totals include dependencies,
caches and generated files where present. Dependency internals, model binaries, vendored PDF.js
assets and duplicate generated bundles were not exhaustively reviewed line by line. Model
hashes and previous inference measurements were preserved, not rerun as part of this audit.
Private `%LOCALAPPDATA%/ADIX` data was not copied into this report or reset.

`.git` now exists, but `master` has **no commits** and project files are untracked. Exact
per-file authorship and a reliable before/after diff are unavailable. “Added during the
Antigravity work” below means newer than the earlier documented Codex foundation, consistent
with the user's account and the 19–21 October status entries; it is not proven authorship.
The earlier 89-backend/35-frontend speech checkpoint and later first native-identity checkpoint
remain historical evidence, not fresh verification of the current source.

Independent review workers supplied useful observations but exhausted account workspace
credits before returning final coverage results. Key issues below were checked against
current source by the parent. The separate Codex Security scan retains a **partial draft**:
its original directory snapshot has not been reconciled with current files. It is not sealed,
and no complete security certification is implied.

## What was already present in the earlier foundation

- React/TypeScript/Vite Jarvis-style interface, seven main views and mobile/web target tabs.
- Loopback FastAPI, Origin/Host checks, CSRF session token, SQLite preferences/history.
- Local Ollama adapter and bounded diagnostic model checks.
- Approved local speech assets and fixed synthetic speech lab; isolated Bengali worker
  runtime, Windows `pread` loader repair and Bengali/English-only scope.
- Local text/PDF/media preview, source launcher and Tauri host scaffold.
- Initial native Windows current-account identity boundary and controller/check tests.
- Shared handoff/status files for continuing in Codex or Antigravity.

The previous fail-closed “mic off / requests denied / enrollment unavailable” description is
historical. Current code implements enrollment and command paths, including bypasses described
below. Do not assume either that these modules are absent or that their gates are complete.

## Additions and current implementation depth

| Area | New source/UI present | Current result and remaining gap |
|---|---|---|
| Owner profile | `owner/crypto.py`, `profile.py`, enrollment endpoints/modal | Windows DPAPI storage and sample enrollment code exist. Identity proof lifetime, SID metadata, synthetic enrollment options and per-action authorization require repair. No personal enrollment performed in this audit. |
| Speaker check | `owner/verifier.py`, receipts and audio quality gates | Comparison code exists; optional neural extraction falls back to handmade acoustic features. Thresholds/synthetic trials do not establish reliable owner-only access. |
| Capture/PTT/live mode | `owner/capture.py`, Dashboard recorder, VAD/state machinery | Browser microphone and continuous interaction paths exist. Capture/mute enforcement and cancellation are inconsistent across routes and browser consumers. |
| Voice/dictation | conversation TTS, Web Speech handlers, native Windows typing | English/Bengali voice selection is wired. Runtime transcripts are supplied by the client/browser; the local diagnostic Whisper path is not a backend-owned command transcription pipeline. Dictation has an authorization bypass. |
| Ring/chat UI | animated reticle, chat capsule, deduplication, attachments, module chips | Substantial UI implementation. Mic level has a real meter; assistant ring playback uses a fixed level in the new path. Some readiness/duration labels are hardcoded. Visual layout was not rechecked live here. |
| Conversation/memory | conversation rows, `core_memory`, Hermes extractor, memory popup | Real SQLite persistence and regex memory extraction exist. Memory lifecycle/privacy controls need completion; memory cards are not proof of general long-term reasoning. |
| Custom skills | `custom_skills` table, CRUD APIs, Skills Manager | Skills can be stored/displayed. No general executor was found that safely interprets and runs those stored procedural instructions. |
| Vision | camera modal, screen snapshot, Ollama image payload support | Real image acquisition/model adapter plumbing exists. Missing authorization/cleanup and fabricated success fallback prevent acceptance as a verified vision tool. |
| Tasks/workspaces | `tasks/runner.py`, `workspace/manager.py`, artifact inspector | A serial background runner writes files, stores manifests and runs some checks. It selects fixed generators; it does not implement a general LLM plan/build/debug loop. Workspace path scoping is not an OS process sandbox. |
| Websites | `builders/web.py`, project preview/export surfaces | Generates a landing-page template with substitutions. Arbitrary requested websites, real interaction/responsive QA and repair loops remain pending. Global CSP currently conflicts with the embedded preview. |
| Games | `builders/game.py` | Snake/shooter/breakout Canvas templates are real code additions. Arbitrary games requested in natural language are not implemented. |
| Android | `builders/android.py`, tool preflight and build command | Flutter counter template and build-attempt logic exist. Complete Flutter project bootstrap and proven APK install/run are missing. Device presence is incorrectly labeled verification. |
| iOS | `builders/ios.py`, SwiftPM template and xtool candidates | Fixed counter scaffold and compatibility checks exist. No current iPhone build/install/run evidence; Windows PATH did not expose xtool. WSL/tool candidates do not prove a complete toolchain. |
| Career | skills dictionary, curated roles, live URL crawler/matcher | Text skill matching exists. Default roles are static examples, not verified current vacancies. One URL is reduced to one broad role; discovery/pagination, real listing extraction, freshness and PDF CV text need work. |
| Documents/email | extractive summaries, draft templates, research brief, SMTP/mailto adapter | Basic deterministic tools and transport code exist. PDF UI sometimes passes only a filename/generic text; free-form contextual document understanding and verified send flow are incomplete. No email was sent here. |
| Media | FFmpeg preflight/probe/trim/transcode/extract-audio methods | Backend operations exist and FFmpeg/ffprobe are now on PATH. UI Apply Transform only reports “scheduled”; it does not call the transformation API. No actual export was verified. |
| Desktop | active-window/screen/dictation, global hotkey definitions, overlay/tray/startup classes | Native adapter code exists. Hotkey-to-action wiring, actual tray icon loop, native always-on-top window and reliable Stop behavior are incomplete. |
| Packaging | Inno Setup script, Python packager, distribution ZIP | A 2,726,948-byte source/frontend ZIP exists. It omits required Python/Voice/model runtime content; no installer EXE was found. Not a standalone portable assistant. |
| Browser/diagrams/security tools | Playwright page extraction, SVG diagram generator, regex security auditor | Implementations exist. Browsing policy is an incomplete hostname blocklist; security workspace route references a nonexistent workspace attribute. No live crawling performed. |
| Optional hybrid AI | `ai/hybrid.py` and configuration/status endpoints | Disabled by default. Main generation still calls the local model directly; optional cloud routing is not fully integrated. Preserve the user's free/local requirement; do not silently enable it. |
| Wake phrase | `speech/wakeword.py` | Matches phrases in supplied text with fixed confidence values. This is not a demonstrated continuously listening offline acoustic wake-word pipeline. |
| Multitasking/resilience | queued tasks, state recovery and several test suites | Some task/state machinery exists, but the runner processes one task at a time. General multi-agent scheduling, actual GPU resource coordination and reliable mid-execution cancellation remain pending. |

## Defects to repair before feature expansion

Priorities below are implementation order for this personal assistant, not formal CVSS scores.
The loopback service's existing Origin/Host/CSRF checks are useful mitigations; they are not
proof that a command came from the enrolled speaker. No Internet-exposed deployment is assumed.

### P0 — restore owner authorization and physical Stop

1. **Enrollment-only typed authorization and a production test bypass.**
   `backend/adix/app.py:783` accepts text/attachments when a profile is enrolled, with no
   utterance proof. At line 1491, dictation accepts `X-Test-Bypass-Owner: true` unconditionally.
   The session token at line 272 is explicitly a CSRF token. Several direct tools, vision, skills,
   memory and email routes use session protection without the required owner-utterance gate.
   Centralize authorization; keep typed command intake denied under the current product
   decision; use injected test dependencies instead of production bypasses.

2. **Receipt replay and client-text substitution.**
   `owner/verifier.py:377` checks receipt age but never consumes or binds it to an action or
   transcript. Voice interaction and dictation accept separate client text. A successful
   voice sample therefore does not establish that the executed words came from that audio.
   Derive command text from verified audio server-side, with single-use, purpose-bound proof
   invalidated by Stop, mute, lock and reset. Check those states at every intake boundary.

3. **Stop can submit work and leave browser devices/playback active.**
   `Dashboard.tsx:167` awaits `handlePttEnd()` before sending stop_all; that handler submits
   the recorded interaction. Unmount cleanup at line 259 omits camera tracks. PTT startup at line 595
   can continue after a delayed microphone permission resolves. The chat dock creates an
   untracked `new Audio` at `VoiceDock.tsx:275`, and Stop buttons can be disabled while busy.
   Use one abort/cleanup path for PTT, speech recognition, microphone/camera tracks, playback
   and late async results. Stop must remain usable and must discard an in-flight utterance.

4. **Task cancellation is a state update, not completed cancellation.**
   `tasks/runner.py:61` marks the task cancelled, but later generation/testing can continue
   and write a completed state. Cancellation is checked early but not across later stages;
   worker subprocesses are not canceled by that state change. Track owned work, propagate
   cancellation through every stage and await bounded process cleanup before confirming Stop.

### P1 — replace synthetic success with evidence and repair speech

5. **Speaker and transcript acceptance are not real measurements.**
   Optional ONNX extraction falls back to handcrafted features (`owner/verifier.py:165`),
   with current accept/uncertain thresholds 0.58/0.54. `owner/trials.py:129` temporarily marks
   the live cached profile enrolled with a synthetic reference while trials run; this must
   be isolated from the production verifier. Transcript benchmarks default hypotheses to
   reference text (`speech/transcript_review.py:269`) and unconditionally label overall
   success. Their WER calculation at line 236 uses word membership rather than edit distance.
   Remove production synthetic fallback paths, label fixtures honestly, and use a pinned
   speaker model plus real consented owner/non-owner Bengali/English trials before claiming
   biometric accuracy. Do not reuse synthetic FAR/FRR or transcript scores as acceptance.

6. **Bengali warm worker fails before startup and lacks bounded lifecycle.**
   The outer triple-quoted `WORKER_SCRIPT` contains an incorrectly escaped newline at
   `speech/bengali_service.py:31`. Parsing the resulting child source fails at child line 17.
   The spawn at line 99 lacks `-S`; blocking readline at lines 117/154 defeats effective timeout/cancel
   behavior. “Ready” is emitted after imports, before the first synthesis loads weights.
   Preserve the earlier isolated runtime/asset hashes and fix startup, bounded I/O, stderr
   draining and Stop ownership. Measure cold/warm latency only after real synthesis works.
   Conversation TTS silently returns a generated tone when speech fails (`app.py:151`);
   expose that failure instead of treating an arbitrary WAV as successful speech.

7. **“Live” facts, vision and device verification can be fabricated.**
   `app.py:904` reports hardcoded market/weather values as live data and adds a fixed search
   duration without performing a search. Vision at line 1231 says it inspected the image even
   when model inference fails. Android at lines 352/377 reports `verified_on_device` merely because
   ADB lists a device; Projects UI at line 431 also promotes project presence to “Verified”.
   Return unavailable/pending with actual evidence, source URLs/timestamps for fetched data,
   and build/install/launch logs for device claims. Never treat these literals as current
   financial or weather information.

8. **Synthetic UI microphone substitutes and credential-like copy.**
   FloatingOverlay at line 112 submits a synthetic WAV and fixed command. Settings microphone
   calibration and enrollment can substitute generated audio; the enrollment modal exposes
   a “Use test sample” path. These must not count as live capture or enroll a production owner.
   The modal also contains a literal labeled as a Windows identity PIN at line 368. Its validity
   is unknown; no value is reproduced here and it was not tested. Remove credential-like
   UI/source content and use the trusted native identity flow.

### P2 — complete tools, desktop delivery and honest readiness

9. **Builder quality/verification need real acceptance.**
   `tasks/runner.py:177` selects fixed templates and its generic Python action is always
   `val * 2 + 10`. Android/iOS result checks at line 226 onward can report success from static
   analysis despite missing/failed native builds. Add actual task planning/code generation,
   test/debug loops and target-specific delivery evidence. Repair the global
   `frame-ancestors 'none'`/`frame-src blob:` policy (`app.py:269`) that conflicts with
   same-origin project iframe previews; preserve appropriate sandbox boundaries.

10. **Career, document and media workflows need end-to-end wiring.**
    `specialists/career.py` defaults to curated role examples; it does not confirm vacancies.
    PDF summary/CV paths in `LocalFiles.tsx:175/830` may use only a filename. Transform at line 568
    sets a notice without invoking the backend. Add actual extraction, source-backed listing
    discovery, exports and voice-tool routing. Keep job searches on demand and preserve
    review of outgoing messages/application actions; no background auto-apply default.

11. **Desktop/packaging functionality is overstated.**
    The global hotkey manager has no app subscriptions to execute real actions. Manual
    physical_stop calls nonexistent `CaptureController.physical_stop` (`app.py:1539`).
    TraySupervisor never creates/runs a tray icon; overlay pinning is only UI state.
    Tauri `desktop/src/main.rs` remains a source host without the backend sidecar.
    Inno copies a nonrelocatable `.venv`, omits the isolated Voice runtime/model assets,
    and passes `--background` to a CMD launcher that does not forward arguments. The Python
    packager ignores a failed Inno compile. Build and verify install/start/quit/autostart/
    uninstall on a clean machine before describing it as an installer or portable product.

12. **New integrations need boundary checks and actual wiring.**
    BrowserAgent at line 22 blocks only selected hostname strings; private ranges, DNS resolution,
    redirects and subresources are not comprehensively constrained, and Chromium is launched
    with `--no-sandbox`. The workspace security-audit route at `app.py:1330` uses `.root`
    where WorkspaceManager exposes `.base_dir`. Hybrid configuration is not connected to
    main generation. Repair the real code paths and tests without silently enabling external
    providers or claiming the current crawler is SSRF-safe.

## Fresh checks in this audit

| Check | Observed result | What it establishes |
|---|---|---|
| Selected backend suite: owner identity/native/crypto, speech quality, Bengali boundaries | **48 passed**, exit 0 | Fake native/worker boundaries, synthetic DPAPI roundtrip and library-boundary unit behavior. No real authentication prompt or microphone accuracy. |
| Full frontend Vitest suite | **78 passed**, 15 files, exit 0 | Automated component/utility expectations. JSDOM emitted unimplemented HTMLMediaElement.play/pause warnings; real playback is not established. |
| Ruff: backend + packaging, no cache | **All checks passed**, exit 0 | Lint only; does not parse embedded child source. |
| TypeScript: `tsc --noEmit -p tsconfig.json` | Passed, exit 0 | Current frontend type check. |
| Vite build to a unique temporary directory | Passed, 1590 modules, 611ms, exit 0 | Production bundle generation without replacing source-mode `frontend/dist`. Vite's expected out-of-root output warning was shown. |
| Python stdlib AST parse of backend/scripts/packaging | **125 outer files parsed** | Outer-file syntax only. |
| AST parse of literal Bengali child source, without executing it | **FAILED**, child line 17: unterminated string literal | Confirms warm-worker generated code cannot start as written. |
| Read-only process/port check | Ollama processes present; no port 8765 listener or ADIX Python process observed | Historical “daemon live” text was not current at this check; no service was restarted/stopped. |
| Read-only command lookup | ffmpeg, ffprobe, Flutter, ADB, Cargo, rustc, WSL found; xtool not on Windows PATH | Presence only; no version/device/build validation. Old missing-tool statements are stale. |

Backend command used:

```powershell
.venv/Scripts/python.exe -m pytest backend/tests/test_owner_identity.py backend/tests/test_owner_native.py backend/tests/test_owner_crypto.py backend/tests/test_speech_quality.py backend/tests/test_bengali_boundaries.py -q -p no:cacheprovider
```

The **full backend suite was not rerun**: some current tests create the default runtime/global
data store or execute native screenshot/hardware paths. For example, the vision tests can
capture the real screen, while an ADIX_DATA_DIR monkeypatch does not change the app's actual
data-root resolution. First isolate these effects with temporary data and injected native
adapters. The historical “286 passed” result is recorded in older documents but not adopted
as a current audit outcome. Passing fixture tests also does not prove real speech, biometric,
device, SMTP or media behavior.

No real microphone/camera/screen capture, Windows credential prompt, dictation, SMTP send,
model download/inference, live career crawl, registry startup change, APK/iOS build/install,
installer run or fresh browser visual QA was performed. A previous in-app-browser policy
block was not bypassed. Source review and automated checks are the evidence reported here.

## Recommended implementation sequence

1. **Restore backend-owned owner policy.** Remove typed/test-header grants; isolate synthetic
   fixtures; make authorization single-use and bound to verified audio/action, current
   capture state and Windows session. Fail closed on every executable intake route.
2. **Make Stop authoritative.** Abort/discard PTT without submitting; close all browser
   microphone/camera/recognition/playback consumers; invalidate late results/proofs; stop
   actual owned task/voice processes with bounded cancellation. Test during permission,
   capture, generation, playback and subprocess stages.
3. **Repair isolated speech and evaluation.** Fix warm-worker syntax/lifecycle; expose TTS
   failures; wire local STT to verified audio; perform real Bengali/English owner/non-owner
   acceptance after the previous gates pass. Preserve Puck/Tapan and Heart/Rashmi.
4. **Make results honest.** Remove fixed live facts and fake vision/device/build success;
   separate fixtures/preflight/static checks from actual runtime outcomes. Isolate full-suite
   side effects, then rerun backend/frontend checks and current browser QA.
5. **Complete one useful workflow at a time.** Real on-demand CV job discovery, document/PDF
   extraction and media export; then arbitrary web/game generation with repair/testing;
   Android and iOS delivery when the specific free toolchain is verified.
6. **Finish multitasking and native delivery.** Real resource coordination, desktop hotkeys,
   tray/floating window, sidecar lifecycle, installer and login startup with clean-machine
   evidence. Keep README/handoff current after each shipped unit.

## Changes made by this audit

Documentation only: this report, current handoff, a status reconciliation entry and a README
pointer. Product code and previous implementation history were preserved. Test/build
temporary output and ordinary interpreter caches may be produced by checks; private runtime
data and model assets were not reset or migrated. No Git commit, push, PR or deployment.

Resume from the current section of `docs/PROJECT-HANDOFF.md`. Do not rebuild the project from
an older plan or count a module as absent merely because the original foundation did not have it.
