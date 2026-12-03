import pytest
from unittest.mock import AsyncMock, MagicMock
from adix.owner.cv_parser import extract_cv_profile_heuristic, parse_owner_cv
from adix.schemas import OwnerCvParseRequest


SAMPLE_CV = """
Adib Ahasan Chowdhury
AI Systems Architect & Full-Stack Engineer
Dhaka, Bangladesh | adib@adex.ai | +8801700000000

PROFESSIONAL SUMMARY
Experienced AI systems engineer and founder specializing in autonomous multi-agent swarms,
high-performance FastAPI backends, and React/TypeScript web applications. Proven track record
building production-ready intelligent workflows.

TECHNICAL SKILLS
Languages: Python, TypeScript, JavaScript, SQL
Frameworks & Libraries: FastAPI, React, Next.js, PyTorch
Tools & Platforms: Docker, Git, Linux, REST API
"""


def test_cv_profile_heuristic_extraction():
    parsed = extract_cv_profile_heuristic(SAMPLE_CV)
    assert parsed["full_name"] == "Adib Ahasan Chowdhury"
    assert parsed["nickname"] == "Adib"
    assert "Engineer" in parsed["title_or_bio"] or "Architect" in parsed["title_or_bio"]
    assert "Python" in parsed["skills"]
    assert "FastAPI" in parsed["skills"]
    assert "React" in parsed["skills"]
    assert "Docker" in parsed["skills"]


@pytest.mark.anyio
async def test_parse_owner_cv_without_router():
    parsed = await parse_owner_cv(SAMPLE_CV)
    assert parsed["full_name"] == "Adib Ahasan Chowdhury"
    assert parsed["nickname"] == "Adib"
    assert len(parsed["skills"]) >= 3


@pytest.mark.anyio
async def test_parse_owner_cv_with_mock_router():
    router = MagicMock()
    mock_resp = MagicMock()
    mock_resp.text = '{"full_name": "Adib Ahasan Chowdhury", "nickname": "Adib", "title_or_bio": "Founder & AI Systems Architect", "skills": ["Python", "FastAPI", "React"]}'
    mock_resp.content = None
    router.generate = AsyncMock(return_value=mock_resp)

    parsed = await parse_owner_cv(SAMPLE_CV, router=router)
    assert parsed["full_name"] == "Adib Ahasan Chowdhury"
    assert parsed["nickname"] == "Adib"
    assert parsed["title_or_bio"] == "Founder & AI Systems Architect"
    assert "Python" in parsed["skills"]


def test_owner_cv_parse_schema():
    req = OwnerCvParseRequest(cv_text=SAMPLE_CV, filename="adib_cv.pdf")
    assert req.cv_text == SAMPLE_CV
    assert req.filename == "adib_cv.pdf"
