# ADEX capability inventory

Updated: 1 November 2026, Asia/Dhaka. This document distinguishes source from
acceptance. No personal settings, credentials, recordings or biometric values are
included. The latest full isolated backend rerun passed 2,220 tests with 7 skipped;
the current handoff and execution ledger distinguish source checks from release
acceptance.

## Evidence states

- `planned`: contract/implementation/acceptance is missing.
- `source_present`: relevant production source exists; live behavior is unproven.
- `isolated_verified`: the named synthetic/mocked regression boundary passed.
- `live_verified`: the actual integration was exercised with recorded limitations.
- `release_accepted`: the versioned installed workflow passed its release gates.

An isolated test does not prove microphone accuracy, actual voice identity, real
cloud availability, live multi-agent work or clean-Windows installation.

## Current inventory

| Capability | Evidence state | Code/evidence and limit |
|---|---|---|
| React dashboard and live Core | source_present | `frontend/src/components/EnergyCore.tsx`, `views/Dashboard.tsx`; actual UI/audio acceptance is separate. |
| ADEX/MIMI themes and switching API | source_present | `backend/adix/personas.py`, frontend theme/state code; selection does not grant owner authority. |
| Selected-mode public voice audition/review | isolated_verified setup workflow | Fixed4 ADEX/MIMI English/Bengali phrases, exact plan consent/native setup identity, bounded/idempotent shared-router calls, separate user reviews and Stop/restart/evidence guards. Actual account/intelligibility/gender/owner acceptance pending. See `ADEX-VOICE-AUDITIONS-2026-10-29.md`. |
| Local/cloud/hybrid routing | source_present | `ai/provider_settings.py`, `ai/model_router.py`; route selection exists. |
| Strict model mode enforcement across failures | isolated_verified | Generation/streaming/planner/TTS/STT guards deny opposite-mode fallback; saved routes/deadlines/request budgets are pinned. No provider is chosen from key presence. |
| Google TTS adapter/voice map | isolated_verified boundary | One bounded async request; selected 3.8 Interactions/WAV and explicitly selected older PCM contracts validated. Puck/Aoede declarations do not establish live account availability, gender or intelligibility. |
| Shared persona/reply/STT provider policy | isolated_verified | SpeechRouter unifies persona/replies; RecognitionRouter validates exact raw words/audio SHA/provenance. Missing routes/consent/capability/quota block. No live inference acceptance claimed. |
| Local selected voice assets/engines | isolated_verified routing boundary | Existing pairs preserved. Routine worker pins English Kokoro/Bengali VITS; missing VITS fails instead of silently using Parler with a false label. Historical explicit diagnostic API remains. Real quality acceptance pending. |
| Pinned owner enrollment/diagnostics | source_present | `owner/model_service.py`, `pinned_profile.py`, `evidence_pipeline.py`, validation/enrollment services. Evidence pipeline explicitly issues no routine command grant. |
| Protected owner-only commands/dictation | source_present; real protected-route acceptance pending | Routine voice interaction is available to an authenticated local speaker without owner enrollment or pinned matching. Dictation and other high-impact routes retain separate backend authorization; no accepted per-utterance identity claim is made here. |
| Task database/history/steps/resume UI | isolated_verified | Atomic claim/attempt/lease/generation guards; restart/expiry interrupts and preserves artifacts; fresh scoped authority needed on continuation. Activity exposes blocked/error/recovery/criteria and keeps unready resume disabled. Rendered browser validation pending. |
| Durable task mode/specification | isolated_verified | Versioned immutable specs/additive migration survive restart; DB chooses mode/goal. Missing legacy spec never promotes a task. |
| Scoped execution authority | isolated_verified | Owned-review registry, immutable goal/task/project/root bindings, replay/profile/expiry/Stop denial and generation-conditional writes. Synthetic grants are explicit fixtures; no production grant is minted from diagnostics. |
| Bounded single-agent loop/tools | isolated_verified | Typed outcomes, strict scoped gateway, bounded organization preflight, current-attempt evidence and denial/race tests. This remains a bounded local execution primitive; it does not grant unrestricted external authority. The separate 25-department worker runtime is documented below. |
| Provider-aware agent planning | isolated_verified | Per-task RoutedPlannerModel uses saved mode/provider/model/consent, one deadline/request/token budget and safe codes; no implicit heuristic/direct-local path in runtime. |
| Verified task completion | isolated_verified structural boundary | Distinct block/finish; actual sealed gateway effects/current file hashes gate supported criteria. HTML/assets/canvas and bounded reports are structural only; unsupported behavior/build checks block. No whole-product acceptance from a template. |
| Stop and file publication | isolated_verified | Staged writes retain old bytes on failure; scoped guarded replacement serializes publication with revocation. Leases/CAS prevent late completion; noncooperative speech cleanup bounded2s retains ownership and denies late audio/overlap. Earlier valid writes are not rolled back. |
| Workspace/builders/specialists | source_present | Existing `workspace/`, `builders/`, `specialists/`; each supported workflow needs behavior/isolation acceptance. |
| Local Docker Desktop Linux runtime metadata | live_verified prerequisite only | Approved per-user4.97.0 setup, actual engine29.9.2 Linux metadata;0containers/0images at check, new E:/ADEX/DockerDesktopData, AutoStart=false. No privileged Docker service or TCP2375/2376 listener. Not packaged ADIX or isolated code acceptance. See `ADEX-DOCKER-SETUP-2026-10-29.md`. |
| Fixed public image and six boundary qualification groups | live_verified fixed public configuration only | Nine actual probes plus double-cancel; readonly/tmpfs/env/network/PID/CPU/OOM/deadline/owned cleanup evidence recorded,0owned containers remain. Exact image/base/source pins, local minimal CLI, journals. Real cancel race reproduced/fixed. No arbitrary client source/commands; image change requires requalification. See `ADEX-PUBLIC-WORKER-QUALIFICATION-2026-10-29.md`. |
| Bounded web/game source snapshot/static audit | live_verified public fixture integration; isolated_verified authority boundary | `build_worker/{source_contracts,source_session,task_adapter,audit_pin}.py`, selected verify_project/app wiring; separate5file source-audit-v1 pin and actual9probe/sixgroup requalification,6public source cases plus running double-cancel,0owned remain. Immutable scope/attempt/hash bindings, alias rejection, parent current-source recheck/report/seal, failed cleanup surfaces503. Actual gateway live authority was synthetic only; JavaScript/browser behavior not exercised. See `ADEX-SOURCE-AUDIT-2026-10-29.md`. |
| Constrained-worker production admission | locked; accepted owner issuer and runtime builds pending | Existing setup metadata routes/lazy panel inspect public-probe pin; stateisolation_unaccepted/execution false/acceptance not_run. Selected static adapter independently requires its own current image/qualification and registered scoped authority. Reports never grant authority; host Python pytest removed, no arbitrary client-code tool/run API. |
| Client briefs/scope history/document review/local proposal export | isolated_verified | New `agency/` repository/routes and lazy Projects panel; immutable revisions/exact digest review, native setup identity, escaped text and idempotent interrupted-request recovery. Document review never grants execution; no task/model/send on save/review/export. See `ADEX-AGENCY-BRIEFS-2026-10-29.md`. |
| Project preview origin isolation | isolated_verified headers/UI boundary | Opaque-origin iframe/CSP sandbox, connect-src none/device permissions denied for HTML/nested HTML/SVG; private APIs reject Origin:null. Existing framing restrictions retained. Live rendering and app-origin-storage compatibility unaccepted; no constrained arbitrary build worker. |
| Real Virtual Office tab/events | live_verified | `frontend/src/views/VirtualOffice.tsx` and `/api/enterprise/*` expose persisted worker telemetry, cycle control, work history, and handoffs. Browser smoke showed the War Room with 25/25 workers online; the UI now labels current blocked workers separately from cumulative approval-gated work. |
| CEO CV dossier/onboarding wizard | planned | Existing profile editor and Career CV preview are separate; first-run enterprise workflow is absent. |
| 25-department bounded worker runtime | live_verified | `backend/adix/enterprise/department_workers.py` persists all 25 worker definitions, work items, heartbeats, counters, cancellation, and handoffs. The live cycle completed 16 items and stopped 9 at approval gates; it is bounded and not an unrestricted external-action swarm. |
| Financial/external-action approval queue | isolated_verified partial | Approval-gated work is durable and blocks external effects. Exact-payload approval/reconciliation and execution of future external effects are not implemented. |
| Tauri backend lifecycle | isolated_verified build boundary | `desktop/src/main.rs` contains owned spawn/readiness/shutdown; `cargo check --manifest-path desktop/Cargo.toml` passed. Native runtime acceptance is separate. |
| Native tray/desktop overlay | planned integration | Tray file is a status/intent scaffold; frontend overlay and backend hotkey state are not fully connected to a native window. |
| Current-source standalone installer | source_present; package-built | `packaging/build_installer.py --zip-only` passed and produced `dist/ADIX-v0.3.0-Windows-x64.zip`; the source distribution requires dependency restoration and does not prove clean-Windows installation or installed EXE behavior. |
| Test HTTP/native boundaries | isolated_verified | `test_isolated_io.py`: RED6→GREEN6; HTTP/default/custom urllib and Windows shell actions stop before real sinks. Existing httpx/SMTP/SendInput guards remain. |

## Current verification record

- Latest static-audit source: **1832backendpass/0fail112.66s**, backend+four scripts
  Ruffpass, existing AnyIO warning.27selected hashes in
  `ADEX-SOURCE-AUDIT-SOURCE-2026-10-29.json`; exact public evidence and report
  `ADEX-SOURCE-AUDIT-2026-10-29.{md,json}`. New image's nine boundary probes, running
  double-cancel and six source/gateway fixtures passed;0owned containers remain.
  Review issues reproduced/fixed: per-read authority and cancelled cleanup failure;
  initial DockerCOPY traversal failure rebuilt/requalified. No final independent
  re-review claimed after last regression fix. Frontend/build/packaging unchanged;
  prior293/20 remain baseline. No real owner, voice, browser/preview or EXE acceptance.

- Prior public-worker source: **1615backendpass/0fail115.47s**, backend+script
  Ruffpass, one existing AnyIO warning. Selected14source/context/test hashes in
  `ADEX-PUBLIC-WORKER-SOURCE-2026-10-29.json`. Six actual public qualification groups
  and running double-cancel passed after observed cleanup-race repair; exact JSON
  evidence saved. Fresh review unavailable due workspace credits, root self-review
  only. Frontend/build/packaging unchanged; prior293/20 retained baseline. No ordinary
  source execution, owner, voice, browser/preview or standalone ADIX EXE acceptance.

- Prior Docker compatibility source: **1457backendpass/0fail118.60s**, Ruffpass;
  related112pass13.46s. Existing AnyIO warning. Native constructor/host-fixture REDs
  fixed, fresh read-only review found no important issue. Three source/test hashes:
  `ADEX-DOCKER-SETUP-SOURCE-2026-10-29.json`. Frontend/build/packaging source unchanged;
  previous293/20 retained baseline, not rerun. Actual Linux metadata verified;
  no image/build/run/client-source/owner/voice/browser/installed ADIX acceptance.

- Prior worker-admission source: **1439backendpass/0fail202.35s**, **293frontendpass/
  39files8.72s**, strictTS/Vite1604modules379ms, Ruffpass, **20packagingpass7.14s**.
  Existing AnyIO rewrite warning only. Fresh source review/recheck and actual RED
  cancellation/deadline/enum fixes. Selected16source hashes saved in
  `ADEX-CONSTRAINED-WORKER-SOURCE-2026-10-29.json`. Actual passive/missing-runtime
  check starts no process. No live Docker/cloud/audio/browser/installed acceptance.

- Prior Client briefs source: **1383backendpass/0fail99.27s**, **278frontendpass/
  38files8.40s**, strictTS/Vite1603modules328ms, Ruffpass, **20packagingpass7.67s**.
  Existing AnyIO rewrite warning only. Selected15source/test hashes saved in
  `ADEX-AGENCY-BRIEFS-SOURCE-2026-10-29.json`. Root self-review found/fixed actual
  interrupted review/identity-expiry bugs; independent review unavailable after
  worker credit errors. No live browser/cloud/voice/owner/installed release claim.

- Prior full audition source: **1354backendpass/0fail95.39s**, **263frontendpass/
  37files8.91s**, strictTS/Vite1602modules369ms, Ruffpass, **20packagingpass8.38s**.
  Existing AnyIO rewrite warning only. Fresh review and actual RED regressions fixed
  corrupt storage/startup and malformed frontend response handling. No live cloud,
  microphone, voice/owner quality or new installed release acceptance from these tests.

- Final frozen-source isolated backend: **1304passed/0failed90.27s**, one existing
  AnyIO rewrite warning. Log `.superpowers/foundation-accepted-source-backend.log`.
  This supersedes earlier red snapshots below.369 selected source/test/build files
  hashed in `ADEX-FOUNDATION-SOURCE-2026-10-29.json`; no user runtime included.
- Additional bounded mobile publication related50pass11.89s and deterministic
  TTS/STT expired-timeout related105pass7.02s are included in that full result.

- Final lifecycle/security/regression group: **41 passed13.91s** after observed
  resume/commit/hash RED cases and corrected Stop fixture. First final full snapshot
 1294pass/2fail249.39s and subsequent1295pass/1fail259.31s are historical failures
  corrected before the final1304pass run.
- Frontend **245 passed/35files23.91s**; strictTS/Vite1601modules532ms; Ruffpass;
  packaging **20passed12.86s**; offline Rust launcher **1passed** (no distribution build).
- Disposable real HTTP smoke: dashboard200, ADEX default, cloud-only/mic off/owner
  false, truthful blocked/interrupted, resume403/intake403, physical Stop200/no task
  insertion. Test server stopped. Browser rendering was unavailable because local
  browser use is disabled in Work settings; no viewport/UI inspection is claimed.

- Foundation Tasks1–3 combined backend: **1062 passed**,0failed66.65s; related152
  pass14.00s and Ruffpass. One existing AnyIO rewrite warning. No live cloud,
  microphone, owner acceptance or native distribution build in this checkpoint.
- Isolation plus Google TTS fixtures: **13 passed**, 0 failed, 0.17s; no real cloud,
  native input or voice inference. One existing AnyIO rewrite warning remains.
- Task0 baseline first run:973 backend passed/2 failed in133.15s. Both success-path
  fixtures lacked an AI response mock and correctly encountered unavailable
  generation. Added explicit controlled bilingual responses in those tests without
  changing production failure handling or weakening owner assertions.
- Task0 final isolated backend:**975 passed**,127.22s; frontend:**241 passed**/33files;
  strictTS/Vite:**pass**,1600modules886ms; Ruff:**pass**; packaging:**20 passed**,4.87s.
- Source/config/test fingerprint:342 files in `docs/ADEX-BASELINE-SOURCE.json`;
  SHA256 `a0ac51c621c3e98151edf894f63858c12d8b5c1b60a3195862ace1519464c340`.
- These checks do not start the app or modify private runtime preferences/profiles.

## Release blockers that must remain visible

1. Accepted backend owner issuer: real owner/non-owner/replay accuracy, calibrated
   policy and action-bound routine intake. Bypass removed; command lock remains.
2. Actual configured cloud account/model/voice availability, public English/Bengali
   auditions, intelligibility/gender and real microphone acceptance.
3. Behavior/browser/build verification and constrained execution of generated/client
   code; current completion proof is limited to supported structural criteria.
4. Rendered UI/viewport task/Stop/restart checks once browser access is available.
5. Agency delivery workflow, exact external-effect approval/reconciliation, and
   clean-Windows installer/current-source packaging acceptance. No unrestricted
   enterprise/revenue claim.

Target decisions: `docs/ADEX-DECISIONS.md`. Plan and exact next action are recorded in
`docs/ADEX-FOUNDATION-EXECUTION.md` and the current project handoff.
