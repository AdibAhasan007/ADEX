# Owner Identity Step Implementation Plan

> **For agentic workers:** Execute the bounded unit with the existing parent implementation
> and independent non-overlapping native/frontend subtasks. Track verification and handoff.

**Goal:** Make Windows identity checking actionable in Owner profile while all voice intake
remains locked pending actual enrollment and speaker verification.

**Architecture:** Isolated native helper, memory-only single-flight controller, fixed API
and existing Settings UI. Reuse shared owned-process cleanup. No credential transport/store.

**Tech Stack:** Python3.12 ctypes/asyncio/FastAPI, React/TypeScript and existing test tooling.

**Spec:** `docs/superpowers/specs/2026-10-19-owner-identity-step-design.md`.

## Global constraints

- Personal/free/local, bn/en only; no dependency/account/global-policy changes.
- Result is informational only; micfalse, owner_enrolledfalse, requests403, enroll501,
  unmute409 remain enforced. No real credential prompt or recording during agent verification.
- Native password validation + exact account SID equality, cleanup and unlocked console.
- No browser workaround for the existing policy block; distinguish mocks/probe/manual QA.

## Review focus

- Collected credentials without account validation or wrong SID must never succeed.
- Stop during native prompt/spawn/timeout must reap only owned processes and reject late output.
- Forged client fields, stale success, restart or observed lock must not enable voice access.
- Dialog outlasts HTTP timeout: start is immediate202, controls remain usable while checking.
- Unsupported Windows provider/platform must report unavailable/failed without fallback.

## Tasks

- [x] Native boundary: `backend/adix/owner/{native.py,worker.py,__init__.py}` and
      `backend/tests/test_owner_native.py`; RED/GREEN native validation/cleanup tests.
- [x] Controller/shared cleanup: `backend/adix/owner/checks.py`, `backend/adix/processes.py`,
      speech wrapper and `backend/tests/test_owner_identity.py`; RED/GREEN protocol/lifecycle.
- [x] API: `backend/adix/app.py`, `backend/tests/test_owner_identity_api.py`; fixed request,
      status/snapshot, Stop/shutdown and invariant voice-gate tests.
- [x] Frontend: types/api/hook/Owner profile and focused tests; RED/GREEN states and Stop.
- [x] Integrate/review, full suites/build/lint, side-effect-free native probe and local API
      smoke without starting authentication; update docs/handoff with acceptance limitations.
