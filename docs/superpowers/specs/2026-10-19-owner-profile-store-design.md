# ADIX Owner Profile Store & Enrollment Gate — Design Specification

## 1. Intent and Scope

The user requested starting the remaining work. In Phase 2 (Owner Voice Pipeline), Step 1
(Windows current-account identity check) is verified. This unit (Step 2) establishes the
local encrypted owner profile store and gates the enrollment/reset lifecycle behind the
authenticated Windows identity check.

No unauthenticated user or forged client payload can enroll as the owner or reset the profile.
Microphone capture stays off and command intake (`/api/requests`) stays locked (`403`) until
the full per-utterance speaker verification engine is integrated in subsequent steps.

## 2. Cryptographic Protection at Rest (DPAPI)

The owner profile at rest contains sensitive owner metadata and future speaker embeddings.
To ensure local-first security without asking the user to manage master passwords or storing
plaintext symmetric keys in config/code, ADIX uses **Windows Data Protection API (DPAPI)**:
- Windows API: `CryptProtectData` and `CryptUnprotectData` via `ctypes.windll.crypt32`.
- Keys are tied to the user's logged-in Windows account and protected by OS credentials.
- Profile storage path: `%LOCALAPPDATA%/ADIX/owner_profile.enc` (outside workspace source).
- An explicit test/non-Windows fallback adapter is provided for isolated automated testing,
  while native DPAPI is validated on Windows.
- Corrupted, tampered or truncated ciphertexts fail closed (raise `ValueError` / return `None`).

## 3. Owner Profile Data Structure

The decrypted profile contains:
```json
{
  "version": 1,
  "enrolled": true,
  "owner_sid": "S-1-5-21-...",
  "enrolled_at": "2026-10-19T03:52:00Z",
  "sample_count": 0,
  "languages": ["bn", "en"],
  "model": "ecapa-tdnn",
  "embeddings": []
}
```

## 4. Lifecycle & API Gates

1. **Snapshot**:
   - `GET /api/snapshot` returns `voice.owner_enrolled` matching `ProfileStore.is_enrolled()`.
   - `GET /api/owner/profile/status` returns `{enrolled, enrolled_at?, sample_count?, languages?}`
     without leaking raw SID, embeddings or ciphertexts.

2. **Enrollment (`POST /api/owner/enroll`)**:
   - Requires valid `X-Adix-Token`.
   - Requires `OwnerIdentityChecks.snapshot()["state"] == "verified"`. If `not_checked`, `checking`,
     `failed`, `expired`, or `cancelled`, returns `409 Conflict` with a clear message:
     *"Verify Windows identity before enrolling owner profile."*
   - Validates that the current process account SID matches the verified identity session.
   - Accepts bounded JSON configuration (forbidden extra fields).
   - Saves encrypted profile atomically.
   - Returns `200 OK` with sanitized profile summary.

3. **Reset / Deletion (`DELETE /api/owner/profile`)**:
   - Requires valid `X-Adix-Token` and verified Windows identity check.
   - Deletes `%LOCALAPPDATA%/ADIX/owner_profile.enc` and resets store state.
   - Invalidates any temporary verification caches.
   - Returns `200 OK`.

4. **Security Invariants**:
   - Command intake (`/api/requests`) remains `403 Forbidden`.
   - Microphone `unmute` via `/api/control` remains `409 Conflict` (real audio capture is not
     unlocked until live speaker verification is active).
   - Physical Stop / Stop all controls remain available.

## 5. Acceptance Criteria

- Unit tests for DPAPI encryption/decryption round-trip and tamper resistance.
- Unit tests for `OwnerProfileStore` (save, load, reset, corrupt ciphertext recovery).
- API tests verifying:
  - `POST /api/owner/enroll` rejects missing/invalid tokens (403).
  - `POST /api/owner/enroll` rejects requests when Windows identity is unverified or expired (409).
  - `POST /api/owner/enroll` succeeds when Windows identity is verified.
  - `DELETE /api/owner/profile` requires verified Windows identity.
  - `/api/snapshot` reflects enrolled state accurately.
  - Voice intake gates (`requests` 403, `unmute` 409) remain strictly enforced.
- Frontend Settings view displays accurate enrolled status and integrates enrollment / reset actions.
