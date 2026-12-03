# Service/diagnostic wiring fixtures explicitly bypass the production command lock.
# Production default-deny acceptance is covered by test_command_lock.py.
"""Tests for integrated repository capabilities:
1. BrowserAgent & live career crawler (browser-use / playwright)
2. HybridAIProvider (freellmapi / cloud free-tier routing)
3. DiagramDesigner (cathrynlavery/diagram-design SVG generator)
4. SecurityAuditor (adix-security-guard / defensive cybersecurity audit)
"""

import asyncio
from unittest.mock import AsyncMock, patch
from starlette.testclient import TestClient

from backend.adix.app import create_app
from backend.adix.specialists.browser_agent import BrowserAgent
from backend.adix.specialists.career import CareerSpecialist
from backend.adix.ai.hybrid import HybridAIProvider
from backend.adix.builders.diagram import DiagramDesigner
from backend.adix.desktop.security import SecurityAuditor


def test_browser_agent_url_safety():
    """Verify BrowserAgent blocks SSRF, local network targets, and malformed URLs."""
    assert BrowserAgent.is_safe_url("https://example.com/careers") is True
    assert BrowserAgent.is_safe_url("http://github.com/jobs") is True
    # Block internal and dangerous endpoints
    assert BrowserAgent.is_safe_url("http://localhost:8000") is False
    assert BrowserAgent.is_safe_url("http://127.0.0.1:8765") is False
    assert BrowserAgent.is_safe_url("http://192.168.1.1/admin") is False
    assert BrowserAgent.is_safe_url("ftp://example.com") is False
    assert BrowserAgent.is_safe_url("javascript:alert(1)") is False
    assert BrowserAgent.is_safe_url("") is False


def test_career_specialist_live_crawl():
    """Test CareerSpecialist.crawl_and_match_live_url with mocked page content."""
    async def run_test():
        mock_page = {
            "success": True,
            "url": "https://careers.example.com/staff-python-engineer",
            "title": "Staff Python & Cloud Architect",
            "text_snippet": "We are seeking a senior engineer with deep Python, FastAPI, Docker, and PostgreSQL experience.",
            "character_count": 105,
        }

        with patch.object(BrowserAgent, "extract_page_content", new_callable=AsyncMock) as mock_extract:
            mock_extract.return_value = mock_page
            cv_text = "Experienced software engineer specializing in Python, FastAPI, Docker, and Linux."
            result = await CareerSpecialist.crawl_and_match_live_url("https://careers.example.com/staff-python-engineer", cv_text)

            assert result["success"] is True
            assert result["company"] == "Careers"
            assert "Python" in result["detected_skills"]
            assert "FastAPI" in result["detected_skills"]
            assert result["match"] is not None
            assert result["match"]["score"] > 50

    asyncio.run(run_test())


def test_hybrid_ai_provider():
    """Test HybridAIProvider configuration, connectivity check, and local fallback."""
    async def run_test():
        provider = HybridAIProvider(enabled=False)
        data = provider.to_dict()
        assert data["enabled"] is False
        assert "llama-3.3-70b-versatile" in data["model_name"]

        conn = await provider.check_connectivity()
        assert conn["active"] is False
        assert conn["reachable"] is False

        # Test fallback to local handler
        async def mock_local_gen(msgs):
            return {"response": "Local response", "source": "local_ollama"}

        res = await provider.generate([{"role": "user", "content": "hi"}], mock_local_gen)
        assert res["response"] == "Local response"
        assert res["source"] == "local_ollama"

    asyncio.run(run_test())


def test_diagram_designer_svg():
    """Test DiagramDesigner generates valid, well-formed dark-mode SVG markup."""
    components = [
        {"id": "c1", "name": "Desktop UI", "type": "Frontend", "desc": "React & TypeScript"},
        {"id": "c2", "name": "Core Brain", "type": "FastAPI", "desc": "Python async backend"},
        {"id": "c3", "name": "Local Neural Engine", "type": "Ollama", "desc": "RTX 4060 GPU inference"},
    ]
    connections = [
        {"from": "c1", "to": "c2", "label": "WebSocket"},
        {"from": "c2", "to": "c3", "label": "IPC"},
    ]

    svg = DiagramDesigner.generate_architecture_svg(
        title="ADIX Core Runtime Architecture",
        components=components,
        connections=connections,
        theme="dark",
    )

    assert "<svg" in svg
    assert "</svg>" in svg
    assert "ADIX Core Runtime Architecture" in svg
    assert "Desktop UI" in svg
    assert "Core Brain" in svg
    assert "Local Neural Engine" in svg
    assert 'marker-end="url(#arrow)"' in svg


def test_security_auditor():
    """Test SecurityAuditor catches hardcoded secrets, injection patterns, and clean code."""
    # Test insecure code with hardcoded credentials and SQL injection
    insecure_code = """
import os
import sqlite3

AWS_KEY = "AKIA1234567890123456"
password = "super_secret_password123!"

def get_user(user_id):
    query = f"SELECT * FROM users WHERE id = {user_id}"
    cursor.execute(query)
"""
    findings = SecurityAuditor.audit_code(insecure_code)
    rule_ids = {f["rule_id"] for f in findings}
    assert "SEC-002" in rule_ids  # AWS key
    assert "SEC-003" in rule_ids  # Hardcoded password
    assert "SEC-004" in rule_ids  # SQL injection

    # Test clean code
    clean_code = """
import os
import sqlite3

def get_user(user_id: int):
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
"""
    clean_findings = SecurityAuditor.audit_code(clean_code)
    assert len(clean_findings) == 0

    # Test listening ports scan
    ports = SecurityAuditor.audit_listening_ports()
    assert isinstance(ports, list)


def test_api_endpoints_for_installed_capabilities(tmp_path):
    """Test FastAPI routes for the newly integrated capabilities."""
    app = create_app(tmp_path / "test.db", manage_runtime=False, allow_test_bypass=True)
    with TestClient(app) as client:
        token = client.get("/api/session").json()["token"]
        headers = {"x-adix-token": token}

        # 1. Diagram generation endpoint
        resp = client.post(
            "/api/builders/diagram",
            json={
                "title": "Pipeline Architecture",
                "components": [{"id": "a", "name": "Mic", "type": "Audio"}],
                "connections": [],
                "theme": "dark",
            },
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "<svg" in data["svg"]

        # 2. Security audit endpoint
        resp = client.post(
            "/api/desktop/security-audit",
            json={
                "code_snippet": "cursor.execute(f'SELECT * FROM t WHERE id = {x}')",
                "audit_ports": True,
                "audit_workspace_secrets": False,
            },
            headers=headers,
        )
        assert resp.status_code == 200
        sec_data = resp.json()
        assert len(sec_data["code_findings"]) >= 1
        assert "open_ports" in sec_data

        # 3. Hybrid AI status & config
        resp = client.get("/api/ai/hybrid", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["config"]["enabled"] is False

        # Configure hybrid
        resp = client.post(
            "/api/ai/hybrid",
            json={"enabled": True, "model_name": "gemini-2.5-flash"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.json()["config"]["enabled"] is True
        assert resp.json()["config"]["model_name"] == "gemini-2.5-flash"
