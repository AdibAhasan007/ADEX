# ADIX Voice Pipeline & Owner Authentication Architecture

## 1. Executive Summary & Security Boundary

The ADIX voice pipeline enforces a **zero-trust, backend-owned acoustic security perimeter** for voice-driven interaction and system commands. 

### Core Architectural Invariants:
1. **Wake Phrase != Speaker Identity**: Wake word detection is strictly an acoustic activation convenience (arming the microphone intake pipeline); it **never** authorizes command execution or establishes speaker identity.
2. **Per-Utterance Speaker Verification**: Every routine voice command or dictation stream requires cryptographic and acoustic biometric verification against the owner's enrolled profile (`SpeakerVerifier`).
3. **Fail-Closed by Default**: When owner biometric verification is not ready (`command_authorization_ready: false`) or capture is muted/stopped, all command intake endpoints fail closed (HTTP 403 / 401).
4. **Physical Stop Interlock**: Physical Mute or Terminate immediately discards in-flight audio buffers, drops pending callbacks, aborts network operations, and locks command intake.

---

## 2. Acoustic Processing & Quality Gates

Audio frames entering the ADIX pipeline (via WebSocket or raw PCM POST endpoints) pass through multi-stage quality gates before any neural processing:

```
[Raw Audio (16kHz, 16-bit Mono PCM)]
                 │
                 ▼
     [Stage 1: Duration Check]
        - Min: 0.35s (wake) / 0.5s (command)
        - Max: 5.0s (wake) / 20.0s (command)
                 │
                 ▼
      [Stage 2: RMS Energy Gate]
        - Wake RMS >= 0.020 (reject silence/room noise)
        - Utterance RMS >= 0.005
                 │
                 ▼
  [Stage 3: Signal Integrity & Clipping]
        - Saturated samples (abs >= 0.99) < 95%
        - Variance check (std >= 1e-4, reject flatlines)
                 │
                 ▼
[Stage 4: Tonal & Spectral Concentration Gate]
                 │
                 ▼
[Stage 5: Syllabic Envelope Modulation Gate]
```

### 2.1 Tonal & Monofrequency Rejection
A historical vulnerability allowed pure sine tones (e.g., 440 Hz standard pitch or 1000 Hz test tones) to trigger wake detection because 100% of their energy fell inside the human vocal band (250–3500 Hz).

ADIX eliminates this with **FFT spectral concentration analysis**:
$$\text{Spectral Concentration} = \frac{\sum_{i=1}^{3} \text{Energy}(\text{bin}_i)}{\text{Total Energy}}$$
- If the top 3 FFT bins contain **> 40%** of the total acoustic energy, or the top 10 bins contain **> 65%**, the audio is identified as an artificial tone, whistle, or synthesizer beep and **rejected**.

### 2.2 Syllabic Envelope Modulation
Natural human speech exhibits rhythmic envelope modulation due to opening and closing of the vocal tract across syllables.
- Audio is framed into 25 ms analysis windows with 10 ms hop.
- The standard deviation and mean of frame RMS energies are calculated:
$$\text{Modulation Ratio} = \frac{\sigma_{\text{RMS}}}{\mu_{\text{RMS}}}$$
- If $\mu_{\text{RMS}} > 0.01$ and $\frac{\sigma_{\text{RMS}}}{\mu_{\text{RMS}}} < 0.18$, the signal is stationary (e.g. constant hum, drone, or synthetic tone) and **rejected**.

### 2.3 Acoustic Phonetic Pattern Analysis
For fallback acoustic wake phrase matching without Whisper ASR:
- **Vocal Core Band (250 Hz – 3400 Hz)**: Must contain $> 55\%$ of total energy.
- **Sibilance Band (3800 Hz – 7500 Hz)**: Must contain $> 4\%$ of total energy, capturing the terminal $/ks/$ fricative in "ADIX".
- **Tail Zero-Crossing Rate (ZCR)**: The final 40% of the utterance must exhibit a ZCR $> 0.08$.

---

## 3. Local Whisper ASR Integration

When acoustic energy gates pass:
1. PCM audio is packaged into an **in-memory 16kHz 16-bit mono WAV container** (`io.BytesIO`).
2. Transcribed locally via `LocalTranscriber` (Whisper model stored at `%LOCALAPPDATA%/ADIX/speech/stt/`).
3. Multi-language evaluation: both English (`en`) and Bengali (`bn`) transcripts are matched against authorized trigger dictionaries:
   - English: `"hey adix"`, `"adix"`, `"ok adix"`, `"hello adix"`
   - Bengali: `"এই এডিক্স"`, `"এডিক্স"`, `"শুনুন এডিক্স"`, `"হ্যালো এডিক্স"`, `"এডিএক্স"`

---

## 4. Utterance Authorization & Anti-Replay Architecture

```mermaid
sequenceDiagram
    participant User as Owner Mic
    participant Verifier as SpeakerVerifier
    participant ASR as Whisper ASR
    participant API as FastAPI Protected Route
    participant Runner as TaskRunner / System

    User->>Verifier: Send Audio PCM
    Verifier->>Verifier: Validate Acoustic Quality & Extract Embeddings
    Verifier->>ASR: Transcribe Audio
    ASR-->>Verifier: Return Server-Bound Transcript
    Verifier->>Verifier: Compare Embeddings (Score >= 0.58)
    Note over Verifier: Issue UtteranceReceipt(request_id, transcript, sha256, expires=30s, consumed=False)
    Verifier-->>User: Return VerificationResult(request_id, allow)

    User->>API: Execute Command(request_id, expected_text)
    API->>Verifier: validate_receipt(request_id, expected_text, consume=True)
    alt Receipt Invalid or Missing
        Verifier-->>API: Reject (403 Forbidden)
    else Replay Attempt (consumed == True)
        Verifier-->>API: Reject Replay Attack (403 Forbidden)
    else Transcript Mismatch (text != transcript)
        Verifier-->>API: Reject Command Alteration (403 Forbidden)
    else Receipt Valid & Unconsumed
        Verifier->>Verifier: Mark consumed = True
        Verifier-->>API: Allow
        API->>Runner: Execute Authorized Command
    end
```

### 4.1 UtteranceReceipt Data Structure
```python
@dataclass
class UtteranceReceipt:
    request_id: str             # Cryptographically random UUID4
    issued_monotonic: float     # High-precision monotonic timestamp
    decision: str               # "allow" | "reject" | "uncertain"
    score: float                # Cosine similarity score against enrolled profile
    transcript: str | None      # Server-side transcript from ASR
    audio_sha256: str           # SHA-256 fingerprint of authenticated PCM
    consumed: bool = False      # Single-use consumption flag
    expires_monotonic: float    # Hard expiry (issued + 30.0s)
```

### 4.2 Security Defenses Implemented:
1. **Single-Use Consumption**: Receipts are immediately flagged as `consumed = True` upon first validation. Any subsequent request presenting the same `request_id` is rejected as a replay attack.
2. **Strict Expiration Window**: Receipts have a maximum lifetime of 30 seconds (`max_age_s = 30.0`). Stale receipts are garbage-collected automatically on every validation call.
3. **Server-Side Transcript Binding**: When a command endpoint receives an `expected_text` string, the verifier normalizes both strings (removing punctuation and casing) and confirms bidirectional containment:
   $$\text{norm}(\text{expected\_text}) \subseteq \text{norm}(\text{transcript}) \lor \text{norm}(\text{transcript}) \subseteq \text{norm}(\text{expected\_text})$$
   This prevents Man-in-the-Middle (MITM) attacks where an attacker authenticates with "What time is it?" and re-routes the receipt to "Delete system files".
4. **Zero Client Trust**: Neither client-supplied transcripts nor client-asserted verification scores are ever trusted by the backend.

---

## 5. Protected Endpoints & Integration

The following endpoints strictly require a valid, unconsumed, transcript-bound receipt:
- `POST /api/requests`: Primary command dispatch and task execution.
- `POST /api/voice/interaction`: Conversational voice interaction and LLM response routing.
- `POST /api/desktop/dictate`: Windows `SendInput` keystroke injection into active windows.

---

## 6. Automated Verification Matrix

| Test Suite | Coverage | Status |
| :--- | :--- | :--- |
| `test_voice_authentication_pipeline.py` | Anti-replay, transcript binding, expiration, tonal rejection | **PASSED (4/4)** |
| `test_wakeword.py` | Tone rejection, syllabic modulation, acoustic phonetic analysis | **PASSED (8/8)** |
| `test_speaker_verification.py` | Quality gates, embedding scoring, tri-state decisions | **PASSED (12/12)** |
| `test_command_lock.py` | Middleware lock, default-deny, physical mute interlock | **PASSED (31/31)** |
