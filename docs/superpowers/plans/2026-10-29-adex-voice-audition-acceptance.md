# Selected voice audition acceptance Implementation Plan

> **For agentic workers:** Use executing-plans with non-overlapping bounded internal workers. Keep the existing dirty checkout; do not reset, stage, commit or push.

**Goal:** Make the already-approved bilingual ADEX/MIMI public-phrase acceptance gate usable in Settings without enabling routine capture or claiming owner identity.

**Architecture:** A fixed four-case setup service uses the existing SpeechRouter and durable audio allowance. User consent binds the exact server-provided phrase/selection plan. Generated audio, safe measured synthesis results and subjective user reviews remain distinct. Existing persona/conversation routing and security stay intact.

**Tech stack:** Existing Python/FastAPI/SQLite-adjacent JSON diagnostics, React/TypeScript/Vitest. No new dependency.

**Spec:** Foundation Tasks4/5 live acceptance gates, docs/ADEX-DECISIONS.md D03–D07/D10/D15, current handoff. Routine design choices are authorized by AGENTS; no repeated design approval required. This unit prepares a user-operated check; no live/cloud/microphone acceptance is performed automatically.

## Constraints and interfaces

- Fixed cases only: adex_en,adex_bn,mimi_en,mimi_bn. No caller-supplied text/model/voice or private recording. Preview all exact phrases and actual VoiceSelection before consent.
- GET `/api/speech/auditions` is status-only. POST start/review require verified native Windows setup identity plus CSRF; cancel/audio stay available for owned setup cleanup/playback. No owner-command grant or persona/theme commit.
- Start body: canonical `request_id`, `plan_digest`, strict `consent=true`; extra fields rejected. Maximum4 syntheses/session, no retries/fallback, per-case deadline30s, session bound125s. Existing SpeechRouter daily request reservation applies.
- Snapshot: `{plan:{digest,ready,mode,error_code,cases},run:null|{run_id,plan_digest,state,started_at,finished_at,error_code,cases}}`.
- Plan case: `{id,persona,language,text,selection}` where selection is the existing VoiceSelection mapping or null when unavailable.
- Run case: `{id,state,selection,audio_url?,elapsed_ms?,error_code?,review:{clarity,voice_match}}`. Clarity enum not_reviewed/clear/unclear; voice_match enum not_reviewed/matches/does_not_match. Reviews are user opinions, never automated voice/identity approval.
- Service `VoiceAuditions(speech_router,output_dir)` exposes snapshot(),start(request_id,plan_digest,consent),review(run_id,case_id,clarity,voice_match),audio_path(run_id,case_id),async cancel(request_id=None),async close(). User start is idempotent by UUID; changed consent/selection plan rejects before requests. Error `.code` is safe/public, no raw provider/private bodies.
- Persist safe result metadata atomically; restart marks in-flight interrupted and never resumes calls. New dedicated diagnostic directory; do not read/copy/reset existing private runtime. Bound generated-cache capacity and fail clearly rather than deleting unrelated data.
- Stop cancels the session, retains owned synthesis cleanup, rejects late publication/reviews. Shared speech contention must not cancel another caller's audio. Recheck policy/evidence before publication and playback/review.
- Ruling: exact-ID cancel durably fences a delayed start; global Stop/startup rotates consent epoch. Epoch-only changes do not invalidate already generated proof, so backend run.stale compares actual phrases/selection and is authoritative for playback/review. This prevents late paid calls without discarding valid saved public clips. Capacity12 runs/64 exact cancel fences is explicit and fails closed; no automatic private data deletion.
- UI mounts only in Voice & Personas, no autoplay, no microphone; explicit consent/start, actual status, four native audio controls and separate manual review selectors. Changing plan or run resets consent/listening UI. Poll only while active, clean timers/unmount and stale async results.

## Review focus

1. Saved cloud/local mode changes between consent and a later case: stop the run, no opposite-mode call or ready claim.
2. Repeated start/Stop/HTTP caller cancellation: bounded owned cleanup, no duplicate paid call or late audio.
3. Tampered/old result/audio/plan metadata after restart: fail closed, preserve existing data and avoid invented acceptance.
4. User reviews and WAV headers cannot become owner authority or automatic gender/intelligibility acceptance.
5. Settings opened before provider/identity ready: actionable setup state; no background inference or fake play buttons.

## Task1: Fixed service and evidence persistence

Owner: bounded worker only `backend/adix/speech/auditions.py`, new `backend/tests/test_voice_auditions.py`.

- [x] Read existing SpeechRouter, persona, diagnostics and isolated fixture boundaries.
- [x] Add RED tests: fixed plan/no network; strict consent/idempotency/stale-plan; all pairs/evidence; failure/Stop/policy races; restart/reviews/path/capacity bounds; no persona/owner readiness mutation.
- [x] Implement the bounded shared-router service and safe persistence.35 new service tests; missing-module/concrete race/privacy/provider-code REDs -> related63pass9.75s, Ruffpass.

## Task2: API and lifecycle integration

Owner: root `backend/adix/{app.py,schemas.py,owner/access.py}`; new API tests.

- [x] Add RED endpoint tests: CSRF/Windows identity, strict fixed request fields, audio ownership, request lock unchanged, Stop fanout, restart/no replay.
- [x] Instantiate service with shared speech router and dedicated data directory; Stop/shutdown cancel before router closure. Add exact setup access rules and routes. Existing API contracts remain.
- [x] Run API/command-lock/owner/Stop regressions; initial9RED, integrated67pass11.76s. No actual cloud or private data.

## Task3: Settings audition panel

Owner: bounded UI worker only new `frontend/src/components/VoiceAuditionPanel.tsx` and `frontend/tests/VoiceAuditions.test.tsx`. Root owns api.ts/types.ts/Settings.tsx wiring.

- [x] Add RED tests for unconfigured/identity/consent state, no automatic start, four voices, safe failure, pending/manual review truth, Stop and stale poll/unmount.
- [x] Implement standalone component using agreed typed API; use existing Settings styles/native audio without new dependency or main-dashboard layout change.
- [x] Wire methods/types and Voice & Personas panel.15 new tests/related28pass1.80s, Settings10pass; strictTS/Vite1602modules540ms. Full frontend is active.

## Finish

- [x] Fresh source review of cross-service cancellation, paid calls/consent and false acceptance boundaries. Corrupt-case startup P2 fixed with2RED→GREEN; malformed-response UI crash fixed with3RED→GREEN. No further actionable finding.
- [x] Full isolated backend1354pass95.39s, Ruffpass, frontend263pass8.91s, strictTS/Vite1602modules369ms, packaging20pass8.38s. No new dependency or live inference.
- [x] Update handoff/status/capabilities with exact results and next real user-operated voice/owner/EXE gate. Report `docs/ADEX-VOICE-AUDITIONS-2026-10-29.md`; live acceptance remains incomplete.
