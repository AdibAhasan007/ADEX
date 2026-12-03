# Existing technology stack

Scan date: 2026-11-01. This document records the stack found in manifests and source; it does not select a target stack.

## Languages and runtimes

- Python `>=3.12` (`backend/pyproject.toml`), Ruff target `py311`.
- TypeScript `~5.9.3`, React `^19.2.0`, Node package runtime is module-based (`frontend/package.json`).
- Rust 2021 edition for the Tauri desktop host (`desktop/Cargo.toml`).
- CSS, HTML, Markdown, PowerShell, Windows CMD, Inno Setup script, JSON, and SVG assets.

## Backend dependencies

Declared in `backend/pyproject.toml`:

- Runtime: `fastapi>=0.115,<1`, `starlette>=0.49.1,<1`, `uvicorn>=0.34,<1`, `httpx>=0.28,<1`, `h11>=0.16,<1`, `psutil>=7,<8`, `numpy>=2,<3`, `python-multipart>=0.0.32,<1`, `openai>=2.26,<3`, `anthropic>=1.15,<2`, `Pillow>=12.3,<13`, `pypdf>=6.16,<7`.
- Optional development: `pytest>=8,<10`, `ruff>=0.17,<1`.
- Optional speech: `espeakng-loader==0.2.4`, `faster-whisper==1.2.1`, `kokoro-onnx==0.6.1`, `numpy>=2,<3`.
- Optional browser: `playwright==1.64.0`.
- Optional owner verification: `sherpa-onnx==2.0.0`, `sherpa-onnx-core==2.0.0`.

## Frontend dependencies

Declared in `frontend/package.json`:

- Runtime: `react^19.2.0`, `react-dom^19.2.0`, `lucide-react^0.468.0`, `pdfjs-dist^6.4.299`, `three 0.186.1`.
- Development/build/test: `@tauri-apps/cli^2.9.0`, `@testing-library/jest-dom^6.9.1`, `@testing-library/react^16.3.0`, `@testing-library/user-event^14.6.1`, `@types/react^19.2.0`, `@types/react-dom^19.2.0`, `@types/three 0.186.0`, `@vitejs/plugin-react^6.1.2`, `jsdom^26.1.0`, `prettier^3.9.10`, `typescript~5.9.3`, `vite^8.3.4`, `vitest^5.0.5`.

## Desktop/build stack

- Tauri `2` with tray-icon feature and `tauri-build 2`.
- Inno Setup script at `packaging/adix_setup.iss`.
- Vite config at `frontend/vite.config.ts`; TypeScript project references at `frontend/tsconfig.json`.
- Source launcher: `scripts/run.py`, `Start-ADIX.cmd`, `scripts/start.ps1`.

## Existing framework and integration signals

- FastAPI route decorators and Starlette middleware.
- Pydantic request schemas with strict/forbidden-extra policies in selected models.
- SQLite via Python `sqlite3` and explicit schema/migration statements.
- Local Ollama plus OpenAI-compatible, OpenAI, Gemini, Anthropic, and DeepSeek provider adapters.
- Local speech engines and cloud Gemini speech recognition/synthesis routes.
- Playwright/browser worker and Docker transport for constrained source/build qualification.
- Windows-native audio, identity, registry, hotkey, notification, screen, and process operations.
- Three.js visualization and Web Audio playback metering in the UI.

## Runtime/config surfaces

- `ADIX_DATA_DIR` and workspace `.adix_data` select private persistent data.
- `ai_provider_settings.json` stores mode, route, provider, budget, and cloud-consent configuration.
- Encrypted credential storage is handled by the AI credential store; provider settings and voice asset manifests are separate.
- Backend route/API behavior is configured through Pydantic request models, provider settings, speech settings, owner policies, and worker lock/qualification manifests.

## Deprecated/EOL scan result

The static scan did not establish a definitive deprecated or end-of-life status for any declared library. The manifests use range constraints for most runtime packages and exact pins for selected optional speech/browser/owner packages; definitive lifecycle status requires a time-specific dependency advisory check rather than source inspection alone.
