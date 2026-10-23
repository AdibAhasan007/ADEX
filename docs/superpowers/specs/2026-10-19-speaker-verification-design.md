# Design Specification: Local Speaker Verification Engine & Evaluation Fixtures

**Date:** 19 October 2026  
**Scope:** Phase 2, Step 3 of Voice Architecture Roadmap  
**Target:** Local offline speaker verification for Adib's Windows personal assistant (ADIX)  

---

## 1. Context & Objectives

Per `Documatiation.md` §§4, 6, 11, 15:
- **Product Goal:** Accept verified owner commands from Adib, silently ignore all other voices, non-owner speech, noise, or synthetic speech.
- **Fail-Closed Gate:** Commands, dictation, and tool execution remain locked until the backend verifies the owner on the exact utterance.
- **Languages:** Bengali (`bn`) and English (`en`) only.
- **Offline & Local Inference:** No cloud APIs, no subscriptions, CPU-first execution.
- **Security Boundary:** Speaker matching is a convenience biometric filter, not OS-level authentication; profile storage is encrypted via Windows DPAPI.

This specification details the **Local Speaker Verification Engine** (`backend/adix/owner/verifier.py`), which validates incoming audio utterances against the encrypted owner profile before any command intake or speech recognition occurs.

---

## 2. Architecture & Processing Pipeline

```mermaid
flowchart TD
    AudioIn["Raw 16 kHz Mono Audio (WAV or PCM float32)"] --> QualityGate{"Audio Quality Gate"}
    QualityGate -->|"Too short (<0.5s), silent, or clipped"| RejectQuiet["Reject (decision='reject', score=0.0)"]
    
    QualityGate -->|"Passes"| FeatExt["Feature & Embedding Extraction"]
    FeatExt --> Mode{"ONNX Neural Model on Disk?"}
    Mode -->|"Yes"| ONNX["ONNX ECAPA-TDNN InferenceSession (CPU)"]
    Mode -->|"No"| Fallback["Deterministic Acoustic-Spectral Extractor (80-Mel Stats)"]
    
    ONNX --> Norm["L2 Normalize Embedding Vector (192-dim)"]
    Fallback --> Norm
    
    Norm --> Profile{"Owner Profile Enrolled?"}
    Profile -->|"No (is_enrolled=False)"| RejectUnenrolled["Reject (decision='reject', score=0.0)"]
    
    Profile -->|"Yes"| Scorer["Multi-Template Cosine Scorer"]
    Scorer --> ScoreCalc["Combined Score = 0.5 * MaxSim + 0.5 * CentroidSim"]
    
    ScoreCalc --> Boundary{"Score >= 0.75?"}
    Boundary -->|"Yes"| Allow["Allow (decision='allow')"]
    Boundary -->|"0.60 <= Score < 0.75"| Uncertain["Uncertain (decision='uncertain')"]
    Boundary -->|"< 0.60"| Reject["Reject (decision='reject')"]
```

---

## 3. Data Structures & Contracts

### 3.1 Verification Result
```python
@dataclass(frozen=True)
class VerificationResult:
    request_id: str
    decision: Literal["allow", "reject", "uncertain"]
    score: float
    threshold: float
    audio_duration_s: float
    reason: str
    verified_at: str
```

### 3.2 Decision Boundaries
| Score Range | Decision | Meaning | Action |
|---|---|---|---|
| `score >= 0.75` | `allow` | Confident owner match | Audio accepted for transcription & dispatch |
| `0.60 <= score < 0.75` | `uncertain` | Borderline / noisy / degraded | Audio discarded silently; fail-closed |
| `score < 0.60` | `reject` | Impostor, different speaker, or noise | Audio discarded silently; fail-closed |

### 3.3 Audio Quality Gate
- **Duration:** Minimum 0.5 seconds (8,000 samples @ 16 kHz); maximum 20.0 seconds (320,000 samples).
- **RMS Energy:** Must be $\ge 0.005$ to reject silence or background room hum.
- **Peak Amplitude:** Reject flat-line signals ($\text{RMS} < 0.001$) and heavily clipped audio ($> 95\%$ samples at $|x| \ge 0.99$).
- **Spectral Variance:** Reject pure single-frequency synthetic tones.

---

## 4. Embedding Extraction

1. **Log-Mel Spectrogram Computation:**
   - 16 kHz sample rate, 25 ms Hann window (400 samples), 10 ms hop (160 samples), 512-point FFT.
   - 80 triangular Mel filterbanks from 0 Hz to 8000 Hz.
   - Natural logarithm of Mel energies: $\log(\max(\text{energy}, 10^{-6}))$.

2. **Embedding Extractor:**
   - **ONNX Path:** If `%LOCALAPPDATA%/ADIX/models/speaker_verifier.onnx` is present, run inference with `onnxruntime.InferenceSession` on CPU (2 threads max). Output is 192-dim vector.
   - **Acoustic Fallback Path:** Pure-NumPy statistical pooling across 80 Mel bands:
     - Mean energy across frames ($\mu \in \mathbb{R}^{80}$)
     - Standard deviation across frames ($\sigma \in \mathbb{R}^{80}$)
     - Spectral flux / Delta statistics ($\mu_\Delta \in \mathbb{R}^{32}$)
     - Concatenated into a 192-dimensional vector.
   - **Normalization:** Every embedding is L2-normalized: $\hat{e} = \frac{e}{\|e\|_2 + 10^{-12}}$.

---

## 5. Multi-Template Profile Matching

An enrolled owner profile holds $K$ reference embeddings $\{e_1, \dots, e_K\}$ (typically 3–5 samples across Bengali and English phrases).

1. **Centroid:**
   $$\bar{e} = \frac{1}{K}\sum_{k=1}^K e_k, \quad e_{\text{centroid}} = \frac{\bar{e}}{\|\bar{e}\|_2}$$

2. **Similarity Metrics:**
   $$S_{\text{max}} = \max_{k \in \{1,\dots,K\}} \langle e_{\text{query}}, e_k \rangle$$
   $$S_{\text{centroid}} = \langle e_{\text{query}}, e_{\text{centroid}} \rangle$$
   $$\text{Final Score} = 0.5 \times S_{\text{max}} + 0.5 \times S_{\text{centroid}}$$

3. **Multi-lingual Consistency:**
   Reference templates cover both Bengali and English enrolled utterances so cross-lingual switching does not trigger false rejections.

---

## 6. Evaluation Fixtures & Test Requirements

1. **Owner Utterances (Bengali & English):** Verify score $\ge 0.75$, result is `allow`.
2. **Impostor / Non-Owner Audio:** Verify score $< 0.60$, result is `reject`.
3. **Cross-Gender / Different Pitch Audio:** Verify score $< 0.50$, result is `reject`.
4. **Borderline / Noisy Speech:** Verify tri-state `uncertain` when score falls in $[0.60, 0.75)$.
5. **Silence / Low Audio:** Verify immediate rejection at Quality Gate with score $0.0$.
6. **Short Audio (<0.5s):** Verify rejection at Quality Gate.
7. **Unenrolled Profile:** Verify immediate rejection without throwing exceptions.
8. **Tampered / Corrupt Profile:** Fails safe to `reject`.
