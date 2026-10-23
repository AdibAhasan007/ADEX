# Design Specification: Consented Microphone Capture, VAD Chunking & Verification Gate

**Date:** 19 October 2026  
**Scope:** Phase 2, Step 4 of Voice Architecture Roadmap  
**Target:** Local offline audio capture, energy VAD chunking, half-duplex interlock, and per-utterance owner verification gate  

---

## 1. Context & Security Invariants

Per `Documatiation.md` §§4, 5, 6, 11, 15:
- **Product Goal:** Accept verified owner utterances from Adib, reject non-owner/impostor speech, and avoid self-triggering from assistant output.
- **Fail-Closed Invariant:** Microphone capture cannot be unmuted unless a valid encrypted owner profile exists on disk (`is_enrolled() == True`). Unenrolled unmute returns `409 Conflict`.
- **Physical Stop / Mute Authority:** Stop and Mute buttons immediately and unconditionally stop audio capture, flush buffers, and transition the state to `mic_off`.
- **Half-Duplex Playback Interlock:** While the assistant is speaking (`is_speaking == True`), microphone intake is automatically muted to prevent acoustic loopback or self-triggering.
- **Backend-Owned Verification:** Audio chunks must pass `SpeakerVerifier.verify_utterance()` before dispatching to transcription or task execution. If rejected or uncertain, audio is discarded silently without task creation, transcription, or reply.

---

## 2. Architecture & State Machine

```mermaid
stateDiagram-v2
    [*] --> MicOff
    MicOff --> Armed: Unmute (requires enrolled owner profile)
    Armed --> Listening: VAD speech onset detected (RMS >= 0.015 for >= 60ms)
    Listening --> Verifying: VAD hangover silence (>= 500ms) or max duration (20s)
    Verifying --> Armed: Verified allow (dispatched) OR rejected/uncertain (discarded silently)
    Armed --> SpeakingMuted: Assistant TTS playback starts (half-duplex)
    SpeakingMuted --> Armed: Assistant TTS playback completes
    Listening --> MicOff: Mute or Stop button pressed
    Armed --> MicOff: Mute or Stop button pressed
    Verifying --> MicOff: Mute or Stop button pressed
    SpeakingMuted --> MicOff: Mute or Stop button pressed
```

---

## 3. Component Design

### 3.1 Energy VAD & Utterance Accumulator (`EnergyVAD`)
- **Sampling:** 16,000 Hz, 16-bit mono PCM float32.
- **Frame Size:** 20 ms (320 samples) or 30 ms (480 samples).
- **Speech Threshold:** Frame RMS $\ge 0.015$.
- **Onset Confirmation:** 3 consecutive speech frames (60 ms).
- **Hangover (Trailing Silence):** 25 consecutive silent frames (500 ms) marks utterance end.
- **Duration Constraints:**
  - Minimum valid utterance: 0.5 s (8,000 samples). Sub-0.5s bursts are discarded as background noise/clicks.
  - Maximum duration: 20.0 s (320,000 samples). Long utterances are forcefully bounded to prevent memory runaway.

### 3.2 Capture Controller (`CaptureController`)
- **State Fields:**
  - `state`: `"mic_off"` | `"armed"` | `"listening"` | `"verifying"` | `"speaking_muted"`
  - `capturing`: `bool`
  - `half_duplex_muted`: `bool`
  - `rms_level`: `float` (0.0 to 1.0)
- **Methods:**
  - `unmute()`: Checks `profile_store.is_enrolled()`. If enrolled, sets `capturing = True`, `state = "armed"`.
  - `mute()`: Halts capture, clears buffers, sets `state = "mic_off"`, `capturing = False`.
  - `set_speaking(speaking: bool)`: Updates half-duplex mute flag.
  - `push_frame(frame: np.ndarray) -> VerificationResult | None`: Processes audio frames, drives VAD, and executes verification upon utterance completion.

### 3.3 HTTP & WebSocket Utterance Intake Endpoints (`backend/adix/app.py`)
- `POST /api/control`:
  - `unmute`: Gated by `OwnerProfileStore.is_enrolled()`. Returns 409 if unenrolled. If enrolled, arms capture.
  - `mute`, `stop`, `stop_all`: Authoritatively mutes capture controller.
- `POST /api/audio/utterance`:
  - Receives complete utterance (WAV or PCM).
  - Validates session token.
  - Enforces capture gate (409 if capture not armed).
  - Executes `SpeakerVerifier.verify_utterance()`.
  - Returns verification result payload.
- `GET /api/audio/capture/status`:
  - Returns current capture state, RMS level, and half-duplex status.

---

## 4. Verification Requirements

1. **Unenrolled Unmute Protection:** Verify `POST /api/control` with `unmute` fails with 409 when no owner profile exists.
2. **Enrolled Unmute Success:** Verify `POST /api/control` with `unmute` succeeds and arms capture when owner profile is enrolled.
3. **Mute / Stop Authority:** Verify `mute` and `stop` transition state back to `mic_off` and `capturing: false`.
4. **VAD Chunking Accuracy:** Test that silence $\to$ speech $\to$ hangover cleanly segments an utterance.
5. **Sub-0.5s Discard:** Test that short acoustic clicks (< 0.5s) are rejected without triggering verification.
6. **Half-Duplex Interlock:** Verify that incoming frames during `set_speaking(True)` are muted/discarded.
7. **End-to-End Gate Dispatch:** Verify that owner speech yields `allow` result, while impostor speech yields `reject` without leaking credentials.
