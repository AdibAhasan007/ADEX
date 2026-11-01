"""ADIX CEO CV / Resume Parsing Service.

Extracts executive profile, title, bio, and canonical technical skills
from uploaded PDF or text resumes, with cloud AI enrichment and deterministic fallback.
"""

from __future__ import annotations

import json
import re
from typing import Any

from ..specialists.career import CareerSpecialist


def extract_cv_profile_heuristic(cv_text: str) -> dict[str, Any]:
    """Deterministic extraction of name, headline, bio, and skills from resume text."""
    lines = [line.strip() for line in cv_text.splitlines() if line.strip()]
    
    # 1. Full name detection
    full_name = "Adib Ahasan Chowdhury"
    nickname = "Adib"
    
    # Check first few lines for name
    for line in lines[:5]:
        if len(line) < 50 and not any(char in line for char in ["@", "http", "www", "+", "|", "/"]):
            words = line.split()
            if 2 <= len(words) <= 4 and all(w[0].isupper() for w in words if w.isalpha()):
                full_name = line
                nickname = words[0]
                break

    # 2. Extract technical skills using CareerSpecialist dictionary
    skills = CareerSpecialist.extract_skills(cv_text)

    # 3. Detect headline / title
    title_candidates = [
        "Founder & Lead Architect",
        "AI Systems & Full-Stack Engineer",
        "Lead Software Engineer",
        "System Architect",
        "Full-Stack Developer",
        "Machine Learning Engineer",
    ]
    title_or_bio = "ADIX System Owner · Lead Engineer"
    for line in lines[1:8]:
        for candidate in title_candidates:
            if candidate.lower() in line.lower():
                title_or_bio = line
                break

    # 4. Detect summary / bio section
    summary_lines = []
    in_summary = False
    for line in lines:
        lower = line.lower()
        if any(heading in lower for heading in ["summary", "about me", "profile", "professional summary", "executive summary"]):
            in_summary = True
            continue
        if in_summary:
            if any(heading in lower for heading in ["skills", "experience", "education", "projects", "work history"]):
                break
            summary_lines.append(line)
            if len(summary_lines) >= 3:
                break
                
    if summary_lines:
        extracted_summary = " ".join(summary_lines)[:240]
        if len(extracted_summary) > 20:
            title_or_bio = f"{title_or_bio} · {extracted_summary}" if len(title_or_bio) < 50 else extracted_summary

    return {
        "full_name": full_name,
        "nickname": nickname,
        "title_or_bio": title_or_bio[:280],
        "skills": skills,
        "raw_length": len(cv_text),
    }


async def parse_owner_cv(cv_text: str, *, router: Any = None) -> dict[str, Any]:
    """Parse CV with AI model if available, falling back to deterministic extraction."""
    heuristic = extract_cv_profile_heuristic(cv_text)
    
    if router is None:
        return heuristic

    try:
        prompt = (
            "You are an executive HR dossier specialist. Analyze the following resume/CV text "
            "and extract JSON with exactly these keys:\n"
            "- full_name: The person's full legal name\n"
            "- nickname: Calling name or short first name\n"
            "- title_or_bio: Executive title and 1-sentence bio (max 200 characters)\n"
            "- skills: Array of top 10 core technical and engineering skills\n\n"
            f"Resume Text:\n{cv_text[:4000]}\n\n"
            "Respond ONLY with valid JSON, no markdown formatting."
        )
        response = await router.generate(
            messages=[{"role": "user", "content": prompt}],
            task="general_chat",
        )
        raw_text = getattr(response, "text", None) or getattr(response, "content", "") or ""
        content = raw_text.strip()
        if content.startswith("```"):
            content = re.sub(r"^```(?:json)?\s*", "", content)
            content = re.sub(r"\s*```$", "", content)
            
        parsed = json.loads(content)
        if isinstance(parsed, dict) and "full_name" in parsed:
            return {
                "full_name": str(parsed.get("full_name") or heuristic["full_name"])[:80],
                "nickname": str(parsed.get("nickname") or heuristic["nickname"])[:40],
                "title_or_bio": str(parsed.get("title_or_bio") or heuristic["title_or_bio"])[:280],
                "skills": [str(s) for s in parsed.get("skills", heuristic["skills"]) if isinstance(s, str)][:15],
                "raw_length": len(cv_text),
            }
    except Exception:
        pass

    return heuristic

