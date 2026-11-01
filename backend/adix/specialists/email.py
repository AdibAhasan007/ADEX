"""ADIX Email Specialist & Dispatcher.

Provides browser and mail-client draft URLs plus structured SMTP dispatch
validation.
"""

from __future__ import annotations

import os
import re
import smtplib
import subprocess
import urllib.parse
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any


class EmailDispatcher:
    """Handles drafted email delivery and explicit local draft handoffs."""

    EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    GMAIL_COMPOSE_URL = "https://mail.google.com/mail/?view=cm&fs=1&tf=1"

    @classmethod
    def generate_mailto_url(cls, to: str, subject: str, body: str) -> str:
        """Constructs a RFC-compliant mailto URI with encoded subject and body."""
        clean_to = to.strip()
        params = {}
        if subject.strip():
            params["subject"] = subject.strip()
        if body.strip():
            params["body"] = body.strip()

        query_string = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        if query_string:
            return f"mailto:{clean_to}?{query_string}"
        return f"mailto:{clean_to}"

    @classmethod
    def launch_system_mail(cls, to: str, subject: str, body: str) -> dict[str, Any]:
        """Launches the default Windows email client with pre-filled draft."""
        mailto_url = cls.generate_mailto_url(to, subject, body)
        try:
            if hasattr(os, "startfile"):
                os.startfile(mailto_url)
            else:
                subprocess.Popen(["start", mailto_url], shell=True)
            return {
                "success": True,
                "method": "mailto",
                "to": to,
                "subject": subject,
                "mailto_url": mailto_url,
                "message": "Default Windows mail client opened with pre-filled draft.",
            }
        except Exception as exc:
            return {
                "success": False,
                "method": "mailto",
                "to": to,
                "subject": subject,
                "error": f"Failed to launch email client: {exc}",
                "mailto_url": mailto_url,
            }

    @classmethod
    def generate_gmail_url(cls, to: str, subject: str, body: str) -> str:
        """Build a Gmail compose URL without selecting or transmitting an account."""
        clean_to = to.strip()
        params = {
            "to": clean_to,
            "su": subject.strip(),
            "body": body.strip(),
        }
        query = urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
        return f"{cls.GMAIL_COMPOSE_URL}&{query}"

    @classmethod
    def send_smtp(
        cls,
        to: str,
        subject: str,
        body: str,
        host: str | None = None,
        port: int = 587,
        user: str | None = None,
        password: str | None = None,
        use_tls: bool = True,
    ) -> dict[str, Any]:
        """Dispatches email via direct SMTP with strict TLS encryption."""
        clean_to = to.strip()
        if not clean_to or not cls.EMAIL_REGEX.match(clean_to):
            return {
                "success": False,
                "error": f"Invalid recipient email address: '{clean_to}'",
                "method": "smtp",
            }

        if not host or not user or not password:
            return {
                "success": False,
                "error": "SMTP server, username, or password is not configured. Use 'mailto' method to launch Windows Mail client.",
                "method": "smtp",
                "recommended_action": "launch_system_mail",
            }

        try:
            msg = MIMEMultipart()
            msg["From"] = user
            msg["To"] = clean_to
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain", "utf-8"))

            with smtplib.SMTP(host, port, timeout=10) as server:
                if use_tls:
                    server.starttls()
                server.login(user, password)
                server.send_message(msg)

            return {
                "success": True,
                "method": "smtp",
                "to": clean_to,
                "subject": subject,
                "message": f"Email successfully dispatched to {clean_to}.",
            }
        except Exception as exc:
            return {
                "success": False,
                "method": "smtp",
                "to": clean_to,
                "subject": subject,
                "error": f"SMTP transmission failed: {exc}",
            }
