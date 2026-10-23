# Implementation Plan: Consented Microphone Capture, VAD Chunking & Verification Gate

> **For agentic workers:** Execute this bounded unit within the existing architecture.
> Maintain Bengali/English scope, offline-only requirement, and invariant voice locks.

**Goal:** Implement energy VAD chunking, half-duplex interlock, and capture controller (`backend/adix/owner/capture.py`),
and wire it into the FastAPI backend with strict owner profile gate enforcement.

**Spec:** `docs/superpowers/specs/2026-10-19-microphone-capture-vad-design.md`.

## Tasks

- [x] Task 1: Energy VAD & Capture Controller (`backend/adix/owner/capture.py`)
  - Implement `EnergyVAD`: 16 kHz, 20ms frames, RMS >= 0.015 threshold, 3-frame onset, 25-frame hangover, 0.5s–20s duration bounds.
  - Implement `CaptureController`: manages states (`mic_off`, `armed`, `listening`, `verifying`, `speaking_muted`), half-duplex interlock, Stop/mute resets.
  - Wire `push_frame` and `process_utterance` to `SpeakerVerifier`.

- [x] Task 2: API Endpoints & Invariant Gate Enforcement (`backend/adix/app.py`)
  - Wire `CaptureController` into FastAPI lifespan and system snapshot (`voice.capturing`).
  - Update `POST /api/control`: `unmute` checks `profile_store.is_enrolled()` and valid embeddings, returning 409 if unenrolled, and arming capture if enrolled. `mute`/`stop`/`stop_all` authoritatively mute capture.
  - Implement `GET /api/audio/capture/status`.
  - Implement `POST /api/audio/utterance`: requires auth token, validates armed capture, verifies utterance via `SpeakerVerifier`.

- [x] Task 3: Comprehensive Tests (`backend/tests/test_audio_capture.py`)
  - Test VAD chunking on synthetic speech with leading and trailing silence.
  - Test sub-0.5s acoustic bursts discarded before verifier.
  - Test half-duplex muting during assistant speaking state.
  - Test `unmute` fails closed (409) without enrolled profile.
  - Test `unmute` succeeds when profile is enrolled.
  - Test `mute` and `stop` force `mic_off`.
  - Test `POST /api/audio/utterance` verifies owner audio and rejects impostor audio.

- [x] Task 4: Full Verification, Documentation & Handoff
  - Run full backend tests (171 passed), Ruff (clean), frontend tests (46 passed), and production build.
  - Update `docs/PROJECT-HANDOFF.md`, `docs/IMPLEMENTATION-STATUS.md`, and `Documatiation.md`.
