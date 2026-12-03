# Guided owner validation and truthful wake behavior

26 October 2026. Continue the existing implementation under the user's standing
authorization for routine design/implementation and their Siri-like activation request.

## Intended behavior

Existing four-sample encrypted enrollment is preserved. Settings offers an explicit
Windows-verified voice-check dialog: owner, consenting non-owner, or physical playback;
Bengali/English; a short server challenge before recording. Capture is explicit and
bounded, and Stop/close/identity expiry cancel it. No background microphone starts.

The backend runs pinned speaker extraction and offline ASR on identical bounded WAV
bytes. It validates provenance, identity/profile stability, challenge expiry and
single-use state. The UI shows actual transcript, phrase error and speaker similarity.
Playback instructions are not treated as an expected transcript. Labels and consent
are self-reported; these trials cannot prove physical liveness.

After at least two distinct owner and two non-owner clips in each language, the
report may show a descriptive midpoint if their measured scores separate. This is a
candidate fitted to these observations, not independent threshold validation or a
command grant. All states keep authorization_ready=false and liveness=not_validated.
Only encrypted bounded metadata is retained under normal runtime; no raw audio,
transcript, account SID or vectors are retained by the report. A changed profile or
model invalidates prior results. Resetting results preserves enrollment.

Remove the previous wake detector's spectral guess and unowned synchronous ASR
fallback. A text phrase matcher is only a diagnostic; raw audio detection reports
unavailable until an actual owned, evaluated keyword pipeline exists. No arbitrary
substring can count as Hey ADIX. Production command intake stays locked.

## Parallel ownership

- Root: API/schema/access integration, integration regressions, documentation/checks.
- owner_validation_core: new validation service and dedicated service tests.
- owner_validation_ui: new dialog/test/CSS, Settings/api/types only.
- wake_design_review: wakeword.py and wake tests; one existing spectral-test update.

## Verification

Use scripts/test-backend-isolated.py for every backend pytest invocation. Verify
CSRF/default lock, malformed private input redaction, worker failure, expiry,
profile replacement, duplicate WAV/PCM, exact cancellation and Stop/reset/shutdown.
Run frontend tests/build, lint and packaging checks. Render the built UI without
starting actual microphone capture. Record actual outcomes in handoff/status.

## Remaining acceptance

User-operated real owner/non-owner/playback trials are required. Continuous custom
Hey ADIX keyword detection, calibrated independently tested policy, a defensible
liveness approach and complete per-utterance action dispatch remain separate work.
Synthetic regression tests cannot satisfy them. Native devices/toolchains, clean
installation and the wider product roadmap are not completed by this unit.

Apple's published designs separate wake phrase detection and personalized speaker
recognition: https://machinelearning.apple.com/research/personalized-hey-siri and
https://machinelearning.apple.com/research/voice-trigger (read 26 October 2026).
