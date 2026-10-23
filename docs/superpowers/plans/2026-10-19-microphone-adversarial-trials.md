# Physical Microphone Testing and Consenting Non-Owner Adversarial Trials Plan

**Goal:** Implement Phase 4, Step 1 — Physical Microphone Hardware Testing and Consenting Non-Owner Adversarial Trials with robust backend hardware detection, an empirical multi-speaker adversarial benchmark engine, API endpoints, Settings UI scorecard, and comprehensive verification tests.

---

## Proposed Work Breakdown

### Task 1: Backend Audio Devices & Signal Quality Manager (`backend/adix/owner/devices.py`)
- Create `backend/adix/owner/devices.py`:
  - `AudioDeviceManager` class:
    - `list_devices()`: enumerates Windows audio devices via `Win32_SoundDevice` (PowerShell / CIM), parsing Name, Status, Manufacturer, DeviceID.
    - `analyze_signal_quality(samples: np.ndarray, sample_rate: int = 16000) -> dict`: calculates RMS, peak, dynamic range, SNR dB, DC offset, and clipping flag.
- Write unit tests in `backend/tests/test_audio_devices.py`:
  - Test device enumeration and formatting.
  - Test signal quality analysis with clean, clipped, silent, and noisy signals.
- Run pytest and ruff.

---

### Task 2: Consenting Non-Owner Adversarial Trials Engine (`backend/adix/owner/trials.py`)
- Create `backend/adix/owner/trials.py`:
  - `AdversarialTrialsEngine` class:
    - Synthesizes realistic 16 kHz audio samples for:
      - Owner Clean (English & Bengali)
      - Owner Noisy (mixed with fan/ambient noise)
      - Impostor Male 1 & 2 (pitch shifted, distinct harmonics)
      - Impostor Female 1 (formant shifted)
      - Synthetic Replay Attack (resampled/bandpass filtered)
      - Environmental Silence / Noise
    - Runs each through `SpeakerVerifier.verify_utterance()`.
    - Calculates aggregate metrics:
      - `far` (False Acceptance Rate, must be 0.0%)
      - `frr` (False Rejection Rate, must be 0.0%)
      - `mean_owner_score`, `mean_impostor_score`, `separation_margin`
      - `overall_status`: "PASSED" or "FAILED"
    - Stores latest results to local JSON.
- Write unit tests in `backend/tests/test_adversarial_trials.py`.
- Run pytest and ruff.

---

### Task 3: Backend API Endpoints (`backend/adix/app.py`)
- Add endpoints:
  - `GET /api/audio/devices`: lists detected hardware audio devices.
  - `POST /api/audio/diagnostics`: tests signal quality of an uploaded audio chunk.
  - `POST /api/owner/trials/run`: executes the adversarial trials suite.
  - `GET /api/owner/trials/latest`: returns the latest trial results.
- Write API integration tests in `backend/tests/test_audio_trials_api.py`.
- Run pytest and ruff.

---

### Task 4: Frontend API, Types & Settings UI
- In `frontend/src/types.ts`:
  - Add `AudioDevice`, `AudioSignalDiagnostics`, `AdversarialTrialCase`, `AdversarialTrialsReport`.
- In `frontend/src/api.ts`:
  - Add `getAudioDevices()`, `analyzeAudioSignal()`, `runAdversarialTrials()`, `getLatestTrials()`.
- In `frontend/src/views/Settings.tsx`:
  - In "Voice & language": render Audio Hardware Diagnostics card showing detected sound devices.
  - In "Owner profile": Step 3 ("Test owner and non-owner recognition") becomes active when enrolled, featuring a "Run Consenting Adversarial Trials" button and live metrics scorecard (FAR, FRR, Separation Margin, Status Badge, Case Table).
- In `frontend/src/styles.css`:
  - Add styles for device list, trial scorecard, metric pills, and trial results table.

---

### Task 5: Testing, Full Verification & Continuous Documentation
- Update `frontend/tests/OwnerProfile.test.tsx` and run frontend vitest.
- Run full verification suite:
  - `npm.cmd --prefix frontend test -- --run`
  - `npm.cmd --prefix frontend run build`
  - `.venv/Scripts/python.exe -m pytest backend/tests -q`
  - `.venv/Scripts/python.exe -m ruff check backend`
- Update `Documatiation.md` to v0.21.
- Update `docs/IMPLEMENTATION-STATUS.md` and `docs/PROJECT-HANDOFF.md`.
