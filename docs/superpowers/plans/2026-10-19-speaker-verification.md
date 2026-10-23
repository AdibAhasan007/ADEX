# Implementation Plan: Local Speaker Verification Engine & Evaluation Fixtures

> **For agentic workers:** Execute this bounded unit within the existing architecture.
> Maintain Bengali/English scope, offline-only requirement, and invariant voice locks.

**Goal:** Implement the local offline speaker verification engine (`backend/adix/owner/verifier.py`)
with audio quality gate, 192-dim embedding extraction (ONNX neural + deterministic acoustic fallback),
multi-template cosine scoring, tri-state decision boundaries (`allow`, `reject`, `uncertain`), and
reproducible benchmark fixtures.

**Spec:** `docs/superpowers/specs/2026-10-19-speaker-verification-design.md`.

## Tasks

- [x] Task 1: Speaker Verification Engine (`backend/adix/owner/verifier.py`)
  - Implement `AudioQualityGate`: validates duration (0.5s–20s), RMS energy (>= 0.005), clipping (< 95%).
  - Implement `compute_log_mel_spectrogram()`: 16 kHz, 80 Mels, Hann window, FFT 512, pure NumPy.
  - Implement `SpeakerEmbeddingExtractor`: ONNX session if model file exists, fallback pitch autocorrelation (128 dims) + MFCC formant resonance (64 dims) pooling (192-dim, L2-normalized).
  - Implement `verify_utterance(audio, profile_store)` returning `VerificationResult(decision, score, threshold, duration, reason, verified_at)`.
  - Tri-state decisions: `allow` (>= 0.75), `uncertain` (0.60–0.75), `reject` (< 0.60).

- [x] Task 2: Profile Store Embeddings Integration (`backend/adix/owner/profile.py`)
  - Add `get_embeddings()` to `OwnerProfileStore` to return decrypted template vectors.
  - Ensure `enroll()` stores embeddings list cleanly in the DPAPI-encrypted envelope.

- [x] Task 3: Comprehensive Evaluation Fixtures & Verification Suite (`backend/tests/test_speaker_verification.py`)
  - Build synthetic multi-speaker audio generators with configurable $f_0$ and formant profiles.
  - Test owner enrolled templates vs owner query: score >= 0.75 -> `allow`.
  - Test owner enrolled templates vs impostor query: score < 0.60 -> `reject`.
  - Test cross-gender / pitch disparity: score < 0.50 -> `reject`.
  - Test quality gate rejects: silence, low amplitude, audio < 0.5s, clipped audio.
  - Test unenrolled profile / corrupted profile fails safe to `reject`.

- [x] Task 4: Full Verification, Documentation & Handoff
  - Run full backend tests (163 passed), Ruff (clean), frontend tests (46 passed), and production build.
  - Update `docs/PROJECT-HANDOFF.md`, `docs/IMPLEMENTATION-STATUS.md`, and `Documatiation.md`.
