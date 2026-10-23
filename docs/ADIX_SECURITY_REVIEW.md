# ADIX Security Hardening & Threat Model Review

## 1. Executive Summary

This security review details the security hardening measures implemented across ADIX to eliminate test bypasses, prevent voice replay attacks, secure custom skills execution, prevent command injection, and isolate untrusted operations.

---

## 2. Vulnerability Remediations

### 2.1 Elimination of Test Ownership Bypass (`X-Test-Bypass-Owner`)
- **Vulnerability**: An HTTP header `X-Test-Bypass-Owner: 1` previously allowed bypassing speaker verification and owner biometric authorization.
- **Root Cause**: The bypass check in `desktop_dictate` did not verify whether the server was running in test mode.
- **Hardening Applied**:
  - `create_app(allow_test_bypass=False)` was refactored with `allow_test_bypass: bool = False` as the strict, secure production default.
  - In `desktop_dictate`, the check strictly enforces:
    ```python
    if getattr(app.state, "allow_test_bypass", False) and req.headers.get("X-Test-Bypass-Owner") == "1":
        # permitted ONLY in isolated automated test fixtures
    ```
  - In production, `allow_test_bypass` is `False`. The header is completely ignored, and requests without valid cryptographic speaker receipts fail closed with HTTP 403.

### 2.2 Single-Use Receipt Replay Prevention
- **Vulnerability**: Authorization receipts issued upon successful voice verification could potentially be replayed within their validity window.
- **Root Cause**: `validate_receipt(receipt)` only checked timestamp expiration (`now <= expires_at`) and HMAC signature without consuming the receipt identifier.
- **Hardening Applied**:
  - `validate_receipt(receipt, consume=True)` was updated to atomically consume receipts in SQLite upon validation.
  - Replayed receipts immediately fail validation with `receipt_already_consumed`.
  - Nonces and cryptographic HMAC SHA-256 signatures ensure receipts cannot be modified or forged.

### 2.3 Safe Custom Skills Sandbox & AST Evaluation
- **Vulnerability**: Custom skills with mathematical expressions or dynamically evaluated actions could execute arbitrary code if evaluated using `eval()`.
- **Root Cause**: Dynamic evaluation patterns.
- **Hardening Applied**:
  - Zero `eval()` or `exec()` in the custom skills engine.
  - Implemented `safe_calculate()` using Python `ast.parse` in `eval` mode.
  - Strictly limited AST nodes to `ast.Constant` (numeric only), `ast.BinOp` (Add, Sub, Mult, Div, Pow, Mod), and `ast.UnaryOp` (USub).
  - Any function call (`ast.Call`), attribute access (`ast.Attribute`), or import (`__import__`) immediately raises a `ValueError` without execution.
  - Tool execution is constrained to a fixed, whitelist registry (`SkillToolRegistry`).

### 2.4 Command Injection & Subprocess Hardening (FFmpeg)
- **Vulnerability**: Unsanitized media file paths or transform parameters could lead to shell command injection if executed with `shell=True`.
- **Hardening Applied**:
  - `MediaSpecialist.transform()` uses `subprocess.run(cmd, shell=False)` where `cmd` is an explicit list of validated string arguments.
  - Filenames are sanitized using `Path(filename).name` and regex stripping (`[^\w\-.]`) to eliminate directory traversal sequences (`../`).
  - Execution timeout is enforced at 60s to prevent denial-of-service hanging.

### 2.5 Path Traversal Protection
- File download and upload routes (`/api/media/download`, `/api/media/upload`, `/api/workspace/files`) strictly verify that resolved paths are relative to their designated storage roots (`target.is_relative_to(root)`).
- Attempts to escape the directory root fail with HTTP 404 or 400.

---

## 3. Defense-in-Depth Policies

1. **Local-First Credential Isolation**: Runtime data is kept outside the source repository in `%LOCALAPPDATA%/ADIX`.
2. **Physical Stop & Mute Control**: Physical stop controls remain functional and immediately cancel in-flight tasks and processes.
3. **Fail-Closed Biometrics**: Missing or uninitialized neural verifier models fail closed; they never silently downgrade to permissive heuristics.
