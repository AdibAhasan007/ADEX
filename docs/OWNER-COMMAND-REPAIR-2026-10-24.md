# Command containment and Stop repair · 24 October 2026

This continues the existing Antigravity/Codex implementation. It is a verified
containment checkpoint, not completion of ADIX's owner-only voice requirement.

## Delivered

- `backend/adix/owner/access.py` classifies API requests with a default-deny policy.
  Routine tool mutations, work-producing GETs and unknown future API routes are
  rejected before dispatch. Read-only dashboard/status data, explicit setup, fixed
  diagnostics and physical Stop remain available. Protected setup changes/tests
  require the existing temporary Windows identity check.
- Removed the enrollment-only typed/attachment interaction grant. Production unmute
  returns a lock error even with an enrolled profile. Snapshot reports
  `command_authorization_ready: false`. No request/header, diagnostic match, persisted
  preference or environment variable enables the factory-only test bypass.
- Dashboard and VoiceDock require the explicit backend capability, failing closed
  when absent. Typed chat additionally requires the typed-command preference. The
  fabricated headless PTT audio fallback is gone.
- Stop discards capture instead of calling the submit path. It invalidates late
  permission, decoding, recognition and response callbacks; stops late streams;
  aborts the browser voice request; and keeps Stop available while busy. Normal
  recorder-stop waiting is bounded. These are browser lifecycle guarantees, not a
  claim that aborting HTTP cancels every backend inference/synthesis operation.
- Runner execution uses a cancellable child task. Cancelled/interrupted state is
  terminal in the database's atomic update predicate. Checks after async stages
  reject late verification results; a cancelled verification does not replace its
  existing scaffold manifest with a completion report. The queue can resume after
  child cleanup.
- Python verification owns its asyncio subprocess rather than cancelling only a
  thread-pool future. Spawn is shielded so cancellation during creation retains
  ownership; existing bounded process/descendant cleanup runs before the child
  finishes. Repeated Stop does not interrupt cleanup.

## Verification

Commands, run from the project root:

```powershell
.venv/Scripts/python.exe scripts/test-backend-isolated.py
.venv/Scripts/python.exe -m ruff check backend scripts/test-backend-isolated.py
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

- Backend: **368 passed in 39.71s**. Production-boundary tests: 36; runner tests: 11.
- Frontend: **147 passed across 25 files**. Includes capability omission, typed-mode
  default, busy Stop, late microphone/recognition and late interaction-response cases.
- Ruff: passed. Strict TypeScript and Vite: passed, 1602 modules, 625ms Vite phase.
- `frontend/dist` was rebuilt for source mode. Existing installer/ZIP were not rebuilt.
- RED tests reproduced inappropriate command dispatch, late completion resurrection,
  an orphaned Python verifier, and stale recognition text before their respective fixes.
- Read-only review by the `command_stop_review` subagent found no introduced
  Critical/Important blocker for this scope. Its stale-recognition gap was reproduced
  and fixed. Added setup identity, missing-capability, controlled descendant,
  cancellation-during-spawn and repeated-Stop coverage from review feedback.

The isolated runner assigns temporary child-process runtime directories, removes cloud
keys, blocks real HTTP/SMTP transport, disables native hotkey/registry writes, provides
a synthetic BMP and sinks Win32 SendInput. Legacy service tests explicitly opt into
the existing factory-only test mode. Their synthetic speaker scores and mock tool
responses are **not** production authentication, real dictation, or model-quality evidence.
No live browser/hardware acceptance or installer execution was performed. No service
was restarted; no listeners on 8765/5173 were observed at the final check.

## Limits and next work

- Trusted speaker model readiness, backend ASR of the same verified utterance and
  single-use evidence bound to its transcript/action are still missing. Routine intake
  must remain locked. General diagnostic MFCC/pitch matching is not authorization.
- Synchronous generation and mobile build helpers still block the event loop and do
  not have complete cancellable-worker isolation. General parallel scheduling and
  cancelling backend conversational inference/TTS remain unfinished.
- The Python cleanup tests cover a live parent/controlled descendant, spawn cancellation
  and repeated Stop. This is not Windows job-object containment or a guarantee against
  a helper detaching after its parent has already exited. The 15-second verification
  deadline remains; timeout-path hardware acceptance was not separately measured.
- Dictation currently ignores SendInput's return count; successful service fixtures do
  not establish delivery to a real window or robust password-field protection.
- Provider ownership/settings reload/stream budget parity, Bengali worker bounds,
  acoustic activation, builders/jobs, SMTP encryption and packaging remain as described
  in `PROJECT-SCAN-2026-10-23.md`. Avatar behavior was preserved.

**Exact next implementation unit:** per-app provider settings/registry/credential
ownership and reload regression, then stream budget/usage parity and setup dependency
declarations. Preserve local-only defaults and no silent downloads/cloud fallback.
Do not unlock production command intake as part of provider work.

## Test-isolation incident

The initial, interrupted RED run did not isolate native dictation. A typed test request
entered real dictation/synthesis code; whether sample input reached a window is
unverified. Test speech output could also have used the normal runtime conversation
directory (`%LOCALAPPDATA%/ADIX/conversations`). The process was stopped. Subsequent
boundary tests use harmless dispatch handlers, and full-suite runs use the isolated
runner above. No personal runtime/profile was reset or cleaned up. This incident must
not be rewritten as a claim that no native action was attempted in this work session.
