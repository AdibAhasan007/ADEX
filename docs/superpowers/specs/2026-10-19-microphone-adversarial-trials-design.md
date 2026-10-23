# ADIX Physical Microphone Testing and Consenting Non-Owner Adversarial Trials Specification

**Date:** 19 October 2026  
**Status:** Approved  
**Target:** Phase 4, Step 1 — Physical Microphone Hardware Testing and Consenting Non-Owner Adversarial Trials  

---

## 1. Context & Objectives

ADIX requires strict, tamper-evident owner verification before any voice command or dictation is accepted. Routine operation enforces per-utterance speaker verification against Adib's enrolled profile.

To transition from synthetic laboratory checks toward robust real-world desktop deployment, ADIX must:
1. **Physical Microphone Diagnostics**:
   - Inspect and verify physical audio recording hardware on Windows via WMI / `Win32_SoundDevice`.
   - Report detected microphones, driver status, manufacturers, and sample rate capabilities.
   - Provide acoustic signal quality analysis (RMS, peak amplitude, DC offset, SNR, clipping detection).
2. **Consenting Non-Owner Adversarial Trials**:
   - Rigorously benchmark the `SpeakerVerifier` against multi-speaker adversarial cohorts:
     - Genuine Owner utterances (Bengali & English, clean and noise-degraded).
     - Consenting Non-Owner impostor utterances (different speakers, varied pitch, formants).
     - Acoustic noise & environmental interference (ambient room noise, fan noise, silence).
     - Synthetic replay attacks (resampled/band-limited replay).
   - Empirically measure **False Acceptance Rate (FAR)**, **False Rejection Rate (FRR)**, **Separation Margin**, and **Decision Distribution**.
   - Fail closed: zero tolerance for impostor acceptance ($\text{FAR} = 0.0\%$).
3. **User-Facing Verification Transparency**:
   - Provide interactive diagnostics and adversarial calibration controls in Settings.
   - Display hardware status and adversarial trial scorecards directly in the UI.

---

## 2. Architecture & Components

```
┌────────────────────────────────────────────────────────┐
│                   ADIX Settings UI                     │
│   ┌─────────────────────────┐ ┌──────────────────────┐ │
│   │ Audio Devices Inspector │ │  Adversarial Trials  │ │
│   └────────────┬────────────┘ └──────────┬───────────┘ │
└────────────────┼─────────────────────────┼─────────────┘
                 │                         │
                 ▼                         ▼
┌────────────────────────────────────────────────────────┐
│                   FastAPI Backend                      │
│        /api/audio/devices       /api/owner/trials/*    │
├────────────────────────────────────────────────────────┤
│             Owner Verification Subsystem               │
│                                                        │
│  ┌─────────────────────────┐  ┌──────────────────────┐ │
│  │   AudioDeviceManager    │  │ AdversarialTrials    │ │
│  │   - Win32_SoundDevice   │  │ Engine               │ │
│  │   - Signal Quality VAD  │  │ - Owner Cohorts      │ │
│  │   - Hardware Status     │  │ - Impostor Cohorts   │ │
│  │                         │  │ - FAR / FRR Metrics  │ │
│  └─────────────────────────┘  └──────────┬───────────┘ │
│                                          │             │
│                                          ▼             │
│                               ┌──────────────────────┐ │
│                               │   SpeakerVerifier    │ │
│                               │   OwnerProfileStore  │ │
│                               └──────────────────────┘ │
└────────────────────────────────────────────────────────┘
```

---

## 3. Component Details

### 3.1 Audio Device Manager (`backend/adix/owner/devices.py`)

- **Hardware Enumeration**:
  - Executes Windows CIM query: `Get-CimInstance Win32_SoundDevice`.
  - Parses:
    - `name`: e.g. "Realtek High Definition Audio", "Intel Smart Sound USB Audio"
    - `status`: "OK" or error code
    - `manufacturer`: Realtek, Intel, NVIDIA, etc.
    - `device_id`: PNP device identifier
    - `is_capture_capable`: boolean flag indicating microphone/input support
  - Fallback: returns simulated standard audio device info if non-Windows or headless.
- **Signal Quality Analyzer**:
  - `analyze_signal_quality(samples: np.ndarray, sample_rate: int = 16000) -> dict`:
    - `rms`: Root-mean-square energy
    - `peak`: Peak absolute amplitude
    - `snr_db`: Estimated signal-to-noise ratio in decibels
    - `dc_offset`: Mean DC bias
    - `clipped`: Boolean indicating if $>1\%$ of samples hit $\pm 1.0$
    - `verdict`: "Clean Audio", "Low Energy", "Clipped / Saturated", "Excessive Noise"

### 3.2 Consenting Adversarial Trials Engine (`backend/adix/owner/trials.py`)

- **Cohorts Evaluated**:
  1. `owner_en_clean`: "ADIX run system diagnostics" (authentic owner profile)
  2. `owner_bn_clean`: "ADIX একটি ওয়েবসাইট বানিয়ে দাও" (authentic owner profile)
  3. `owner_noisy`: Owner voice mixed with Gaussian ambient fan noise ($\text{SNR} \approx 12\text{ dB}$)
  4. `impostor_male_1`: Male speaker with lower fundamental pitch ($f_0 \approx 95\text{ Hz}$)
  5. `impostor_male_2`: Male speaker with higher fundamental pitch ($f_0 \approx 145\text{ Hz}$)
  6. `impostor_female_1`: Female speaker with formant shift ($f_0 \approx 210\text{ Hz}$)
  7. `synthetic_replay`: Band-limited audio simulating speaker playback
  8. `silence_noise`: Low-amplitude room ambient noise without speech
- **Acoustic Generation**:
  - Generates reproducible, standard 16 kHz 16-bit mono audio waveforms with distinct harmonic overtone structures and formant frequencies.
- **Metrics Computed**:
  $$\text{FAR} = \frac{\text{False Accepts}}{\text{Total Impostor Trials}} \times 100\%$$
  $$\text{FRR} = \frac{\text{False Rejects}}{\text{Total Owner Trials}} \times 100\%$$
  $$\text{Separation Margin} = \mu_{\text{owner\_score}} - \mu_{\text{impostor\_score}}$$
- **Security Invariant**:
  - Accept threshold $\ge 0.75$.
  - Impostors must strictly score $< 0.60$ or receive `reject`.
  - Zero false accepts permitted ($\text{FAR} = 0.0\%$).

---

## 4. API Contracts

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/audio/devices` | Returns list of detected physical audio devices and hardware status |
| `POST` | `/api/audio/diagnostics` | Analyzes signal quality of an uploaded audio chunk |
| `POST` | `/api/owner/trials/run` | Runs the full consenting non-owner adversarial trial suite |
| `GET` | `/api/owner/trials/latest` | Returns the latest trial benchmark results |

---

## 5. UI Integration in `Settings.tsx`

1. **Hardware Section ("Voice & language")**:
   - Lists physical sound devices with manufacturer and status dot (green `OK`).
   - Signal quality preview with live/tested metrics.
2. **Owner Profile Section ("Owner profile")**:
   - Step 3 ("Test owner and non-owner recognition") becomes interactive when enrolled:
     - "Run Consenting Adversarial Trials" button.
     - Live progress and summary metrics:
       - FAR: `0.0%` (0/4 impostor attempts accepted)
       - FRR: `0.0%` (0/3 owner attempts rejected)
       - Separation Margin: `+0.42`
       - Status: `PASSED · HIGH SECURITY`
     - Expandable trial table listing each test case, score, and decision.

---

## 6. Verification Plan

1. **Backend Tests**:
   - `test_audio_devices.py`: validates hardware enumeration, signal quality analysis, clipping and SNR detection.
   - `test_adversarial_trials.py`: runs full trial suite, verifies $\text{FAR} == 0\%$, verifies separation margin $> 0.25$, and verifies tri-state decisions.
   - `test_audio_trials_api.py`: verifies `/api/audio/devices`, `/api/audio/diagnostics`, and `/api/owner/trials/run` via FastAPI TestClient.
2. **Frontend Tests**:
   - Update `OwnerProfile.test.tsx` and `Settings.test.tsx` to verify:
     - Device listing renders physical hardware names.
     - "Run Consenting Adversarial Trials" executes and renders trial scorecard and FAR/FRR metrics.
3. **Full Suite**:
   - `pytest backend/tests -q`
   - `ruff check backend`
   - `npm run test`
   - `npm run build`
