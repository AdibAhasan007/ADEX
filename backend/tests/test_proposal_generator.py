"""Tests for ADEX Autonomous B2B Lead Hunting & Proposal Generation Engine."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.owner.proposal_generator import (
    evaluate_job_match,
    generate_deterministic_proposal,
    generate_proposal,
)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False)) as value:
        yield value


def auth(client):
    return {"X-Adix-Token": client.get("/api/session").json()["token"]}


def test_evaluate_job_match_with_default_skills():
    job_desc = (
        "Looking for a Senior Full-Stack Engineer with strong Python, FastAPI, and React experience. "
        "Must be familiar with Docker, Git, and REST APIs."
    )
    result = evaluate_job_match(job_desc)

    assert result["score"] >= 80
    assert "Python" in result["matched_skills"]
    assert "FastAPI" in result["matched_skills"]
    assert "React" in result["matched_skills"]
    assert "High Match" in result["readiness"]


def test_evaluate_job_match_with_custom_cv_text():
    cv_text = "Proficient in Flutter, Dart, Swift, iOS, and Android development."
    job_desc = "Need a Mobile Engineer specializing in Flutter and iOS apps."

    result = evaluate_job_match(job_desc, cv_text=cv_text)

    assert "Flutter" in result["matched_skills"]
    assert "iOS" in result["matched_skills"]
    assert result["score"] >= 60


def test_generate_deterministic_proposal_english():
    job_title = "Enterprise SaaS AI Dashboard"
    job_desc = "Build a high-throughput dashboard using React, TypeScript, and FastAPI with Docker."

    proposal = generate_deterministic_proposal(
        job_title=job_title,
        job_description=job_desc,
        company_name="Acme Corp",
        client_budget="$4,000",
        target_timeline="2 Weeks",
        language="en",
    )

    assert proposal["company_name"] == "Acme Corp"
    assert proposal["job_title"] == job_title
    assert proposal["estimated_quote"] == "$4,000"
    assert proposal["estimated_timeline"] == "2 Weeks"
    assert "Executive Project Proposal: Enterprise SaaS AI Dashboard" in proposal["proposal_markdown"]
    assert "Milestone 1" in proposal["proposal_markdown"]
    assert "Milestone 2" in proposal["proposal_markdown"]
    assert "Milestone 3" in proposal["proposal_markdown"]
    assert "Adib Ahasan Chowdhury" in proposal["proposal_markdown"]


def test_generate_deterministic_proposal_bengali():
    job_title = "ই-কমার্স প্ল্যাটফর্ম এপিআই"
    job_desc = "FastAPI এবং React দিয়ে উচ্চ ক্ষমতার ব্যাকএন্ড ও অ্যাডমিন ড্যাশবোর্ড তৈরি।"

    proposal = generate_deterministic_proposal(
        job_title=job_title,
        job_description=job_desc,
        company_name="ঢাকা টেক সলিউশন্স",
        client_budget="$2,000",
        target_timeline="১০ দিন",
        language="bn",
    )

    assert proposal["language"] == "bn"
    assert "এক্সিকিউটিভ প্রপোজাল" in proposal["proposal_markdown"]
    assert "মাইলস্টোন ১" in proposal["proposal_markdown"]
    assert "মাইলস্টোন ২" in proposal["proposal_markdown"]
    assert "মাইলস্টোন ৩" in proposal["proposal_markdown"]
    assert "Adib Ahasan Chowdhury" in proposal["proposal_markdown"]


@pytest.mark.anyio
async def test_generate_proposal_offline_fallback():
    proposal = await generate_proposal(
        job_title="Custom RAG Chatbot",
        job_description="Need a Python LLM specialist with Docker experience.",
        router=None,
    )
    assert proposal["generated_by"] == "deterministic_executive_engine"
    assert len(proposal["proposal_markdown"]) > 200


@pytest.mark.anyio
async def test_generate_proposal_with_mock_router():
    router = MagicMock()
    mock_resp = MagicMock()
    mock_resp.text = (
        "# AI Tailored Proposal\n\n"
        "Executive Pitch crafted by Google Gemini Cloud Router for enterprise clients."
    )
    mock_resp.content = None
    router.generate = AsyncMock(return_value=mock_resp)

    proposal = await generate_proposal(
        job_title="Cloud Microservices Migration",
        job_description="Migrate legacy monolith to FastAPI and Docker.",
        router=router,
    )
    assert proposal["generated_by"] == "gemini_cloud_router"
    assert "AI Tailored Proposal" in proposal["proposal_markdown"]


@pytest.mark.anyio
async def test_generate_proposal_router_failure_falls_back():
    router = MagicMock()
    router.generate = AsyncMock(side_effect=RuntimeError("API quota exceeded or network disconnect"))

    proposal = await generate_proposal(
        job_title="Security Audit Script",
        job_description="Audit Python dependencies and secrets.",
        router=router,
    )
    assert proposal["generated_by"] == "deterministic_executive_engine"
    assert "Executive Project Proposal" in proposal["proposal_markdown"]


def test_api_job_lead_analyze_endpoint(client):
    payload = {
        "lead_text": "We need a Full-Stack developer who knows React, TypeScript, and FastAPI.",
        "source_url": "https://upwork.com/jobs/~123",
    }
    response = client.post("/api/career/job-lead/analyze", json=payload, headers=auth(client))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    analysis = data["analysis"]
    assert analysis["score"] >= 75
    assert "React" in analysis["matched_skills"]


def test_api_career_proposal_generate_endpoint(client):
    payload = {
        "job_title": "Automated Web Scraper and API",
        "job_description": "Build an automated scraper in Python with a FastAPI interface and Docker deployment.",
        "company_name": "Nexus Dynamics",
        "client_budget": "$3,000",
        "target_timeline": "10 Days",
        "language": "en",
        "tone": "executive",
    }
    response = client.post("/api/career/proposal/generate", json=payload, headers=auth(client))
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    proposal = data["proposal"]
    assert proposal["company_name"] == "Nexus Dynamics"
    assert proposal["match_score"] >= 80
    assert len(proposal["proposal_markdown"]) > 200
