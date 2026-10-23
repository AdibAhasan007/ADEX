# ADIX Platform Prerequisites & Remaining Environment Dependencies

This document provides a factual, honest record of system-level platform requirements and external environment prerequisites for ADIX on Windows.

---

## 1. System Dependencies & Toolchains

| Component | Status on Current Workstation | Purpose | Setup / Installation Command |
|---|---|---|---|
| **Python 3.12** | Installed (`.venv`) | Backend core runtime, FastAPI, PyTorch, Pytest | Already configured in `.venv/` |
| **Node.js & npm** | Installed (`v20+`) | Frontend React/Vite development and building | Already configured in `frontend/` |
| **Ollama Local LLM** | External Service (`127.0.0.1:11434`) | Code generation for Python builder & Vision reasoning | Run `ollama serve` and pull `qwen2.5` & `llama3.2-vision` |
| **FFmpeg & FFprobe** | Optional Local Toolchain | Audio/video trimming, format conversion, and stream probing | Install via `winget install Gyan.FFmpeg` |
| **Android SDK / Flutter**| Optional Build Pipeline | Native APK compilation | Requires Android Studio & Flutter SDK on Windows |
| **macOS / Xcode** | Platform-Restricted | Native iOS IPA compilation | Physically requires Apple macOS hardware with Xcode |

---

## 2. Platform Build Limitations (Truth in Engineering)

### 2.1 iOS Builder on Windows
- Apple does not provide Xcode or the iOS SDK toolchain for Windows.
- ADIX properly scaffolds complete SwiftPM and iOS packages (`Package.swift`, source structures, manifest).
- When running on Windows, ADIX truthfully marks the native binary compilation step as `blocked_environment` with actionable instructions rather than falsely reporting an IPA was compiled.

### 2.2 Android Builder
- When Android SDK and `flutter` are not installed on system PATH, ADIX analyzes the project, validates Dart/Flutter syntax, and generates build manifests with truthful environment diagnostic notes.

### 2.3 Ollama Vision Model
- When Ollama is offline or `llama3.2-vision` is not loaded, ADIX vision endpoints now fail honestly with HTTP 503 ("Vision model unavailable or timed out") rather than generating fabricated camera/screen descriptions.
