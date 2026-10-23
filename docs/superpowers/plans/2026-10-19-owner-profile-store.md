# Owner Profile Store & Enrollment Gate — Implementation Plan

> **For agentic workers:** Execute this bounded unit within the existing architecture.
> Maintain Bengali/English scope, offline-only requirement, and invariant voice locks.

**Goal:** Provide OS-protected encrypted local storage for owner profile metadata/embeddings
via Windows DPAPI, and gate enrollment and reset behind the verified Windows identity check.

**Spec:** `docs/superpowers/specs/2026-10-19-owner-profile-store-design.md`.

## Tasks

- [x] Task 1: DPAPI Crypto Wrapper (`backend/adix/owner/crypto.py`)
  - Implement `protect(data: bytes) -> bytes` and `unprotect(ciphertext: bytes) -> bytes` using Windows DPAPI (`CryptProtectData`/`CryptUnprotectData` via `ctypes`).
  - Safe error handling, zeroing temporary buffers, test environment mock support.
  - Test: `backend/tests/test_owner_crypto.py` (round-trip, tamper detection, invalid input).

- [x] Task 2: Encrypted Profile Store (`backend/adix/owner/profile.py`)
  - Implement `OwnerProfileStore`: `load()`, `save()`, `enroll()`, `reset()`, `is_enrolled()`, `status()`.
  - Atomically write to `%LOCALAPPDATA%/ADIX/owner_profile.enc`.
  - Validate schema: `version`, `owner_sid`, `enrolled_at`, `sample_count`, `languages`.
  - Test: `backend/tests/test_owner_profile.py` (persistence, recovery from corrupt file, SID binding).

- [x] Task 3: API Endpoints & Gate Enforcement (`backend/adix/app.py`)
  - Integrate `OwnerProfileStore` into FastAPI lifespan and snapshot (`voice.owner_enrolled`).
  - Implement `GET /api/owner/profile/status`.
  - Implement `POST /api/owner/enroll`: requires session token + verified identity state from `OwnerIdentityChecks`; kept 501 fail-closed until real speaker audio/embedding models exist.
  - Implement `DELETE /api/owner/profile`: requires session token + verified identity state.
  - Test: `backend/tests/test_owner_enroll_api.py` (auth checks, 409 without verified identity, voice gates invariant).

- [x] Task 4: Frontend Settings Integration (`frontend/src/`)
  - Update `OwnerIdentitySnapshot` / add `OwnerProfileStatus` in `frontend/src/types.ts`.
  - Add API client calls in `frontend/src/api.ts` (`ownerProfileStatus`, `resetOwnerProfile`).
  - Update `Settings.tsx` Owner profile section with status badge (Enrolled / Setup Needed) and reset button (active only when Windows identity verified).
  - Test: `frontend/tests/OwnerProfile.test.tsx` (renders status, triggers reset, handles errors).

- [x] Task 5: Full Verification, Documentation & Handoff
  - Run full backend tests (148 passed), Ruff (all checks passed), frontend tests (46 passed), and production build.
  - Update `docs/PROJECT-HANDOFF.md`, `docs/IMPLEMENTATION-STATUS.md`, and `Documatiation.md`.
