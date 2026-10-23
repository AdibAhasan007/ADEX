"""Unit tests for CareerSpecialist."""

from backend.adix.specialists.career import CareerSpecialist


def test_extract_skills_from_cv():
    sample_cv = """
    Adib Ahasan Chowdhury
    Full-Stack & Systems Developer
    Skills: Python, TypeScript, React, Next.js, FastAPI, Flutter, Docker, Git, Linux.
    Experience with Machine Learning and PyTorch.
    """
    skills = CareerSpecialist.extract_skills(sample_cv)
    assert "Python" in skills
    assert "TypeScript" in skills
    assert "React" in skills
    assert "FastAPI" in skills
    assert "Flutter" in skills
    assert "Docker" in skills
    assert "PyTorch" in skills
    assert "Machine Learning" in skills


def test_extract_skills_empty_cv():
    assert CareerSpecialist.extract_skills("") == []
    assert CareerSpecialist.extract_skills("   ") == []


def test_match_cv_scoring_and_gaps():
    sample_cv = "Experienced with Python, FastAPI, Docker, and Linux. Built backend APIs."
    results = CareerSpecialist.match_cv(sample_cv)

    assert len(results) > 0
    # OpenAI role requires: Python, PyTorch, LLM, FastAPI, Docker, Linux (4 out of 6 -> ~67%)
    openai_matches = [r for r in results if r["company"] == "OpenAI"]
    assert len(openai_matches) == 1
    openai_match = openai_matches[0]

    assert openai_match["score"] >= 50
    assert "Python" in openai_match["matched_skills"]
    assert "FastAPI" in openai_match["matched_skills"]
    assert "PyTorch" in openai_match["gap_skills"]
    assert "OpenAI" in openai_match["fit_rationale"]


def test_match_cv_with_filter():
    sample_cv = "Skills: TypeScript, React, Next.js, Node.js, Git."
    results = CareerSpecialist.match_cv(sample_cv, filter_keyword="Vercel")
    assert len(results) == 1
    assert results[0]["company"] == "Vercel"
    assert results[0]["score"] >= 80
