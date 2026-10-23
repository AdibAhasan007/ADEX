# Design Specification: Guided Owner Voice Enrollment Flow & Command Intake Unlock

**Date:** 19 October 2026  
**Scope:** Phase 2, Step 5 of Voice Architecture Roadmap  
**Target:** Local offline guided multi-phrase voice enrollment (Bengali & English), DPAPI-encrypted embedding persistence, and backend-owned command intake verification gate.

---

## 1. Context & Invariants

Per `Documatiation.md` §§4, 5, 6, 7, 11, 15, 17 and `AGENTS.md`:
- **Owner-Only Security Invariant:** ADIX is Adib's personal Windows assistant. Routine commands and dictation require backend-owned, per-utterance owner verification.
- **Fail-Closed Gate:** No browser token, typed text, or client-asserted match score is accepted as proof of speaker identity.
- **Bilingual Requirement:** Enrollment strictly requires at least 3 audio samples (recommended 4) with at least 1 Bengali (`bn`) and 1 English (`en`) utterance. Disallowed languages (such as Hindi) are rejected.
- **Windows Identity Prerequisite:** Initial voice enrollment and profile reset require an authenticated Windows identity check (`state == "verified"`).
- **DPAPI Encryption:** Reference speaker embeddings are stored in `%LOCALAPPDATA%/ADIX/owner_profile.enc` via Windows DPAPI bound to the owner's Windows SID.
- **Command Intake Gate (`POST /api/requests`):** Requests must be verified either by providing raw audio or by referencing a short-lived backend verification receipt (`request_id`) produced by `SpeakerVerifier.verify_utterance()` with `decision == "allow"`.

---

## 2. Voice Enrollment Pipeline

```mermaid
flowchart TD
    A[Start Enrollment] --> B{Windows Identity Verified?}
    B -- No --> C[Reject 409 Conflict: Verify Windows Identity First]
    B -- Yes --> D[Collect Audio Samples: >=3 phrases, >=1 bn, >=1 en]
    D --> E[Decode PCM16 & Resample to 16kHz]
    E --> F[Audio Quality Gate: Duration 0.5-20s, RMS >= 0.005, Clipping < 95%]
    F -- Failed --> G[Reject 422: Audio Quality Gate Error]
    F -- Passed --> H[Extract 192-dim Speaker Embeddings]
    H --> I[Cross-Consistency Check: Pairwise Cosine >= 0.65]
    I -- Failed --> J[Reject 422: Inconsistent Speaker Profile]
    I -- Passed --> K[Persist Enrolled Profile in OwnerProfileStore via DPAPI]
    K --> L[Return 200 OK: Profile Enrolled]
    L --> M[Unlock Microphone Unmute & Audio Verification]
```

---

## 3. Backend Implementation Components

### 3.1 Schemas (`backend/adix/schemas.py`)
- `EnrollmentSample`:
  - `language`: `Literal["bn", "en"]`
  - `audio_base64`: `str` (Base64-encoded PCM16 WAV)
  - `prompt_id`: `str | None`
- `OwnerEnrollmentRequest`:
  - `samples`: `list[EnrollmentSample]` (3 to 10 items)
- `TaskRequest`:
  - `text`: `str | None`
  - `input_source`: `Literal["voice", "typed"] | None`
  - `audio_base64`: `str | None`
  - `request_id`: `str | None`

### 3.2 Endpoint `POST /api/owner/enroll`
1. Validates local session token via middleware.
2. If request body is empty or lacks `samples` (e.g. `{}` or `{"name": "Adib"}`):
   Returns `501 "Voice enrollment requires real recorded audio samples in Bengali and English."`
3. Checks Windows Identity:
   If `app.state.owner_identity.snapshot().get("state") != "verified"`:
   Returns `409 "Verify Windows identity before enrolling owner voice profile."`
4. Validates samples:
   - `len(samples) >= 3`
   - At least 1 `bn` sample and at least 1 `en` sample.
   - Decodes Base64 WAV data into float32 array.
   - Evaluates `AudioQualityGate.validate(samples)`.
   - Extracts 192-dim embedding using `SpeakerEmbeddingExtractor`.
5. Cross-consistency check:
   - Evaluates pairwise cosine similarity among all extracted embeddings.
   - All pairs must meet similarity threshold $\ge 0.65$.
6. Saves encrypted profile via `app.state.owner_profile.enroll(...)`.
7. Returns enrollment confirmation and timestamp.

### 3.3 Command Intake Gate `POST /api/requests`
1. Checks that owner profile is enrolled with valid embeddings (`profile_store.is_enrolled()`). If not, returns `403`.
2. Checks input source:
   - If typed: `typed_commands` is disabled by default in settings (`403`).
   - If voice:
     - If client provides raw `audio_base64`: verifies through `verifier.verify_utterance(audio)`.
     - If client provides `request_id`: verifies against backend `recent_verifications` cache (verified as `allow` within 30s).
     - If client only asserts `verified: True` without valid backend verification: returns `403`.
3. If verified:
   - Queues task in `Store` (`create_task`).
   - Returns 200 with task status.

---

## 4. Frontend Guided Enrollment Flow

### 4.1 UI Workflow in Settings -> Owner Profile
- If not enrolled and Windows identity verified: displays `Enroll voice profile` action button.
- If Windows identity not verified: shows alert directing user to verify Windows identity first.
- Enrollment Modal / Guided Wizard:
  - 4 predefined prompt cards:
    1. Bengali (Initiation): "আমি আদিব, আমার সহকারী চালু করো"
    2. Bengali (Command): "আজকের আবহাওয়া ও কাজের তালিকা দেখাও"
    3. English (Identification): "I am Adib, unlock voice commands"
    4. English (Command): "Set a reminder for the project meeting"
  - Interactive audio recorder using `MediaRecorder` / Web Audio API.
  - Duration display, preview playback, and retry.
  - "Submit Enrollment" button active once required bilingual samples are recorded.
  - Submits to `POST /api/owner/enroll` with CSRF token.
  - Updates live state snapshot on completion.

---

## 5. Acceptance Criteria & Test Plan

1. **Enrollment Fail-Closed & Validation:**
   - Unauthenticated / missing CSRF token -> 403.
   - Legacy mock payload without audio (`{"name": "Adib"}` or `{}`) -> 501.
   - Windows identity not verified -> 409.
   - Fewer than 3 samples or single language only -> 422.
   - Silent or clipped audio -> 422 with acoustic quality gate detail.
   - Inconsistent speakers (cross-speaker audio samples in enrollment) -> 422.
   - Valid bilingual samples -> 200 with encrypted profile saved.
2. **Command Intake Gate:**
   - Unenrolled -> 403.
   - Enrolled + typed command -> 403.
   - Enrolled + client assertion (`{"verified": True}`) without backend proof -> 403.
   - Enrolled + impostor audio -> 403.
   - Enrolled + valid owner audio or verified `request_id` -> 200 with task queued.
3. **Regression Safety:**
   - All 171 backend tests and 46 frontend tests continue to pass.
