# Selected-voice public audition checkpoint

29 October 2026, Asia/Dhaka. Continues foundation Tasks4/5 acceptance in the existing
Windows ADIX project. This implementation prepares user-operated quality checks;
no real cloud inference, microphone recording or voice/owner approval was performed.

## What changed

Settings → Voice & Personas now includes **ADEX & MIMI voice audition**. It previews
four exact public phrases and actual selected provider/model/voice: ADEX English,
ADEX Bengali, MIMI English and MIMI Bengali. It generates at most four clips after
explicit plan-bound consent and native Windows setup identity. Opening Settings,
refreshing status and app startup perform no audition synthesis.

The shared SpeechRouter retains configured mode/consent/voice selection, deadline,
evidence and durable daily audio reservations. No provider/model retry or fallback
was added. Persona/theme, saved diagnostic voice preference, command readiness,
microphone, enrollment and existing recordings/profiles remain separate.

Generated audio is evidence of a bounded synthesis result. After listening, the
user separately records clarity and whether the voice matches the intended persona.
These opinions do not become biometric identity, liveness or task authority. Neither
WAV headers nor a selected voice name establishes actual gender/intelligibility.

## Files and boundaries

| Files | Responsibility |
|---|---|
| `backend/adix/speech/auditions.py` | Fixed plan and selection proof, durable request IDs, max4 calls,30s/case,125s session, cancellation/restart fencing, safe results and manual reviews. |
| `backend/adix/app.py`, `schemas.py`, `owner/access.py` | Exact typed routes, CSRF/native setup identity, Stop/shutdown and sanitized validation errors. No new routine-command admission. |
| `frontend/src/components/VoiceAuditionPanel.tsx` | Explicit consent, fixed phrase/actual engine preview, native audio without autoplay, separate reviews, polling cleanup, physical Stop and stale-result protection. |
| `frontend/src/types.ts`, `api.ts`, `views/Settings.tsx` | Typed API and on-demand Settings mount; main dashboard bundle stays below500kB instead of eagerly adding the panel. |
| `backend/tests/test_voice_auditions.py`, `test_voice_audition_api.py`, `test_voice_audition_storage_shapes.py` | Synthetic service/API/consent/cancel/storage/evidence boundaries only. |
| `frontend/tests/VoiceAuditions.test.tsx`, `VoiceAuditionResponse.test.tsx` | Consent/listening/reviews, real event wiring, malformed responses, race/cleanup tests with mocked API/audio. |

API: GET `/api/speech/auditions`; POST `/start`, `/review`, `/cancel` under that
prefix; GET `/api/speech/auditions/audio/{run_id}/{case_id}`. Start/review require
temporarily verified native Windows identity plus CSRF. Cancel remains available
after identity expiry for cleanup. Fixed case IDs and canonical run UUIDs cannot
address arbitrary files. Extra request fields cannot supply text/model/voice/score.

Dedicated storage: `<selected data root>/speech/public-auditions-v1/`. No previous
runtime data is copied or reset. New generated public checks are capped at12run
folders and64 exact cancellation fences; capacity/corrupt storage blocks new work
without deleting unrelated files. There is no automatic cache-reset button in this
unit. Plan/error state exposes that limitation for explicit future maintenance.

An exact-ID cancel durably rejects its delayed start. Physical Stop always rotates
the consent epoch, including while idle; old consent cannot begin a late call.
Restart interrupts in-flight work and does not replay synthesis. Epoch-only changes
preserve valid existing clip proof; actual voice/phrase/policy changes mark it stale.
Audio hashes, request hashes and actual current selection gate playback/review.
Native previews pause for physical Stop, hidden tab, disconnect, unmount or changed
context; queued ended events cannot enable a review after Stop.

## Verification and review

- API routes first observed9RED, then67relatedpass11.76s.
- Service35newtests/related63pass9.75s. Concrete REDs covered immediate cancellation,
  mid-await replay replacing owned state, persisted raw error text and actual safe
  Google credential/quota/network code handling. No raw provider body is exposed.
- UI15newtests/related28pass1.80s; Settings10pass. Actual lifecycle/stale failures
  were fixed without loosening consent/listening requirements.
- First full backend1352pass99.02s. Fresh read-only review found malformed persisted
  non-object cases could crash app startup;2RED regressions now exercise explicit
  mapping validation, unavailable state, preserved files and no inference.
- First full frontend232pass/28fail plus27errors exposed unexpected successful JSON
  crashing the new panel and therefore Settings. Added3RED runtime-response tests;
  malformed data now produces a polite unavailable status and cannot grant consent.
  Other Settings controls and their existing assertions remain intact.
- Final focused backend50pass7.27s. Final frontend **263pass/37files8.91s**; strict
  TypeScript/Vite **1602modules369ms**; lazy panel12.35kB, main495.54kB; Ruffpass.
  Packaging **20pass8.38s**. Final full backend **1354pass/0fail95.39s**, log
  `.superpowers/voice-audition-final-backend.log`. No production source edits after
  this green full run.

Selected13 source/test files are hashed in
`ADEX-VOICE-AUDITIONS-SOURCE-2026-10-29.json`, fingerprint
`dbbcf98d7554eeb81212f27719ca1ff866fa32817b5cd86e880d9258080e27cb`.

One existing AnyIO assertion-rewrite warning remains. Tests run through
`scripts/test-backend-isolated.py`, which redirects test data and blocks real
network/native effects. Mocked WAVs are not speech-quality evidence. Rendered
browser/viewport inspection remains unverified; local browser use was disabled in
Work settings at the prior attempt and no alternate control path bypassed it.
No standalone EXE/installer was rebuilt by this unit.

## Run the actual user-operated check

1. Start current source using `Start-ADIX.cmd`.
2. In Settings → Security & Owner Verification, perform the temporary Windows
   identity check yourself. Enrollment alone does not unlock commands.
3. In AI Engine & Providers, confirm the intended mode/provider and explicitly
   saved Speech output route. A missing route/credential or unavailable model is
   reported as a blocker; a key does not choose the model automatically.
4. Open Voice & Personas → ADEX & MIMI voice audition. Read the four fixed phrases
   and actual engine/voice mapping, tick consent, then select Generate four public
   voice clips. Cloud use consumes the configured daily audio allowance; audio
   billing is not represented by the token cost estimate. No microphone is used.
5. Listen to each whole clip, select Clarity and Voice match, then save your review.
   Stop remains available during generation/playback. If configuration changes,
   refresh the plan and explicitly begin a new audition. Do not describe unreviewed
   or synthetic clips as accepted voice quality.

Next gate: actual selected-provider account and public voice results, then calibrated
owner/non-owner/physical replay acceptance and an accepted backend per-utterance
issuer. Routine microphone/intake/dictation stay locked until that gate passes.
Constrained build/behavior verification, supplied-brief agency workflow, real office
events and clean-Windows installed release remain later work.
