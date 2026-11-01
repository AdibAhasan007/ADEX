# Windows agentic roadmap: Step 1 execution ledger

Plan: `docs/superpowers/plans/2026-10-27-windows-agentic-roadmap.md`
Started:27 October2026, Asia/Dhaka. User explicitly authorized step-by-step work.
Branch:`codex/windows-agentic-step1`; existing dirty files preserved, no reset/commit.

## Scope and rulings

- Execute the existing implementation in place. The user requested this workspace;
  a clean worktree would omit the uncommitted Antigravity application. The new branch
  preserves it without pretending that the whole working tree belongs to this unit.
- Main/Voice runtime separation, approved voices, pinned hashes, profiles and user
  preferences remain. No models/downloads or real capture is started automatically.
- Root owns app.py, owner verifier/default-runtime tests, continuity and final review.
  Internal Bengali unit owns only test_bengali_boundaries.py/bengali.py; profile unit
  owns only Settings.tsx/OwnerProfileEditor.test.tsx; ASR unit owns only engines.py/
  new test_recognition_fallback.py. No overlapping edits.
- Ruling: existing source-mode enrollment exception violates the documented readiness
  contract. Remove the bypass rather than changing the three security assertions.
  This repairs containment; it does not establish real owner acceptance or complete
  the future trusted authorization pipeline. Keep the distinction explicit in UI/docs.
- Ruling: the legacy synchronous diagnostic facade cannot select the pinned speaker
  engine by vector length and mint receipts from client text. Pinned model work must
  stay in the existing owned worker/ASR evidence pipeline with cancellation/provenance.
- Real user-operated owner/non-owner/replay trials are an outstanding acceptance
  dependency, not something a synthetic fixture or recorded checkpoint can satisfy.

## Current evidence

- Fresh initial failing source-lock reproduction:3/3 failed (0.67s): both normal
  default factories report ready from enrollment; legacy facade returns allow with
  synchronous pinned native inference. Tests have not been weakened.
- Bengali boundary unit:RED8failed/4passed; GREEN12passed/0.29s after fixtures cover
  all3 safetensors/Transformers loader aliases. Production loader unchanged; negative
  controls for missing pread/restoration fail as intended. No environment install.
- Profile editor unit in progress:RED false save closes editor; investigating poll
  refresh replacing unsaved fields. ASR fallback coverage unit in progress.

## Implementation unit 1: automated baseline repairs

- Root added3 explicit boundary regressions. Expanded default-runtime suite observed
  RED5failed/1passed before the code repair (one existing invalidation case already
  passed). Source factories now share the same default-deny readiness; the diagnostic
  verifier cannot select/invoke the pinned native engine or publish a legacy receipt
  if pinned enrollment appears during scoring. Receipt validation snapshots once and
  invalidates earlier diagnostic receipts after switching to pinned enrollment.
- Root files:backend/adix/app.py, owner/verifier.py and
  backend/tests/test_default_runtime_lock.py. Targeted owner/security/persona set
  GREEN104passed/4.87s. This restores containment, not owner acceptance/readiness.
- Profile unit changed only Settings.tsx/new OwnerProfileEditor.test.tsx. RED false
  save closed editor; RED polling replaced edits. GREEN21focused checks and strict
  TypeScript;4 new cases cover false/rejection/success and poll retention.
- ASR unit added only test_recognition_fallback.py:12new cases;47recognition checks
  pass. Existing Antigravity VAD fallback behavior is preserved; removing the branch
  in an in-memory negative control causes3 expected failures. engines.py unchanged.
- Full isolated backend/frontend/production build/Ruff/packaging verification running.
  No private data, real capture, Windows actions, downloads or new dependencies used.

Full unit1 results:backend863passed/48.52s (one pre-existing AnyIO rewrite warning),
frontend235passed, packaging19passed/6.50s, Ruff and strict TS/Vite pass (1600modules,
483ms Vite). All11 baseline failures resolved without deleting/weakening assertions.
Independent review found no introduced bypass; it identified general late-result
Stop coverage and future owned-pipeline integration as remaining blockers.
An initial public-fixture probe script
used an incorrect service class name and stopped at import before synthesis; correct
the harness and rerun. Offline Cargo metadata works; no native EXE build/acceptance
has been claimed.

## Implementation unit 2: truthful speech failures and late-result Stop

- Corrected public local probes: Bengali Tapan synthesis25.53s/ASR18.58s and owned
  speaker evidence256dimensions succeeded44.81s total; recognized text had Bengali
  spelling errors. English Puck retry alone succeeded3.12s synthesis/14.81s ASR,
  256dimensions,18.62s total. These public synthetic phrases authorize nothing and
  do not demonstrate real owner/microphone/liveness acceptance.
- Initial English ASR failed with mkl_malloc memory allocation while an overlapping
  parallel Rust dependency build crashed in the time crate (rustc0xc0000409). The
  owned cargo invocation ended; unrelated processes/pagefile settings were untouched.
  Repeating heavy operations sequentially resolved the English probe. Native build
  is being retried with one job, offline/locked, with output in Temp. No dependencies
  or models downloaded. Treat the first build failure as evidence, not a passed EXE.
- ASR agent hit credits after writing failing tests but before code. Root inspected
  saved state and took over recognition_service.py/test_backend_recognition.py.
  RED17failed/27passed, GREEN56ASR+fallback checks. RecognitionError now has controlled
  codes and safe messages; bounded raw worker detail remains only in exception cause.
- app.py maps memory/setup/worker/timeout/busy/no-speech/language/invalid-audio to
  accurate status+detail/code/stage, logs only a controlled code and never echoes
  worker stderr or recording contents. New API regressionRED16fail→GREEN16pass.
- New general voice Stop regressionRED6fail→GREEN6pass across late ASR/model/TTS and
  mute/stop_all. Epoch checks prevent late native dispatch, post-model side effects
  and history publication; stopped output WAV is removed. Related targeted set21pass.
- New root tests:test_voice_recognition_errors.py and test_voice_stop_epoch.py.
  Latest targeted combined error/ASR/Stop set66passed7.38s; Ruff/strict TypeScript pass.
  Full final backend suite running;235frontend/19packaging/build results remain valid.

Final unit2 full backend:902passed61.80s,0failed (one existing AnyIO rewrite warning).
Frontend235passed/33files; packaging19passed; Ruff/strict TypeScript/production build
pass. Updated normal source service started PID41096 on127.0.0.1:8765, confirms
mic=false, state=locked, readiness=false, pinned enrollment preserved. User explicitly
said they can perform actual microphone checks now; provided Settings→Security→
Verify Windows identity→Try voice checks steps. Recording and native identity are
user-operated; no test result has yet been received. Do not infer acceptance.

Native preflight update: offline/locked Cargo test --no-run with1job succeeds in
1m49s after compiling the existing dependency graph. This produces a test executable
for the unchanged source-mode Tauri host; it does not implement backend supervision,
portable runtime distribution or the release installer. Preserve this distinction.

## Next action

### Unit3 implemented: Prepare phrase stale-report recovery

Latest human feedback confirms an English recording completed with similarity
returned, Phrase match No and Wake phrase Not matched (wake-name prefix mistranscribed).
Private similarity values are not recorded here. This is real workflow evidence,
not accepted identity/liveness. Inspect domain vocabulary using public fixtures
and negatives before changing ASR; do not weaken wake matching to hide the error.
Current recognizer settings/weights/thresholds unchanged. Collect the remaining
bilingual baseline. A separate IAB attempt hit system permission denial, while
Windows read-only global/user/desktop mic flags are Allow and user completed a
measurement. No permission changes; distinguish embedded-browser permissions from
the app's backend or general Windows microphone availability.

User confirms phrase and Record now show. Browser observed the generated phrase
and Record, then Waiting for microphone permission after the user's own click.
No root consent/capture action. Provided Record→read full phrase→Finish instructions;
async result question pending. Do not claim owner/liveness acceptance from Prepare.

Latest verification:full907backend pass66.30s,238frontend/33files pass; Ruff/strict
TS/Vite pass1600modules424ms. Earlier905/1failure traced to a live-DNS-dependent test;
exact DNS response unknown. Controlled resolver fixture replaces only external DNS
in that case, adds unresolved-host denial and leaves production security unchanged.
46provider checks pass. Independent review confirms recovery race is addressed.

Old owned service stopped after capture=false/check_running=false; updated service
PID41196/session56304 is running and frontend reloaded. Report was already collecting
before restart, with a successful user-operated submit. Browser shows one English
owner comparison and Prepare control/new archive text. No metrics/profile copied
or changed by root. User has been asked whether repaired Prepare shows the phrase/
Record; reply pending. Command readiness remains false. Do not archive the newly
collected comparison simply because the earlier stale state required recovery.

User could not prepare the first real English phrase. Actual browser/backend
inspection found a stale comparison report after current pinned enrollment/model
restoration. No real trial had run, and no profile needs resetting. Keep the
challenge guard; provide explicit non-destructive recovery. reset now archives the
encrypted report by sibling rename, refusing nonregular sources/existing targets;
failure preserves current bytes. API maps archive I/O failures to safe503. UI shows
Archive old checks and enrollment-preservation text. Independent review found an
initial-status/Prepare race; new delayed/error-status tests reproduce it, and Prepare
now waits for status with a visible retry. No automatic consent/capture.

Tests: initial archive preservation/failure2RED→GREEN; API archive failure1RED→GREEN;
service/API49pass. Frontend stale recovery1RED→GREEN, delayed/failure status2RED→GREEN;
14focused pass (an initial helper used findBy under fake timers and was corrected
to await React's microtask flush). Full backend905pass/1failure86.28s, existing
remote-DNS SSRF case under investigation; full frontend/build rerun active. Production
SSRF policy unchanged. No real private report has been moved/deleted by this unit.

Running servicePID41096/session42183 still uses OLD delete-style reset. Restart it
after checks before offering Archive; fresh backend requires user Windows identity
verification again. Profile remains. Native source host actual dev EXE also built
offline/locked1job19.93s; file exists desktop/target/debug/adix-desktop.exe. This is
neither owned backend lifecycle nor a standalone installed product acceptance.

Full unit checks and independent recovery review are complete. Latest safe status:
collecting/running=false, owner English2/Bengali0, command readiness=false. Await
user's requested বাংলা phrase/Record/Finish result, continue the held-out baseline,
then evaluate ASR name vocabulary on public fixtures/negative controls. Preserve
current measurements and enrollment; do not loosen wake matching or enable routine
intake from these observations. Native lifecycle work remains the next independent
implementation task in the existing host, not an installed product claim.
