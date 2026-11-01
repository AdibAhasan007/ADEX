# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
"""Tests for system metrics telemetry, email dispatcher, and wake word expansion."""

from fastapi.testclient import TestClient

from adix.app import create_app
from adix.diagnostics import get_realtime_metrics
from adix.specialists.email import EmailDispatcher
from adix.speech.wakeword import WakeWordDetector



def test_realtime_metrics_structure():
    metrics = get_realtime_metrics()
    assert "timestamp" in metrics
    assert "cpu" in metrics
    assert "percent" in metrics["cpu"]
    assert "cores" in metrics["cpu"]
    assert metrics["cpu"]["cores"] >= 1
    assert "ram" in metrics
    assert "used_gb" in metrics["ram"]
    assert "total_gb" in metrics["ram"]
    assert "percent" in metrics["ram"]
    assert metrics["process_count"] > 0


def test_email_dispatcher_mailto():
    url = EmailDispatcher.generate_mailto_url(
        to="adib@example.com",
        subject="Project Update",
        body="Hello Adib, the build is ready.",
    )
    assert url.startswith("mailto:adib@example.com?")
    assert "subject=Project%20Update" in url or "subject=Project+Update" in url
    assert "body=Hello" in url


def test_email_dispatcher_gmail_url():
    url = EmailDispatcher.generate_gmail_url(
        to="adib@example.com",
        subject="Project Update",
        body="Hello Adib, the build is ready.",
    )
    assert url.startswith("https://mail.google.com/mail/?view=cm&fs=1&tf=1&")
    assert "to=adib%40example.com" in url
    assert "su=Project%20Update" in url or "su=Project+Update" in url
    assert "body=Hello" in url


def test_email_dispatcher_smtp_validation():
    # Invalid email address
    res = EmailDispatcher.send_smtp(
        to="invalid-email",
        subject="Test",
        body="Body",
    )
    assert not res["success"]
    assert "Invalid recipient" in res["error"]

    # Missing SMTP host credentials
    res2 = EmailDispatcher.send_smtp(
        to="test@example.com",
        subject="Test",
        body="Body",
    )
    assert not res2["success"]
    assert "not configured" in res2["error"]
    assert res2.get("recommended_action") == "launch_system_mail"


def test_wakeword_expanded_variants():
    detector = WakeWordDetector()

    # English variants
    assert detector.detect_phrase("hey adix")["detected"]
    assert detector.detect_phrase("hello adix")["detected"]
    assert detector.detect_phrase("ok adix")["detected"]
    assert detector.detect_phrase("hi adix")["detected"]
    assert detector.detect_phrase("hey adix assistant")["detected"]

    # Bengali variants
    assert detector.detect_phrase("এই এডিক্স")["detected"]
    assert detector.detect_phrase("এডিক্স কেমন আছো")["detected"]
    assert detector.detect_phrase("হ্যালো এডিক্স")["detected"]
    assert detector.detect_phrase("শুনুন এডিক্স")["detected"]
    assert detector.detect_phrase("এডিএক্স")["detected"]
    assert detector.detect_phrase("এডিকস")["detected"]
    assert detector.detect_phrase("এই এডিকস")["detected"]

    # Negative non-triggers
    assert not detector.detect_phrase("Hey Siri")["detected"]
    assert not detector.detect_phrase("OK Google")["detected"]
    assert not detector.detect_phrase("Alexa what is the weather")["detected"]


def test_system_metrics_and_email_api():
    app = create_app(allow_test_bypass=True)
    with TestClient(app) as client:
        # 1. System metrics
        res = client.get("/api/system/metrics")
        assert res.status_code == 200
        data = res.json()
        assert "cpu" in data
        assert "ram" in data
        assert data["cpu"]["cores"] >= 1

        # 2. Email dispatch (mailto method)
        token = client.get("/api/session").json()["token"]
        res_mail = client.post(
            "/api/documents/email/dispatch",
            headers={"X-Adix-Token": token},
            json={
                "to": "test@example.com",
                "subject": "Greetings",
                "body": "Here are the project files.",
                "method": "mailto",
            },
        )
        assert res_mail.status_code == 200
        mail_data = res_mail.json()
        assert mail_data["method"] == "mailto"
        assert "mailto_url" in mail_data
        assert mail_data["to"] == "test@example.com"

        res_gmail = client.post(
            "/api/documents/email/dispatch",
            headers={"X-Adix-Token": token},
            json={
                "to": "test@example.com",
                "subject": "Greetings",
                "body": "Here are the project files.",
                "method": "gmail_web",
            },
        )
        assert res_gmail.status_code == 200
        gmail_data = res_gmail.json()
        assert gmail_data["method"] == "gmail_web"
        assert gmail_data["gmail_url"].startswith("https://mail.google.com/mail/")
