# ADIX AI Provider Setup Guide

This guide explains how to configure and verify AI providers in ADIX.

ADIX supports 6 provider types:
1. **Local Ollama** (Default - Zero API keys, 100% offline)
2. **OpenAI** (Cloud Optional)
3. **Google Gemini** (Cloud Optional)
4. **Anthropic Claude** (Cloud Optional)
5. **DeepSeek** (Cloud Optional)
6. **Custom OpenAI-Compatible API** (Cloud/Self-Hosted Optional)

---

## 1. Local Ollama (Default)

ADIX is pre-configured to use local Ollama with your NVIDIA RTX 4060 GPU.

### Prerequisites:
- Ollama installed and running on Windows.
- Verified local model pulled: `qwen3.5:4b` (or other desired models).

### Verification:
```powershell
ollama list
ollama run qwen3.5:4b "Hello ADIX"
```

### In ADIX Settings:
1. Navigate to **Settings -> AI Providers & Models**.
2. Notice `Local Ollama (RTX 4060)` is listed with endpoint `http://127.0.0.1:11434`.
3. Click **Test Connection**. A green badge should confirm `Connected to local Ollama (v...)`.

---

## 2. OpenAI Configuration

### API Key Acquisition:
1. Sign in to your [OpenAI Platform](https://platform.openai.com/api-keys).
2. Generate an API Key (format: `sk-...`).

### Setup in ADIX:
1. In **Settings -> AI Providers & Models**, locate the **OpenAI** card.
2. Enter your API Key in the **API Key** input field.
3. Select your desired default model (e.g., `gpt-4o-mini` or `gpt-4o`).
4. Click **Save & Encrypt**. The key will be encrypted into `%LOCALAPPDATA%/ADIX/ai_credentials.bin` using Windows DPAPI.
5. Click **Enable**.
6. Click **Test Connection** to verify latency and model list connectivity.

---

## 3. Google Gemini Configuration

### API Key Acquisition:
1. Sign in to [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Create an API Key (format: `AIza...`).

### Setup in ADIX:
1. In **Settings -> AI Providers & Models**, locate the **Google Gemini** card.
2. Enter your API Key.
3. Select your default model (e.g., `gemini-2.0-flash` or `gemini-1.5-pro`).
4. Click **Save & Encrypt**, then **Enable**.
5. Click **Test Connection** to confirm connectivity.

---

## 4. Anthropic Claude Configuration

### API Key Acquisition:
1. Sign in to the [Anthropic Console](https://console.anthropic.com/settings/keys).
2. Create an API Key (format: `sk-ant-...`).

### Setup in ADIX:
1. In **Settings -> AI Providers & Models**, locate the **Anthropic Claude** card.
2. Enter your API Key.
3. Select default model (e.g., `claude-3-5-sonnet-20241022` or `claude-3-5-haiku-20241022`).
4. Click **Save & Encrypt**, then **Enable**.
5. Click **Test Connection** to verify latency and models.

---

## 5. DeepSeek Configuration

### API Key Acquisition:
1. Sign in to the [DeepSeek Open Platform](https://platform.deepseek.com/api_keys).
2. Create an API Key (format: `sk-...`).

### Setup in ADIX:
1. In **Settings -> AI Providers & Models**, locate the **DeepSeek** card.
2. Enter your API Key.
3. Default endpoint is pre-filled: `https://api.deepseek.com`.
4. Choose between `deepseek-chat` (V3) and `deepseek-reasoner` (R1 reasoning).
5. Click **Save & Encrypt**, then **Enable**.
6. Click **Test Connection**.

---

## 6. Custom OpenAI-Compatible Endpoints

ADIX allows connecting to any third-party provider offering an OpenAI-compatible `/chat/completions` API (e.g., Together AI, Groq, Mistral, Perplexity, OpenRouter, vLLM, or self-hosted servers).

### Setup in ADIX:
1. Click **+ Add Custom API** in the Registered Providers card header.
2. Fill in:
   - **Provider ID**: e.g., `together_ai` or `groq`.
   - **Display Name**: e.g., `Together AI (Llama 3.3)`.
   - **Base URL**: e.g., `https://api.together.xyz/v1` or `https://api.groq.com/openai/v1`.
   - **API Key**: Provider secret key.
   - **Default Model**: e.g., `meta-llama/Llama-3.3-70B-Instruct-Turbo`.
3. Click **Add & Encrypt Provider**.

### SSRF Protection Policy:
- **Remote Endpoints**: Must use `https://`. Unencrypted `http://` to remote hosts is rejected.
- **Private Networks**: Remote URLs that resolve to RFC 1918 addresses (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) or link-local cloud metadata (`169.254.169.254`) are strictly blocked.
- **Local Loopback**: `http://127.0.0.1`, `http://localhost`, and `http://[::1]` are explicitly permitted for local developer tools and self-hosted model engines.

---

## 7. Environment Variable Fallbacks

For CI/CD and developer automation, ADIX detects environment variables if no DPAPI key has been stored via the UI:

| Provider | Environment Variable |
| :--- | :--- |
| OpenAI | `OPENAI_API_KEY` |
| Google Gemini | `GEMINI_API_KEY` |
| Anthropic Claude | `ANTHROPIC_API_KEY` |
| DeepSeek | `DEEPSEEK_API_KEY` |
