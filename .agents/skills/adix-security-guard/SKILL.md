---
name: adix-security-guard
description: Curated defensive cybersecurity skill for secure code review, secret leak prevention, OWASP Top 10 web audit, and local system port hardening. 100% clean and compliant with Windows Defender.
---

# ADIX Security Guard (Defensive & Developer Security)

This skill provides step-by-step instructions and decision rules for auditing code and systems for vulnerabilities and exposures without utilizing or generating weaponized exploit payloads.

## Core Capabilities

1. **Automated Secure Code Review**:
   - Spotting hardcoded secrets (API keys, AWS credentials, private keys, database passwords).
   - SQL Injection prevention: converting string interpolation (`f"SELECT ... {id}"`) to parameterized queries (`?` or `%s`).
   - Command Injection prevention: replacing `subprocess.Popen(..., shell=True)` with argument lists.
   - Deserialization safety: replacing `pickle.loads` or `yaml.load(..., Loader=yaml.Loader)` with `json.loads` or `yaml.safe_load`.

2. **Workstation & Network Hardening**:
   - Inspecting open listening ports to ensure internal development servers are bound to `127.0.0.1` rather than exposed to the entire LAN (`0.0.0.0`).
   - Checking for sensitive files (`.env`, `credentials.json`, `id_rsa`) to verify they are included in `.gitignore`.

3. **OWASP Top 10 Web Security**:
   - Validating CORS headers, CSRF token handling, and Content Security Policy (CSP).
   - Ensuring cookies use `HttpOnly`, `Secure`, and `SameSite=Lax/Strict`.

## Safety & Compliance Rule
- Never generate reverse shell scripts, exploit chains, or evasion techniques.
- Never disable or tamper with Windows Defender or Windows Antivirus.
- Always provide clear, actionable remediation code for every identified vulnerability.
