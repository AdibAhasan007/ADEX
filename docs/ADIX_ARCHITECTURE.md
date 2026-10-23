# ADIX Architecture & System Design

## 1. System Overview

ADIX is an autonomous, local-first Windows AI assistant engineered specifically for Adib. It operates entirely without mandatory cloud APIs, paid subscriptions, or opaque third-party cloud fallbacks. Core principles:

- **Local Inference First**: Neural STT (Faster-Whisper on CPU), neural TTS (Kokoro ONNX for English; Indic Parler TTS on CUDA in isolated worker runtime for Bengali), and local LLMs (Ollama via `/api/chat`).
- **Strict Speaker Verification**: Acoustic gating + neural Resemblyzer speaker embeddings with single-use authorization receipts (`validate_receipt(consume=True)`). No client-side bypasses or spoofable headers in production.
- **Language Policy**: Bilingual Bengali and English with Auto preference.
- **Fail-Closed Design**: If any security verifier, acoustic boundary, or neural model is offline, ADIX fails closed honestly rather than inventing canned responses or fake completion indicators.

---

## 2. High-Level Architecture Diagram

```
+-------------------------------------------------------------------------+
|                        Frontend (React 19 + Vite)                       |
|  - Dashboard: Status, Visual Hologram Particle Mesh, Voice Control      |
|  - Specialist Tools: Career, Documents, Media Processing                |
|  - Workspace: Tasks, Autonomous Project Builders (Web, Py, Mobile, Game)|
|  - Settings: Voice Profiles, Owner Enrollment Scorecards, Diagnostics   |
+------------------------------------+------------------------------------+
                                     |  HTTP REST / Streaming (Port 8765)
                                     v
+------------------------------------+------------------------------------+
|                      FastAPI Backend Core (app.py)                      |
|  Lifespan Management, Session Auth Token, Rate Limiting, Audit Receipts  |
+---------+------------------+------------------+-----------------+-------+
          |                  |                  |                 |
          v                  v                  v                 v
+-------------------+ +---------------+ +---------------+ +---------------+
|  Live Data Svc    | | Media Spec.   | | Career Spec.  | | Custom Skills |
|  (Weather, Forex, | | (FFmpeg &     | | (Arbeitnow    | | Execution     |
|   Gold, Search)   | |  FFprobe)     | |  Live Jobs)   | | Engine (AST)  |
+-------------------+ +---------------+ +---------------+ +---------------+
          |                  |                  |                 |
          v                  v                  v                 v
+-------------------+ +---------------+ +---------------+ +---------------+
| Speaker Verifier  | | Wake Word     | | Task Runner   | | Speech Checks |
| (Resemblyzer /    | | (RMS Energy & | | (Workspace &  | | (Kokoro ONNX  |
|  Single-Use)      | |  Spectral)    | |  Builders)    | |  & Parler)    |
+-------------------+ +---------------+ +---------------+ +---------------+
```

---

## 3. Core Component Breakdown

### 3.1 Live Data Service (`adix/services/live_data.py`)
- **Open-Meteo Integration**: Zero-auth REST querying temperature, humidity, wind, and WMO weather codes for Dhaka, Chittagong, Sylhet, and international hubs.
- **Open-ER API**: Live USD/BDT and multi-currency foreign exchange rates.
- **Gold-API**: Real-time international spot gold ($/oz, $/g) with automatic local conversion to BDT bhori (11.664g) and 22K/21K hallmark retail estimates.
- **DuckDuckGo Web Search**: Clean HTML search scraping returning live page titles, snippet summaries, and verified URLs.

### 3.2 Media Transformation Pipeline (`adix/specialists/media.py`)
- Direct integration with local system `ffmpeg` and `ffprobe`.
- Operations supported: video/audio trimming, format conversion (e.g. WAV to MP3, MP4 to WebM), audio extraction (`-vn`), video resolution scaling (`scale=W:H`).
- Bounded execution with strict 60s timeout, safe subprocess argument handling (preventing shell injection), and temporary file management.

### 3.3 Autonomous Project Builders (`adix/tasks/runner.py` & `adix/builders/`)
- **Web Builder**: Semantic HTML5 with Doctype, responsive styles, vanilla JavaScript DOM interactivity, and asset verification.
- **Python Builder**: Self-contained Python modules with pytest test suites; local Ollama code generation when available, falling back to deterministic domain mathematical engines when offline.
- **Android Builder**: Flutter project structure with `pubspec.yaml`, analysis engine, and APK build evidence.
- **iOS Builder**: SwiftPM package structure with `Package.swift`, compatibility analysis, and build logging.
- **Game Builder**: Playable browser arcade games with canvas rendering, collision detection, and Web Audio API sound synthesis.

### 3.4 Custom Skills Runtime (`adix/skills/executor.py`)
- Versioned multi-step execution schema.
- Controlled tool registry: `weather`, `forex`, `gold`, `search`, `system_metrics`, `summarize`, `calculate`.
- Safe AST expression evaluation preventing Python `eval()` or arbitrary code execution.
- Sequential execution pipeline passing validated outputs between steps with dry-run support and execution history logging.

### 3.5 Speech & Audio Pipeline
- **Wake Word (`adix/speech/wakeword.py`)**: Real acoustic PCM frame analysis using RMS energy gating and vocal band (250–3500 Hz) spectral ratio analysis.
- **Voice Synthesis (`adix/speech/`)**:
  - English: Kokoro ONNX neural speech synthesis.
  - Bengali: Persistent warm worker running Indic Parler TTS on CUDA.
  - Fallback: Offline `espeak-ng`.
  - Strict Honesty: When neural TTS fails, returns `None` and an honest status. Zero fake sine-wave beeps.
- **Speaker Verification (`adix/owner/verifier.py`)**: Fail-closed verification. Cryptographic single-use receipts consumed on first use to prevent replay attacks. Test bypass headers strictly eliminated from production.
