"""Permission rules, path safety, and injection sanitization for the agent gateway."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any

from .contracts import AgentAuthority

DISALLOWED_EXTENSIONS = {
    ".exe", ".bat", ".cmd", ".ps1", ".vbs", ".msi", ".com", ".scr", ".pif", ".cpl", ".reg"
}

INJECTION_PATTERNS = [
    re.compile(r"<\|im_start\|>[\s\S]*?(?:<\|im_end\|>|$)", re.IGNORECASE),
    re.compile(r"\[INST\][\s\S]*?(?:\[/INST\]|$)", re.IGNORECASE),
    re.compile(r"<\|im_start\|>", re.IGNORECASE),
    re.compile(r"<\|im_end\|>", re.IGNORECASE),
    re.compile(r"<\|system\|>", re.IGNORECASE),
    re.compile(r"\[INST\]", re.IGNORECASE),
    re.compile(r"\[/INST\]", re.IGNORECASE),
    re.compile(r"(\n|^)system\s*:\s*", re.IGNORECASE),
]


class PermissionDeniedError(PermissionError):
    """Operation rejected due to security or scope boundaries."""


def validate_authority(authority: AgentAuthority, tool_name: str) -> None:
    """Ensure the call is authorized within active bounds."""
    try:
        authority.validate_context()
    except (AttributeError, PermissionError) as exc:
        raise PermissionDeniedError(str(exc)) from None
    if authority.is_expired():
        raise PermissionDeniedError("Agent authority has expired.")
    if not authority.can_execute_step():
        raise PermissionDeniedError(
            f"Step limit ({authority.max_steps}) exceeded for task '{authority.task_id}'."
        )
    if tool_name not in authority.allowed_tools:
        raise PermissionDeniedError(
            f"Tool '{tool_name}' is not permitted for task '{authority.task_id}'."
        )


def validate_safe_relpath(rel_path: str) -> str:
    """Validate relative path to prevent directory traversal or drive escapes."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError("Relative path must be non-empty text.")
    if "\x00" in rel_path:
        raise PermissionDeniedError("Path contains prohibited null bytes.")

    normalized = rel_path.replace("\\", "/").strip()
    if normalized.startswith("/") or ":" in normalized:
        raise PermissionDeniedError("Absolute paths or drive specifications are prohibited.")

    parts = normalized.split("/")
    if any(p in ("..", ".") for p in parts if p):
        raise PermissionDeniedError("Path traversal sequences ('..') are strictly prohibited.")

    return normalized


def validate_folder_target(path: Path) -> None:
    """Ensure a target folder is a directory and not an executable binary."""
    ext = path.suffix.lower()
    if ext in DISALLOWED_EXTENSIONS:
        raise PermissionDeniedError(
            f"Executable file '{path.name}' cannot be targeted as a folder."
        )
    if path.exists() and not path.is_dir():
        raise PermissionDeniedError(
            f"Target path '{path}' is a regular file, not a directory."
        )


def sanitize_observation(output: Any) -> Any:
    """Sanitize tool output to neutralize prompt injection patterns."""
    if isinstance(output, str):
        sanitized = output
        for pattern in INJECTION_PATTERNS:
            sanitized = pattern.sub("[filtered]", sanitized)
        return sanitized
    if isinstance(output, dict):
        return {k: sanitize_observation(v) for k, v in output.items()}
    if isinstance(output, list):
        return [sanitize_observation(item) for item in output]
    return output
