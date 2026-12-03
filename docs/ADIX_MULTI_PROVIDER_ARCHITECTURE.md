# ADIX Multi-Provider AI Architecture

## 1. Executive Summary

ADIX is designed as a **Local-First, Cloud-Optional** intelligent Windows desktop assistant. While its primary and default inference engine operates 100% offline via local models (Ollama running `qwen3.5:4b` accelerated by the system's NVIDIA RTX 4060 GPU), ADIX features a modular, enterprise-grade Multi-Provider AI Engine.

This architecture enables seamless, plug-and-play integration with major cloud frontier models (OpenAI, Google Gemini, Anthropic Claude, DeepSeek) and arbitrary OpenAI-compatible custom endpoints (Together AI, Groq, vLLM, Ollama remote, Mistral, etc.) without requiring rewrites or compromising local autonomy.

---

## 2. Core Architectural Principles

1. **Local-First Strict Default**:
   - `mode` defaults to `local_only`.
   - `cloud_enabled` defaults to `false`.
   - `allow_cloud_fallback` defaults to `false`.
   - Cloud inference is strictly opt-in and cannot trigger silently. If no cloud keys are configured or cloud mode is not chosen, all operations run on the local GPU.

2. **Provider Abstraction (`AIProvider`)**:
   - All providers inherit from a unified abstract base class (`backend.adix.ai.provider_interface.AIProvider`).
   - Standardized input/output models: `ChatRequest`, `ChatResponse`, `StreamChunk`, `ModelInfo`, `ConnectionTestResult`.
   - Capability-driven dispatch (`text`, `vision`, `streaming`, `tools`, `reasoning`).

3. **Multi-Layer Security**:
   - Zero plaintext storage: Windows DPAPI encryption protects API keys at rest (`%LOCALAPPDATA%/ADIX/ai_credentials.bin`).
   - Server-Side Request Forgery (SSRF) defense: Custom endpoints enforce HTTPS, permit local loopback (`127.0.0.1`, `localhost`), and proactively block private RFC-1918 / cloud metadata IPs.
   - Key masking: Endpoints and frontend inspect masked representations (`sk-...abcd`), never plaintext keys.

4. **Dynamic Smart Model Router**:
   - Routes requests according to operational modes: `local_only`, `cloud_only`, or `hybrid`.
   - Hybrid mode maps tasks (`general_chat`, `coding`, `vision`, `reasoning`, `skills`) to specific configured provider/model pairs.
   - Cost and usage governance tracks real-time token counts, enforces daily token limits, and blocks requests when daily USD budgets are exceeded.

---

## 3. Class & Component Hierarchy

```mermaid
graph TD
    App[ADIX FastAPI Backend] --> ModelRouter[ModelRouter]
    ModelRouter --> ProviderRegistry[ProviderRegistry]
    ModelRouter --> ProviderSettings[ProviderSettingsManager]
    ModelRouter --> SecureCreds[SecureCredentialStore - Windows DPAPI]
    ModelRouter --> UsageTracker[UsageTracker]

    ProviderRegistry --> Ollama[OllamaProvider - Local RTX 4060]
    ProviderRegistry --> OpenAI[OpenAIProvider - Official SDK]
    ProviderRegistry --> Gemini[GeminiProvider - Google GenAI]
    ProviderRegistry --> Claude[ClaudeProvider - Anthropic Messages]
    ProviderRegistry --> DeepSeek[DeepSeekProvider - V3 / R1 Reasoner]
    ProviderRegistry --> Custom[CustomOpenAIProvider - SSRF-Guarded]

    App --> SettingsUI[Frontend React UI: AIProvidersSettings]
```

---

## 4. Subsystem Details

### 4.1. Universal Provider Layer (`backend/adix/ai/providers/`)

Every provider conforms to `AIProvider`:

- **`OllamaProvider`**:
  - Connects to local daemon at `http://127.0.0.1:11434`.
  - Dynamically fetches available models from `/api/tags`.
  - Discovers vision capabilities (e.g., `llava`, `bakllava`, `llama3.2-vision`).
  - Supports standard chat and native SSE streaming.

- **`OpenAIProvider`**:
  - Uses `openai.AsyncOpenAI`.
  - Supports GPT-4o, GPT-4o-mini, o1, o3-mini models.
  - Multimodal base64/URL vision content arrays.
  - Non-billable models listing for latency-benchmarked connection testing.

- **`GeminiProvider`**:
  - Uses `google.genai` Client / REST API.
  - Formats user/model turns, multimodal inline data objects.
  - Discovers Gemini 2.0 Flash, Gemini 1.5 Pro/Flash.

- **`ClaudeProvider`**:
  - Uses `anthropic.AsyncAnthropic`.
  - Isolates system instructions from message arrays per Anthropic Messages API specification.
  - Supports Claude 3.5 Sonnet, Claude 3.5 Haiku, Claude 3 Opus.

- **`DeepSeekProvider`**:
  - Uses OpenAI-compatible AsyncOpenAI client configured for `https://api.deepseek.com`.
  - Supports `deepseek-chat` (V3) and `deepseek-reasoner` (R1).
  - Captures and preserves `reasoning_content` chain-of-thought tokens.

- **`CustomOpenAIProvider`**:
  - Generic client for Together AI, Groq, Mistral, self-hosted vLLM/LocalAI.
  - Strict SSRF URL validation prior to client creation.

### 4.2. Secure Credential Storage (`backend/adix/ai/secure_credentials.py`)

- Utilizes Windows DPAPI (`CryptProtectData` / `CryptUnprotectData`) via `ctypes`.
- Keys are tied to the local logged-in Windows user account (`Adib`).
- Encrypted blob is written to `%LOCALAPPDATA%/ADIX/ai_credentials.bin`.
- Fallbacks allow runtime overrides via standard environment variables (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPSEEK_API_KEY`).
- In-memory keys are strictly unshielded during active API calls; all REST serialization returns `mask_api_key(key)`.

### 4.3. Usage & Budget Tracking (`backend/adix/ai/usage_tracker.py`)

- Tracks `requests`, `input_tokens`, `output_tokens`, `cost_usd`, and `latency_seconds` per provider and model.
- Automatically calculates estimated costs using published provider pricing tables:
  - `gpt-4o`: $2.50 / $10.00 per million tokens.
  - `gpt-4o-mini`: $0.15 / $0.60 per million tokens.
  - `gemini-2.0-flash`: $0.10 / $0.40 per million tokens.
  - `claude-3-5-sonnet`: $3.00 / $15.00 per million tokens.
  - `deepseek-chat`: $0.14 / $0.28 per million tokens.
  - `ollama` (Local): **$0.00 / Free**.
- Daily limits enforce automated circuit breakers (`daily_budget_usd`, `daily_token_limit`).

### 4.4. Smart Model Router (`backend/adix/ai/model_router.py`)

Execution Flow:
1. Router receives `ChatRequest(task=TaskType.CODING, ...)`.
2. Evaluates `OperationMode`:
   - `local_only`: Overrides target provider to `ollama`.
   - `cloud_only`: Validates `cloud_enabled=True`. Selects routing target or default cloud provider.
   - `hybrid`: Checks task routing matrix (`routing.coding`).
3. Capability Verification: Ensures candidate provider/model supports required capability (e.g. `vision`).
4. Budget Check: Confirms daily token and cost limits are not exceeded.
5. Execution & Fallback: Invokes `provider.generate()`. If an external call fails and `allow_cloud_fallback=True`, routes back to local Ollama.
6. Usage Logging: Records token counts and cost in `UsageTracker`.

---

## 5. Storage Layout

All persistent configuration and secure state reside outside the codebase under Windows Local AppData:

```
%LOCALAPPDATA%\ADIX\
├── ai_settings.json       # Operational mode, provider configurations, task routing matrix
├── ai_credentials.bin    # Windows DPAPI encrypted credential vault
├── ai_usage.json          # Historical token usage, latency metrics, and costs
```
