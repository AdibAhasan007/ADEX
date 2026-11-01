import json
from unittest.mock import MagicMock

import pytest

from adix.services import email_service as email


def test_password_is_encrypted_and_masked_save_preserves_it(tmp_path, monkeypatch):
    path = tmp_path / "email.json"
    monkeypatch.setattr(email, "get_config_path", lambda: path)
    email.save_email_config({"smtp_host": "smtp.example.invalid", "username": "owner", "password": "test-secret-value"})
    assert b"test-secret-value" not in path.read_bytes()
    assert json.loads(path.read_text())["password"] == ""
    assert email.load_email_config()["password"] == "test-secret-value"
    email.save_email_config({"password": "••••••••", "from_name": "ADIX"})
    assert email.load_email_config()["password"] == "test-secret-value"
    assert email.get_safe_email_config()["password"] == "••••••••"


def test_explicit_save_migrates_legacy_plaintext_password(tmp_path, monkeypatch):
    path = tmp_path / "email.json"
    monkeypatch.setattr(email, "get_config_path", lambda: path)
    path.write_text(json.dumps({"smtp_host": "smtp.example.invalid", "username": "owner", "password": "legacy-secret"}))
    assert email.load_email_config()["password"] == "legacy-secret"
    email.save_email_config({"password": "••••••••"})
    assert "legacy-secret" not in path.read_text()
    assert email.load_email_config()["password"] == "legacy-secret"


def test_empty_recipients_after_trimming_are_invalid():
    with pytest.raises(ValueError, match="recipient"):
        email.prepare_email_draft(["  "], "Subject", "Body")


def test_missing_attachment_prevents_send_and_smtp_failure_closes_connection(tmp_path, monkeypatch):
    monkeypatch.setattr(email, "load_email_config", lambda: {
        "configured": True, "smtp_host": "smtp.example.invalid", "smtp_port": 587,
        "username": "owner", "password": "test", "use_tls": True,
    })
    smtp = MagicMock()
    monkeypatch.setattr(email.smtplib, "SMTP", smtp)
    draft = {"recipients": ["nobody@example.invalid"], "subject": "Subject", "body": "Body",
             "attachments": [{"path": str(tmp_path / "missing.txt")}]}
    with pytest.raises(FileNotFoundError):
        email.send_email_with_confirmation(draft, confirmed=True)
    smtp.assert_not_called()
    draft["attachments"] = []
    server = smtp.return_value
    server.send_message.side_effect = RuntimeError("fixture failure")
    with pytest.raises(RuntimeError):
        email.send_email_with_confirmation(draft, confirmed=True)
    assert server.quit.called or server.close.called
