# ADIX offline speech milestone

Goal: make the approved local speech engines runnable and reviewable before collecting an owner voice profile.

Authority: `Documatiation.md` local speech candidates/owner gate and the user's repeated instruction to implement one step at a time, including “okay continue”. Routine technical choices are delegated. Implement inline in the existing non-Git source workspace; preserve current work. Additional design/plan approval rounds are unnecessary under the developer instruction to finish already-authorized work.

Architecture: CPU/int8 multilingual faster-whisper small; eSpeak NG baseline synthesis. A short-lived, cancellable worker generates and transcribes three fixed public phrases. Only those generated WAVs are playable. No audio upload, typed synthesis, microphone capture, owner enrollment, or command authorization route is introduced. Synthetic round trips test wiring, not real-user speech accuracy or identity.

Constraints: keep cloud inference disabled; backend-only transcription accepts bounded validated PCM; no automatic model downloads at runtime; model download is an explicit setup script pinned to an upstream revision and checksum. Do not register OS services or change PATH. Use a subprocess to release memory and support physical Stop. Restore reports without replay. Browser audio uses actual samples and stops on Stop/Mute/navigation/offline.

## Tasks

- [x] Add audio validation, offline TTS and bounded local STT adapters. Tests: reject silence/invalid channels/oversized data; synthesize valid non-silent bn/en/hi WAVs; missing weights fail without network access.
- [x] Add pinned speech setup and fixed diagnostic worker/service. Tests: public-only API, concurrent check rejection, subprocess cancellation/timeout, interrupted recovery, persistence error visibility, owner gate unchanged, missing audio returns 404.
- [x] Add Settings voice preview/results and real playback meter. Tests: unavailable/loading/results controls, local source selection and Stop/unmount/offline cleanup. Keep playback user-initiated.
- [x] Install weights and evaluate three fixed synthetic phrases; measure timings/resources, inspect recognition quality, explicitly report mistakes. Test cancellation against a real process.
- [x] Full backend/frontend suites, build, npm audit, dependency consistency and basic Python lint.
- [ ] Desktop/mobile browser interaction, playback and console checks — blocked by IAB security policy refusing the existing connection-error page. No workaround attempted; no new rendered UI verification claimed.
- [ ] Independent source review — reviewer workspace credits exhausted before review could run. Local source review and regression tests completed; independent review not claimed.

## Review focus

1. Cancel before subprocess assignment cannot leave a worker alive; stopping an old run cannot delete a new run's output.
2. Corrupt/partial model files do not appear ready; runtime never fetches remote assets.
3. Worker failure or report-write failure remains recoverable and cannot skip cleanup.
4. WAV delivery cannot escape the fixed current-run directory or serve personal files.
5. Preview playback cannot continue after physical Stop, route unmount, offline transition, or a new preview; failed play is visible and resets the meter.

## Execution ledger

- Scope: this completes speech engine setup and public diagnostics. Windows reauthentication, encrypted owner embeddings, real owner/non-owner trials and voice command dispatch remain the next dependency; they require the user's actual participation. No surrogate voice will be enrolled.
- Design choice: small CPU/int8 shares the laptop with the existing GPU LLM without adding CUDA/cuDNN dependencies. eSpeak is a robotic baseline from the approved design; higher-quality voices can be evaluated later.
- Adapters: six initial missing-module failures became six passes with real synthesis and PCM validation. Service/API: four initial failures became passes; additional bounds, recovery and lifecycle tests followed.
- Source review found repeated concurrent Stop could cancel cleanup itself and orphan a late-spawned worker. A real-process regression failed with a surviving process, then passed after guarding repeated cancellation and shielding cleanup. Deadline cleanup also verified RED→GREEN.
- Full current suite: 51 backend + 23 frontend = 74 passing, with one already-documented upstream test deprecation. Build, npm audit (zero findings), pip check and selected Python lint pass.
- Live evaluation: English fixed sample matched; Bengali was repetitive/wrong-script; Hindi had multiple errors. VAD/beam/language-hint probes did not fix Bengali and were not adopted. Mismatches are now explicit quality flags, backed by failing-then-passing tests. Speech engines are diagnostic-only; no owner task gate was relaxed.
- Live cancellation: check running → Stop → cancelled; no worker remained and microphone stayed off. Evidence and exact timings/resources are in `docs/OFFLINE-SPEECH-EVALUATION.md`, `docs/speech-evaluation.json` and `docs/speech-cancellation.json`.
- Ruling: use API/component/real-process checks as the safe partial verification after browser authority was refused; rendered playback/layout QA remains outstanding, not substituted by 0.2 screenshots. Cost if wrong: browser/device-specific issues can remain until that check is performed.
- Ruling: continue local source review after the independent reviewer was unavailable due to quota; do not repeatedly dispatch the same blocked reviewer. Cost if wrong: an independent reviewer may still find issues not covered by the current tests.
