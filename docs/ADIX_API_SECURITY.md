# ADIX API Security, Credential Protection & SSRF Defense

Security is a foundational pillar of the ADIX assistant. Integrating external cloud and custom endpoints requires strict controls to protect personal data, prevent API key exfiltration, and defend against local network reconnaissance.

---

## 1. Windows DPAPI Credential Vault

### 1.1. Threat Model & Design
Storing API keys in plain text files (e.g. `.env`, `settings.json`, SQLite databases) exposes them to malicious extensions, unauthorized desktop processes, and accidental git commits.

### 1.2. Implementation (`backend/adix/ai/secure_credentials.py`)
- ADIX uses the **Windows Data Protection API (DPAPI)** via native Win32 calls (`CryptProtectData` and `CryptUnprotectData`).
- Keys are encrypted with a key derived from the user's Windows logon credentials and hardware state:
  ```python
  # Conceptual ctypes invocation
  ctypes.windll.crypt32.CryptProtectData(
      ctypes.byref(data_in),
      "ADIX_AI_CREDENTIALS",
      None,
      None,
      None,
      0,
      ctypes.byref(data_out)
  )
  ```
- The ciphertext is written to `%LOCALAPPDATA%/ADIX/ai_credentials.bin`.
- Other Windows user accounts, non-elevated guest sessions, or external systems cannot decrypt this file.

### 1.3. Key Masking in Memory & Network Responses
- The REST API (`/api/ai/providers`, `/api/ai/settings`) never returns plaintext keys.
- All serialized responses use `mask_api_key(key)`:
  - Example: `sk-proj-abc123456789xyz999` -> `sk-...z999`.
- Plaintext keys exist in memory only during the instantaneous creation and dispatch of the HTTPS client request.

---

## 2. Server-Side Request Forgery (SSRF) Defense

### 2.1. Threat Scenario
Allowing custom AI endpoints could theoretically allow a malicious actor or prompt injection to point ADIX at internal infrastructure:
- Cloud metadata services: `http://169.254.169.254/latest/meta-data/`
- Local router admin interfaces: `http://192.168.1.1`
- Internal LAN services: `http://10.0.0.1`

### 2.2. Enforcement Policy (`backend/adix/ai/providers/custom_provider.py`)
`validate_url_security(url)` enforces:
1. **Scheme Validation**:
   - Remote hosts strictly require `https://`. Unencrypted `http://` over public internet is rejected.
2. **Local Loopback Whitelist**:
   - `http://127.0.0.1`, `http://localhost`, and `http://[::1]` are explicitly permitted for local developer tools, llama.cpp, and vLLM.
3. **DNS Resolution & IP Range Blocking**:
   - Hostnames are resolved to IPv4/IPv6 addresses before requests are made.
   - Private IP blocks are blocked:
     - `10.0.0.0/8` (RFC 1918)
     - `172.16.0.0/12` (RFC 1918)
     - `192.168.0.0/16` (RFC 1918)
     - `169.254.0.0/16` (Link-local & AWS/GCP/Azure metadata)
     - `100.64.0.0/10` (Carrier-grade NAT)

---

## 3. Cost & Budget Guardrails

To prevent accidental runaway API bills during automated tasks:
1. **Daily USD Budget Cap**: Defaults to $5.00/day (customizable in UI).
2. **Daily Token Limit**: Defaults to 500,000 tokens/day.
3. **Circuit Breaker**: When breached, cloud calls are immediately halted with `BudgetExceededError`, requiring explicit user reset or limit elevation.
4. **Local Default**: All local Ollama inference incurs **$0.00** and has infinite token budget.
