# Owner-command boundary repair · 23 October 2026

Continue the existing application and preserve the current Antigravity UI and services.
The latest source review reproduced enrollment-only command grants, unguarded tool
routes, and Stop submitting a recording. This unit restores the product's required
fail-closed boundary; it does not claim production speaker authentication is ready.

1. Add production regression tests using temporary/injected profiles: enrollment,
   a browser token, diagnostic receipts, client scores and uploaded audio cannot open
   routine commands. Cover representative tool families and Stop/setup availability.
2. Add one default-deny backend policy before route dispatch. Keep fixed diagnostics,
   preferences, explicit owner setup and physical Stop available. Routine microphone
   arming and actions remain locked until a trusted model and backend transcript/action
   binding are implemented. Diagnostic voice matches must not mint command authority.
3. Expose the lock explicitly in the snapshot; frontend capture/typing must require
   the backend capability, never enrollment alone. Remove synthetic PTT audio fallback.
4. Repair recording discard on Stop, late microphone acquisition and stale callbacks;
   verify these with browser-component tests. Backend process cancellation is a separate
   follow-up unless completed and tested in this unit.
5. Run isolated backend checks, frontend tests, TypeScript/build and Ruff. Legacy tool
   route tests may explicitly opt into the existing factory-only test mode; they are
   service wiring tests, not production authorization acceptance. Never enable this
   mode from a header, persisted setting, environment variable or source launcher.
6. Record exact results and remaining work in the handoff and implementation status.

No real profile enrollment, microphone recording, SMTP delivery, startup change,
cloud inference, model download, installation or Git publishing is part of verification.

## Checkpoint outcome · 24 October 2026

Containment/UI Stop tasks completed, plus scoped backend child-task and Python verifier
cancellation. Final verification: 368 isolated backend tests, 147 frontend tests, Ruff,
strict TypeScript and source-mode Vite build passed. Read-only review feedback was
addressed with stale-recognition and cleanup/boundary regressions. Full results and
scope limitations: `docs/OWNER-COMMAND-REPAIR-2026-10-24.md`.

The initial RED test did accidentally enter real native dictation/synthesis; delivery
is unverified. The handoff/report retain the incident. Subsequent tests use harmless
dispatch handlers and native/network isolation. Production owner authentication and
complete cancellation of every tool family remain unfinished; intake stays locked.
