# ADEX foundation implementation and verification

29 October 2026, Asia/Dhaka. Existing branch `codex/windows-agentic-step1`.
All user/Antigravity work remains in the same dirty checkout; no reset, stage,
commit, push, runtime relocation or credential/profile migration was performed.
This is source verification, not installed enterprise release acceptance.

## Delivered architecture

The existing React/FastAPI/SQLite/Tauri application is retained. A saved versioned
TaskSpec chooses execution mode, provider policy, provenance and named acceptance
criteria. It never grants identity. The backend owner-review registry alone can
issue immutable task/project/goal/root/profile/expiry/Stop-bound authority. Its
production evidence acceptance is still false, so routine intake/mic remain locked.

The runner atomically claims a persisted attempt/lease, injects the selected bounded
planner adapter and routes typed decisions through the scoped gateway. Finishing
requires current-attempt owned effects plus a supported verifier over current file
bytes. Unsupported execution/behavior checks block. Restart/Stop retires authority;
saved outcomes survive, and retry does not replay them automatically.

Persona activation and spoken replies share SpeechRouter and actual selected
provider/model/voice evidence. RecognitionRouter preserves original audio hashes,
raw words and selected recognizer revision independently of speaker identity. Modes,
consent, capabilities and durable allowances apply to reasoning and speech. A cloud
credential cannot silently choose a model or start local fallback. The prior Core,
themes, memory, skills, existing assets and stored preferences are retained.

## Main source files

| Area | Created/modified files and purpose |
|---|---|
| Task metadata/persistence | `backend/adix/agent/task_spec.py`, `store.py`: immutable schema, additive migration, DB-authoritative mode, attempts/leases/generations/records. |
| Authority | `agent/authority.py`, `contracts.py`, `permissions.py`, `owner/evidence_pipeline.py`: owned review consumption, immutable scoped grants, replay/expiry/profile/Stop validation. No diagnostic-to-identity conversion. |
| Planner/model policy | `agent/model_adapter.py`, `planner.py`, `ai/model_router.py`, OpenAI/Claude provider constructors: explicit selected policy, bounded requests/tokens/deadline, typed outcomes, no hidden SDK retry. |
| Tool evidence/completion | `agent/tools.py`, `verification.py`, `engine.py`: sealed result identity, bounded safe effects, current hashes, named structural verifiers and truthful completion. |
| Execution/publication | `tasks/runner.py`, `workspace/manager.py`: transactional claims/CAS, constrained routine workflows, atomic guarded writes, stale-result denial and limited legacy draft evidence. Mobile scaffold publication uses parent-owned staging, not direct accepted-project writes. |
| Shared speech | `speech/router.py`, `google_tts.py`, `conversation_worker.py`, `selected.py`, `personas.py`, `app.py`: explicit voice identity, validated format/request/audio, failed activation retains persona, bounded cancellation, exact local engine. |
| Recognition/diagnostics | `speech/cloud_recognition.py`, `recognition_router.py`, `recognition_context.py`, `owner/validation_service.py`, `app.py`: exact words/audio/provenance, no challenge answer leakage or alias-inflated phrase scores, stale comparison context. |
| Budgets/settings | `ai/usage_tracker.py`, `provider_settings.py`, `frontend/src/components/SpeechRoutingSettings.tsx`, `AIProvidersSettings.tsx`, `OwnerVoiceValidationModal.tsx`, `views/Settings.tsx`: explicit speech routes/recording consent and durable daily reservations. Unknown audio cost remains unknown. |
| Task UI | `frontend/src/types.ts`, `useAdix.ts`, `views/Activity.tsx`, `views/Dashboard.tsx`: real blocked/interrupted stages, errors, recovery, acceptance summaries and locked unready resume. |
| Launch/test isolation | `scripts/run.py`, `desktop/src/main.rs`, `scripts/test-backend-isolated.py`, `.gitignore`: production environment bypass removed, HTTP/native guard coverage expanded and private runtime ignored. |
| Continuity | `ADEX-DECISIONS.md`, `ADEX-CAPABILITIES.md`, `ADEX-FOUNDATION-EXECUTION.md`, `PROJECT-HANDOFF.md`, `IMPLEMENTATION-STATUS.md`, `README.md`, foundation plan checklist. |

Tests include new task-spec/authority/provider dispatch, planner outcomes/verifier,
completion/lease/publication, speech/recognition policy, cancellation/engine/timeout,
audio budgets, runtime mode and frontend lifecycle/settings fixtures. Older success
fixtures were migrated to explicit synthetic model/owner evidence or supported draft
criteria; production locks and failure assertions were retained.

## Verification results

Final frozen-source full backend: **1304passed/0failed90.27s**. Mobile publication
repair passes50related checks11.89s; TTS/STT timeout repair passes105related7.02s.
Earlier failures below were corrected before this full run. Selected369 source/test/
build files are hashed in `ADEX-FOUNDATION-SOURCE-2026-10-29.json`, fingerprint
`3c190f5b1d3c17e5e17e89da49c3f982d406d53afc376838a1d9d5002b8d8cf1`.

| Check | Observed result |
|---|---|
| Isolated backend full | 1304pass/0fail90.27s; one existing AnyIO rewrite warning. Last pre-fix1295pass/1failure revealed swallowed recognition timeout, then deterministic RED2 and related105pass7.02s fixed both speech routers. |
| Lifecycle/authority/Stop/commit races | 41pass13.91s after observed RED cases and corrected supported-workflow Stop fixture. |
| Frontend suite | 245pass,35files,23.91s. |
| TypeScript/production frontend build | Pass;1601Vite modules;532ms build. |
| Ruff | Pass after final mobile/timeout changes. |
| Packaging tests | 20pass12.86s; no installer generated. |
| Offline native launcher test | 1pass; inherited test bypass explicitly removed. No native distribution build. |
| Disposable real localhost HTTP | Dashboard200; ADEX default; cloud-only/mic-off/owner-false; blocked/interrupted persisted; resume403/intake403; physical Stop200; no inserted task. Server stopped. |
| Rendered browser/viewport QA | Not exercised: local browser use disabled in Work settings. Setting preserved; HTTP/jsdom results are not visual inspection. |

Backend tests use `scripts/test-backend-isolated.py`, not raw repository-wide pytest:
it redirects test data and blocks real cloud/native effects, including urllib,
httpx/httpx2, SMTP, browser shell-open and native input. One existing AnyIO assertion
rewrite warning remains. A mistakenly unscoped collect-only command also discovered
vendor test collection errors; those are outside the backend suite, not repaired or
counted as backend failures. Full suite targets are explicit in the runner.

Fresh review/regressions corrected late fsync replacement after revocation,
noncooperative speech cleanup, false VITS-vs-Parler metadata, stale completion
reporting, resume/Stop races, self-manifest digest drift and expired timeout contexts
despite cancellation-swallowing workers. Scoped publication does not roll back
previously valid writes. It only prevents revoked/invalid future publication.

## Remaining acceptance gates and next work

1. Validate the actual selected provider account/model and public ADEX/MIMI phrases
   in both languages; inspect intelligibility, gender, latency and failure behavior.
   WAV/header/model labels and synthetic samples cannot establish this.
2. Complete calibrated backend owner/non-owner/physical replay acceptance and an
   accepted per-utterance issuer before unlocking microphone/routine commands or
   dictation. Keep native Windows setup and physical Stop available. Do not turn a
   diagnostic similarity score into authorization.
3. Rendered task/Stop/restart and responsive UI checks remain pending browser access.
4. Implement the constrained build worker and actual browser/behavior verifiers,
   then the supplied-brief agency workflow: scope/proposal drafts → bounded web
   artifact → actual verification → preview/export → delivery/invoice drafts.
5. Build the current-source Windows EXE/installer with private data excluded and
   perform clean-Windows lifecycle/update/data-preservation acceptance. Source
   launcher and offline Rust unit test are not an installed release.
6. Add real Virtual Office/role/approval events and department adapters after the
   first workflow passes. No background outreach, auto-apply, deployment, payments
   or synthetic company progress is enabled by this checkpoint.

## Run current source

From `E:\ADEX\AI Agent`:

```powershell
Start-ADIX.cmd
# Or without opening a browser:
.venv/Scripts/python.exe scripts/run.py --no-browser

.venv/Scripts/python.exe scripts/test-backend-isolated.py
.venv/Scripts/python.exe -m ruff check backend
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
.venv/Scripts/python.exe -m pytest packaging/tests -q
```

Saved runtime data/model paths/settings are preserved. Do not delete `.adix_data`,
copy encrypted credentials/profiles into a release or enable a bypass to make the
locked voice workflow appear accepted. Follow the current handoff for continuation.
