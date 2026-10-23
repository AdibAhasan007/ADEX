# Implementation Plan: Guided Owner Voice Enrollment Flow & Command Intake Unlock

**Date:** 19 October 2026  
**Scope:** Phase 2, Step 5 of Voice Architecture Roadmap  

---

## Proposed Changes

### 1. Schemas & Store
- Update `backend/adix/schemas.py`:
  - `EnrollmentSample`: `language: Literal["bn", "en"]`, `audio_base64: str`, `prompt_id: str | None = None`
  - `OwnerEnrollmentRequest`: `samples: list[EnrollmentSample] | None = None`
  - `TaskRequest`: `text: str | None = None`, `input_source: str | None = None`, `audio_base64: str | None = None`, `request_id: str | None = None`
- Update `backend/adix/store.py`:
  - Add `create_task(title: str, stage: str = "Queued") -> dict` method for recording accepted verified tasks in SQLite.

### 2. Verifier & Capture Controller
- Update `backend/adix/owner/verifier.py`:
  - Cache recent allowed verifications in `self.verified_receipts` dictionary `dict[str, tuple[float, VerificationResult]]` with TTL (30 seconds).
  - Add `validate_receipt(request_id: str) -> bool` to check if a `request_id` was verified by the backend as `allow` within the last 30s.

### 3. Application API Endpoints (`backend/adix/app.py`)
- Implement real `POST /api/owner/enroll`:
  - Preserves 501 status code when body has no samples or is empty (backward compatibility with existing security tests).
  - Verifies Windows Identity is in `"verified"` state (returns 409 if not).
  - Validates samples list: minimum 3 samples, at least 1 Bengali and at least 1 English.
  - Decodes PCM WAV samples, runs `AudioQualityGate.validate`, extracts 192-dim embeddings.
  - Evaluates cross-sample consistency (pairwise cosine similarity $\ge 0.65$).
  - Enrolls and encrypts profile using `OwnerProfileStore.enroll(...)`.
- Update `POST /api/requests`:
  - Requires enrolled owner profile (`profile_store.is_enrolled()`). Returns 403 if unenrolled.
  - Gated against client assertions: rejects any attempt to assert verification without backend verification.
  - Rejects typed commands if `typed_commands` setting is False (default).
  - Accepts verified voice commands via `audio_base64` or valid `request_id` from recent verification.
  - Queues task via `store.create_task(...)` and returns 200.

### 4. Frontend Guided Enrollment Flow
- Update `frontend/src/types.ts`:
  - Add `EnrollmentSample`, `EnrollmentRequest`, and enrollment status types.
- Update `frontend/src/api.ts`:
  - Add `enrollOwnerVoice(samples: EnrollmentSample[])` function.
- Update `frontend/src/views/Settings.tsx`:
  - Add Guided Enrollment Modal with 4 bilingual prompts (2 Bengali, 2 English).
  - Integrated recording / sample capture and completion submission.
- Add/update frontend tests in `frontend/tests/OwnerProfile.test.tsx`.

### 5. Backend Tests & Verification
- Create `backend/tests/test_owner_enrollment_flow.py` covering:
  - 501 on empty/legacy payload.
  - 409 when Windows identity is not verified.
  - 422 on too few samples or missing language.
  - 422 on low audio quality (silence/clipping).
  - 422 on cross-speaker inconsistency.
  - 200 on valid bilingual enrollment.
  - 403 on command intake when unenrolled.
  - 403 on typed command or client assertion.
  - 200 on command intake with verified audio or valid `request_id`.
- Run full pytest suite, Ruff, frontend tests, and production build.

### 6. Documentation
- Update `Documatiation.md`, `docs/IMPLEMENTATION-STATUS.md`, and `docs/PROJECT-HANDOFF.md`.
