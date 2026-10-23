"""ADIX Security Guard (Defensive & Developer Auditing Engine)

Inspired by Anthropic Cybersecurity Skills (curated strictly for defensive
engineering, secure code auditing, and workspace protection).
Zero exploit payloads; 100% clean and compliant with Windows Defender.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

import psutil


class SecurityAuditor:
    """Defensive security auditor for developer code, open ports, and secret leakage."""

    # Curated regex rules for secure code review
    AUDIT_RULES: list[dict[str, Any]] = [
        {
            "id": "SEC-001",
            "name": "Hardcoded Private Key",
            "severity": "CRITICAL",
            "pattern": r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
            "remediation": "Move private keys to environment variables or local Windows Credential Vault.",
        },
        {
            "id": "SEC-002",
            "name": "Hardcoded AWS Access Key",
            "severity": "HIGH",
            "pattern": r"(?<![A-Z0-9])[A-Z0-9]{20}(?![A-Z0-9])",
            "remediation": "Do not hardcode cloud provider credentials. Use IAM roles or secret managers.",
            "validator": lambda match: match.startswith("AKIA"),
        },
        {
            "id": "SEC-003",
            "name": "Potential Hardcoded Password Assignment",
            "severity": "MEDIUM",
            "pattern": r"(?i)(?:password|passwd|secret_key|api_secret)\s*=\s*['\"][a-zA-Z0-9@#$%^&+=!_-]{6,}['\"]",
            "remediation": "Extract plaintext secret assignment into environment variables or .env file.",
        },
        {
            "id": "SEC-004",
            "name": "SQL Injection Risk (F-String Formatting)",
            "severity": "HIGH",
            "pattern": r"(?i)(?:execute|cursor\.execute|\bquery\s*=|sql\s*=)\s*\(?\s*f['\"].*(?:SELECT|INSERT|UPDATE|DELETE|DROP)\b",
            "remediation": "Use parameterized queries (e.g. cursor.execute('SELECT * FROM t WHERE id = ?', (val,))) instead of string formatting.",
        },
        {
            "id": "SEC-005",
            "name": "Command Injection Risk (Shell=True with Variables)",
            "severity": "HIGH",
            "pattern": r"(?i)subprocess\.(?:run|Popen|call)\s*\(.*shell\s*=\s*True.*",
            "remediation": "Avoid shell=True. Pass command arguments as a validated list (e.g. ['git', 'status']) without shell interpolation.",
        },
        {
            "id": "SEC-006",
            "name": "Insecure Deserialization (Pickle/Unsafe YAML)",
            "severity": "HIGH",
            "pattern": r"(?i)(?:pickle\.loads|yaml\.unsafe_load|yaml\.load\([^)]*Loader=yaml\.Loader\))",
            "remediation": "Use safe serializers like json.loads() or yaml.safe_load() to prevent arbitrary code execution.",
        },
    ]

    @classmethod
    def audit_code(cls, code: str, language: str = "python") -> list[dict[str, Any]]:
        """Audit a code snippet against curated defensive rules and return findings."""
        if not code or not code.strip():
            return []

        findings = []
        lines = code.splitlines()

        for rule in cls.AUDIT_RULES:
            pattern = re.compile(rule["pattern"])
            for line_no, line in enumerate(lines, start=1):
                matches = pattern.finditer(line)
                for match in matches:
                    validator = rule.get("validator")
                    if validator and not validator(match.group(0)):
                        continue

                    findings.append({
                        "rule_id": rule["id"],
                        "name": rule["name"],
                        "severity": rule["severity"],
                        "line_number": line_no,
                        "line_content": line.strip()[:100],
                        "remediation": rule["remediation"],
                    })

        return findings

    @classmethod
    def audit_listening_ports(cls) -> list[dict[str, Any]]:
        """Scan active TCP/UDP listening ports on the workstation for unexpected wide-open exposures."""
        open_listeners = []
        try:
            conns = psutil.net_connections(kind="inet")
            for conn in conns:
                if conn.status == "LISTEN" and conn.laddr:
                    ip = conn.laddr.ip
                    port = conn.laddr.port
                    pid = conn.pid
                    proc_name = "Unknown"
                    if pid:
                        try:
                            proc = psutil.Process(pid)
                            proc_name = proc.name()
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            pass

                    is_wildcard = ip in ("0.0.0.0", "::")
                    open_listeners.append({
                        "ip": ip,
                        "port": port,
                        "protocol": "TCP" if conn.type == 1 else "UDP",
                        "pid": pid,
                        "process_name": proc_name,
                        "is_exposed_to_lan": is_wildcard,
                        "risk_level": "WARNING" if is_wildcard and port not in (80, 443, 8765) else "INFO",
                    })
        except Exception:
            pass

        # Sort with exposed wildcard listeners on top
        open_listeners.sort(key=lambda x: (not x["is_exposed_to_lan"], x["port"]))
        return open_listeners

    @classmethod
    def audit_workspace_secrets(cls, workspace_root: str) -> list[dict[str, Any]]:
        """Audit workspace directory for uncommitted secrets or sensitive files."""
        root = Path(workspace_root)
        findings = []
        if not root.is_dir():
            return findings

        # Check for sensitive files
        sensitive_patterns = [".env", "id_rsa", "credentials.json", "service_account.json"]
        for p in root.rglob("*"):
            if ".venv" in p.parts or "node_modules" in p.parts or ".git" in p.parts:
                continue
            if p.is_file():
                if any(p.name.lower() == s for s in sensitive_patterns):
                    findings.append({
                        "type": "sensitive_file_present",
                        "path": str(p.relative_to(root)),
                        "severity": "MEDIUM",
                        "remediation": f"Ensure {p.name} is added to .gitignore and not committed to remote git repos.",
                    })

        return findings
