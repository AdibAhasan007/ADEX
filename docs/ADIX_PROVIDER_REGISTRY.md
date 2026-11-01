# ADIX AI Provider Registry & Model Routing Specification

## 1. Overview & Architecture

ADIX incorporates a centralized, multi-provider AI engine allowing users to leverage either 100% private local models (Ollama on the local NVIDIA RTX 4060 GPU) or external cloud providers (OpenAI, Anthropic Claude, Google Gemini, DeepSeek, and custom OpenAI-compatible endpoints) across specialized task categories.

The architecture strictly adheres to:
1. **Local-First Default**: `mode = "local_only"` by default. Missing cloud API keys never block local inference.
2. **Zero Plaintext Key Storage**: Cloud API credentials are encrypted with Windows DPAPI (`CryptProtectData`) under `%LOCALAPPDATA%/ADIX/ai_credentials.bin` and are never logged, displayed in plaintext, or transmitted to the frontend.
3. **Dynamic Hot-Reloading**: Changes saved in the AI Provider Settings UI trigger atomic reloading in the `ProviderRegistry` and dynamic resolution in the `ModelRouter` without restarting the ADIX application.
4. **Authoritative Routing Pipeline**:
   `Settings UI → Backend REST API → Persistent Settings JSON → Provider Registry → Model Router → Active Provider Adapter → Inference & Usage Tracking`

---

## 2. Component Reference

### 2.1. Provider Settings Manager (`backend/adix/ai/provider_settings.py`)
- **Storage Location**: `%LOCALAPPDATA%/ADIX/ai_provider_settings.json`
- **Managed Properties**:
  - `mode`: `"local_only"` | `"cloud_only"` | `"hybrid"`
  - `default_provider`: Primary provider (e.g. `"ollama"`, `"openai"`, `"gemini"`)
  - `default_model`: Primary model (e.g. `"qwen3.5:4b"`, `"gpt-4o"`)
  - `cloud_enabled`: Global boolean master switch for outbound network requests to AI APIs.
  - `allow_cloud_fallback`: If True, gracefully routes to local Ollama if an authorized cloud API returns a 5xx error or exceeds daily budget.
  - `routing`: Task-specific routing table (`general_chat`, `coding`, `vision`, `reasoning`, `skills`). Unmapped tasks automatically inherit `default_provider`.
  - `daily_budget_usd` & `daily_token_limit`: Configurable daily safety limits.

### 2.2. Provider Registry (`backend/adix/ai/provider_registry.py`)
- Maintains thread-safe active instances of providers (`OllamaProvider`, `OpenAIProvider`, `GeminiProvider`, `ClaudeProvider`, `DeepSeekProvider`, `CustomProvider`).
- Employs a re-entrant lock (`threading.RLock`) and atomic dictionary swapping to prevent in-flight inference requests from encountering partially initialized providers during reloads.

### 2.3. Model Router (`backend/adix/ai/model_router.py`)
- **`select_route(task, preferred_provider, preferred_model)`**:
  - In `LOCAL_ONLY` mode: strictly returns `("ollama", model, "local")`. Rejects cloud routing even if explicitly preferred.
  - In `CLOUD_ONLY` mode: verifies `cloud_enabled`; requires an active cloud provider; raises `PermissionError` or `ValueError` honestly if misconfigured.
  - In `HYBRID` mode: if `cloud_enabled` is False, forces local Ollama. Otherwise, checks task-specific overrides or falls back to `default_provider`.
- **`generate(...)`**:
  - Enforces budget limit checks before dispatching cloud requests.
  - Records input/output token counts, latency, and cost estimates via `UsageTracker`.
- **`stream(...)`**:
  - Enforces budget check prior to starting token stream.
  - Tracks character accumulation and request latency.
  - In a `finally` block, records token estimates and logs `is_error=True` on premature client cancellation or socket error.

### 2.4. Secure DPAPI Credential Store (`backend/adix/ai/secure_credentials.py`)
- Direct Windows DPAPI interface via `ctypes.windll.crypt32.CryptProtectData`.
- Plaintext keys never touch files or JSON configs.
- Returns masked tokens (`sk-proj-...cdef`) to the frontend for verification.

### 2.5. Usage & Budget Tracker (`backend/adix/ai/usage_tracker.py`)
- Tracks total and daily requests, tokens, costs, and error rates per provider and model.
- Automatically halts cloud generation or streaming when daily budget or token limits are exceeded.

---

## 3. Supported Providers & Capabilities

| Provider ID | Type | Default Model | Capabilities | Local / Cloud | Verified Status |
|---|---|---|---|---|---|
| `ollama` | `ollama` | `qwen3.5:4b` | Text, Streaming | Local (RTX 4060) | **VERIFIED REAL INTEGRATION** |
| `openai` | `openai` | `gpt-4o-mini` | Text, Vision, Streaming, Tools | Cloud | **VERIFIED WITH MOCKS** |
| `gemini` | `gemini` | `gemini-1.5-flash` | Text, Vision, Streaming, Tools | Cloud | **VERIFIED WITH MOCKS** |
| `claude` | `claude` | `claude-3-5-haiku-20241022` | Text, Vision, Streaming, Tools | Cloud | **VERIFIED WITH MOCKS** |
| `deepseek` | `deepseek` | `deepseek-chat` | Text, Streaming, Reasoning | Cloud | **VERIFIED WITH MOCKS** |
| `custom` | `custom` | User-defined | Text, Vision, Streaming | User Endpoint | **VERIFIED WITH MOCKS** |

*Note: All cloud integrations are verified with deterministic mock tests. Real live execution requires user-provided API keys in Settings.*
