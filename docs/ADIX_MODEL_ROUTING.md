# ADIX Model Routing & Operation Modes

## 1. Overview

The ADIX Smart Model Router (`backend/adix/ai/model_router.py`) determines how incoming requests are dispatched to local and cloud AI models. It balances performance, cost, and strict user privacy preferences.

---

## 2. Operation Modes

ADIX supports 3 distinct operation modes configurable in the UI:

```
[ Local Only (Default) ]    [ Hybrid Mode ]    [ Cloud Only ]
```

### 2.1. `local_only` (Default)
- **Behavior**: All requests, regardless of task type or routing configuration, are directed exclusively to the local Ollama instance (`qwen3.5:4b` on RTX 4060).
- **Privacy**: Zero external network requests. Completely offline capable.
- **Cost**: **$0.00**.
- **Cloud Fallback**: Forbidden. Even if local Ollama encounters an error, no cloud request will ever be initiated.

### 2.2. `hybrid`
- **Behavior**: Selects models per task based on the **Task Model Routing Matrix**.
- **Tasks Configured**:
  1. `general_chat`: Quick conversational responses, day-to-day queries.
  2. `coding`: Code generation, refactoring, and AST inspections.
  3. `vision`: Image analysis, screenshot inspection, and visual reasoning.
  4. `reasoning`: Complex multi-step reasoning, mathematical proofs, long-horizon planning.
  5. `skills`: Specialized tool executions and workflow automations.
- **Example Recommended Setup**:
  - `general_chat` -> Local Ollama (`qwen3.5:4b`) [Zero cost, sub-50ms latency]
  - `coding` -> Claude 3.5 Sonnet or OpenAI GPT-4o
  - `vision` -> Local LLaVA or Gemini 2.0 Flash
  - `reasoning` -> DeepSeek R1 (`deepseek-reasoner`)
  - `skills` -> Local Ollama (`qwen3.5:4b`)

### 2.3. `cloud_only`
- **Behavior**: Routes all requests to configured cloud frontier models.
- **Use Case**: Running ADIX on low-power devices, laptops on battery without GPU acceleration, or when maximum model parameter capability is needed for all prompts.
- **Fallback**: If `allow_cloud_fallback` is enabled, falls back to local Ollama when cloud services timeout or encounter API outages.

---

## 3. Fallback & Circuit Breakers

### 3.1. Cloud Fallback Permission (`allow_cloud_fallback`)
- **Default**: `False` (Blocked).
- When `False`, if an external cloud API call fails (HTTP 429 rate limit, 500 server error, network timeout), the error is returned to the user with actionable diagnostics.
- When `True`, ADIX automatically falls back to local Ollama and logs a graceful degraded event.

### 3.2. Budget & Token Limit Protection
Before dispatching any billable request:
1. `UsageTracker.check_budget(estimated_tokens=500)` checks if daily token or USD budget limits have been breached.
2. If exceeded, the request is rejected with `BudgetExceededError`, preventing unexpected cloud bills.

### 3.3. Capability Enforcement
If a task requires visual analysis (e.g. `images` attached to the prompt), the router checks `provider.supports(ModelCapability.VISION)`. If the configured provider or model lacks multimodal support, the router alerts the caller or chooses an authorized vision-capable fallback.
