import json
import base64
import smtplib
import threading
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Dict, List

from ..ai.persistence import atomic_write
from ..owner.crypto import protect, unprotect

_CONFIG_LOCK = threading.RLock()
_PASSWORD_ENTROPY = b"ADIX-SMTP-PASSWORD-V1"


def get_runtime_dir() -> Path:
    from ..ai.config import data_root
    base = data_root()
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_config_path() -> Path:
    return get_runtime_dir() / "email_config.json"


def load_email_config() -> Dict[str, Any]:
    cfg_file = get_config_path()
    defaults = {
        "configured": False,
        "provider": "smtp",
        "smtp_host": "",
        "smtp_port": 587,
        "use_tls": True,
        "username": "",
        "password": "",
        "from_address": "",
        "from_name": "ADIX Personal Assistant",
    }
    if cfg_file.is_file():
        try:
            with open(cfg_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                encrypted_password = data.pop("password_dpapi", None)
                if encrypted_password:
                    data["password"] = unprotect(
                        base64.b64decode(encrypted_password, validate=True), entropy=_PASSWORD_ENTROPY,
                    ).decode("utf-8")
                defaults.update(data)
                defaults["configured"] = bool(defaults.get("smtp_host") and defaults.get("username"))
        except Exception as exc:
            raise ValueError("Stored email configuration cannot be decoded. Restore it before saving changes.") from exc
    return defaults


def get_safe_email_config() -> Dict[str, Any]:
    cfg = load_email_config()
    safe = dict(cfg)
    if safe.get("password"):
        safe["password"] = "••••••••"
    return safe


def save_email_config(new_cfg: Dict[str, Any]) -> Dict[str, Any]:
    with _CONFIG_LOCK:
        return _save_email_config(new_cfg)


def _save_email_config(new_cfg: Dict[str, Any]) -> Dict[str, Any]:
    current = load_email_config()
    for k, v in new_cfg.items():
        if k == "password" and v == "••••••••":
            continue  # Keep existing password
        current[k] = v

    current["configured"] = bool(current.get("smtp_host") and current.get("username"))
    cfg_file = get_config_path()
    try:
        payload = dict(current)
        secret = payload.pop("password", "")
        payload["password"] = ""
        if secret:
            payload["password_dpapi"] = base64.b64encode(protect(
                secret.encode("utf-8"), entropy=_PASSWORD_ENTROPY, description="ADIX SMTP Password",
            )).decode("ascii")
        atomic_write(cfg_file, json.dumps(payload, indent=2).encode("utf-8"))
    except Exception as e:
        raise RuntimeError(f"Failed to persist email configuration: {e}")

    return get_safe_email_config()


def prepare_email_draft(
    recipients: List[str],
    subject: str,
    body: str,
    attachments: List[str] | None = None,
) -> Dict[str, Any]:
    if not recipients:
        raise ValueError("At least one recipient email address is required.")
    if not subject.strip():
        raise ValueError("Email subject cannot be empty.")
    if not body.strip():
        raise ValueError("Email body cannot be empty.")

    clean_recipients = [r.strip() for r in recipients if r.strip()]
    if not clean_recipients:
        raise ValueError("At least one recipient email address is required.")
    verified_attachments: List[Dict[str, Any]] = []
    if attachments:
        for att in attachments:
            p = Path(att)
            if p.is_file():
                verified_attachments.append({
                    "path": str(p.resolve()),
                    "name": p.name,
                    "size_bytes": p.stat().st_size,
                })
            else:
                raise FileNotFoundError(f"Attachment file not found: {att}")

    return {
        "status": "draft_ready",
        "recipients": clean_recipients,
        "subject": subject.strip(),
        "body": body.strip(),
        "attachments": verified_attachments,
        "requires_explicit_confirmation": True,
    }


def send_email_with_confirmation(
    draft: Dict[str, Any],
    confirmed: bool,
) -> Dict[str, Any]:
    if not confirmed:
        raise PermissionError("Security Gate: Explicit user confirmation ('confirmed: true') is strictly required to send email.")

    cfg = load_email_config()
    if not cfg.get("configured"):
        raise ValueError("Email service not configured. Please configure SMTP host and credentials in Settings.")

    recipients = draft.get("recipients", [])
    subject = draft.get("subject", "")
    body = draft.get("body", "")
    attachments = draft.get("attachments", [])

    if not recipients or not subject or not body:
        raise ValueError("Invalid email draft: missing recipients, subject, or body.")

    msg = EmailMessage()
    msg["Subject"] = subject
    from_name = cfg.get("from_name", "ADIX Assistant")
    from_addr = cfg.get("from_address") or cfg.get("username")
    msg["From"] = f"{from_name} <{from_addr}>"
    msg["To"] = ", ".join(recipients)
    msg.set_content(body)

    for att in attachments:
        att_path = Path(att.get("path", ""))
        if not att_path.is_file():
            raise FileNotFoundError("An email attachment is no longer available. Rebuild the draft before sending.")
        with open(att_path, "rb") as f:
            content = f.read()
        msg.add_attachment(content, maintype="application", subtype="octet-stream", filename=att_path.name)

    smtp_host = cfg["smtp_host"]
    smtp_port = int(cfg.get("smtp_port", 587))
    username = cfg["username"]
    password = cfg["password"]
    use_tls = cfg.get("use_tls", True)

    server = None
    try:
        if smtp_port == 465:
            server = smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10)
        else:
            server = smtplib.SMTP(smtp_host, smtp_port, timeout=10)
            if use_tls:
                server.starttls()

        if username and password:
            server.login(username, password)

        server.send_message(msg)

        return {
            "success": True,
            "status": "delivered_to_smtp",
            "recipients": recipients,
            "subject": subject,
            "attachment_count": len(attachments),
            "smtp_host": smtp_host,
        }
    except Exception as e:
        raise RuntimeError(f"SMTP Delivery failed: {e}")
    finally:
        if server is not None:
            try:
                server.quit()
            except Exception:
                server.close()
