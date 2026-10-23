"""ADIX Career Specialist

Extracts skills from candidate CVs, evaluates compatibility against official
company career page roles, and provides explainable match rationale and gap analysis.
"""

from __future__ import annotations

import re
from typing import Any

# Standardized technical skills dictionary for matching
CANONICAL_SKILLS: dict[str, str] = {
    "python": "Python",
    "typescript": "TypeScript",
    "javascript": "JavaScript",
    "react": "React",
    "next.js": "Next.js",
    "nextjs": "Next.js",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "fastapi": "FastAPI",
    "flutter": "Flutter",
    "dart": "Dart",
    "swift": "Swift",
    "ios": "iOS",
    "android": "Android",
    "kotlin": "Kotlin",
    "c++": "C++",
    "rust": "Rust",
    "go": "Go",
    "golang": "Go",
    "sql": "SQL",
    "postgresql": "PostgreSQL",
    "sqlite": "SQLite",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "linux": "Linux",
    "git": "Git",
    "pytorch": "PyTorch",
    "tensorflow": "TensorFlow",
    "machine learning": "Machine Learning",
    "deep learning": "Deep Learning",
    "llm": "LLM",
    "whisper": "Whisper",
    "rest api": "REST API",
    "graphql": "GraphQL",
    "websockets": "WebSockets",
    "html5": "HTML5",
    "css3": "CSS3",
    "tailwind": "TailwindCSS",
    "ci/cd": "CI/CD",
}

CURATED_ROLES: list[dict[str, Any]] = [
    {
        "id": "vercel-fullstack",
        "title": "Senior Full-Stack Engineer",
        "company": "Vercel",
        "location": "Remote",
        "career_url": "https://vercel.com/careers",
        "required_skills": ["TypeScript", "React", "Next.js", "Node.js", "REST API", "Git"],
        "description": "Build high-performance web infrastructure, frontend application toolchains, and modern developer experiences.",
    },
    {
        "id": "openai-ai-systems",
        "title": "AI Systems & Applied ML Engineer",
        "company": "OpenAI",
        "location": "San Francisco, CA / Remote",
        "career_url": "https://openai.com/careers",
        "required_skills": ["Python", "PyTorch", "LLM", "FastAPI", "Docker", "Linux"],
        "description": "Design local and distributed inference pipelines, multi-modal model serving, and high-reliability systems.",
    },
    {
        "id": "spotify-mobile",
        "title": "Mobile Software Engineer (Flutter/iOS)",
        "company": "Spotify",
        "location": "Stockholm / Remote",
        "career_url": "https://www.lifeatspotify.com/jobs",
        "required_skills": ["Flutter", "Dart", "Swift", "iOS", "Android", "Git"],
        "description": "Engineer cross-platform audio and creator tools delivering responsive experiences across millions of devices.",
    },
    {
        "id": "microsoft-desktop-systems",
        "title": "Systems & Windows Platform Engineer",
        "company": "Microsoft",
        "location": "Redmond, WA / Remote",
        "career_url": "https://careers.microsoft.com",
        "required_skills": ["Python", "C++", "TypeScript", "Git", "CI/CD", "Linux"],
        "description": "Architect native Windows desktop runtimes, sidecar processes, and secure edge execution frameworks.",
    },
    {
        "id": "linear-frontend",
        "title": "Frontend Platform Engineer",
        "company": "Linear",
        "location": "Remote",
        "career_url": "https://linear.app/careers",
        "required_skills": ["TypeScript", "React", "CSS3", "HTML5", "WebSockets", "Git"],
        "description": "Craft lightning-fast, keyboard-driven desktop-grade web applications with pixel-perfect responsive fidelity.",
    },
    {
        "id": "stripe-backend",
        "title": "Backend Infrastructure Engineer",
        "company": "Stripe",
        "location": "Dublin / Remote",
        "career_url": "https://stripe.com/jobs",
        "required_skills": ["Python", "Go", "Docker", "PostgreSQL", "REST API", "Linux"],
        "description": "Design secure, fault-tolerant financial APIs, ledger services, and zero-downtime database architectures.",
    },
    {
        "id": "google-mobile-ai",
        "title": "Software Engineer, Mobile & Edge AI",
        "company": "Google",
        "location": "Mountain View, CA / Remote",
        "career_url": "https://careers.google.com",
        "required_skills": ["Python", "Dart", "Flutter", "Machine Learning", "Android", "Git"],
        "description": "Deploy on-device intelligence and responsive mobile interfaces optimized for local resource boundaries.",
    },
]


class CareerSpecialist:
    """Specialist engine for CV analysis and on-demand career role matching."""

    @classmethod
    def extract_skills(cls, text: str) -> list[str]:
        """Extract recognized technical skills from CV text using canonical terms."""
        if not text or not text.strip():
            return []

        lower_text = text.lower()
        extracted: set[str] = set()

        for raw_term, canonical in CANONICAL_SKILLS.items():
            pattern = r"(?<![a-zA-Z0-9])" + re.escape(raw_term) + r"(?![a-zA-Z0-9])"
            if re.search(pattern, lower_text):
                extracted.add(canonical)

        return sorted(extracted)

    @classmethod
    def match_cv(
        cls,
        cv_text: str,
        filter_keyword: str = "",
        custom_roles: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Calculate match score and explainable gap analysis for CV text against roles."""
        candidate_skills = cls.extract_skills(cv_text)
        candidate_skills_set = set(candidate_skills)

        roles = custom_roles if custom_roles is not None else CURATED_ROLES
        results: list[dict[str, Any]] = []

        query = filter_keyword.strip().lower()

        for role in roles:
            if query:
                role_text = f"{role['title']} {role['company']} {' '.join(role['required_skills'])}".lower()
                if query not in role_text:
                    continue

            required = role.get("required_skills", [])
            if not required:
                score = 0
                matched: list[str] = []
                gaps: list[str] = []
            else:
                matched = [s for s in required if s in candidate_skills_set]
                gaps = [s for s in required if s not in candidate_skills_set]
                score = round(100 * len(matched) / len(required))

            if score >= 75:
                fit_level = "High Match"
                rationale = (
                    f"Strong alignment ({score}%). Your demonstrated experience with "
                    f"{', '.join(matched[:3]) if matched else 'core skills'} matches "
                    f"{role['company']}'s stack requirements."
                )
            elif score >= 50:
                fit_level = "Moderate Match"
                rationale = (
                    f"Good foundational fit ({score}%). You possess {len(matched)} of "
                    f"{len(required)} key requirements ({', '.join(matched)}) for {role['company']}. "
                    f"Strengthening {', '.join(gaps[:2])} will enhance competitiveness."
                )
            else:
                fit_level = "Growth Opportunity"
                rationale = (
                    f"Potential pivot ({score}%). You bring transferable experience, "
                    f"but {role['company']} explicitly seeks depth in {', '.join(gaps[:3])}."
                )

            results.append({
                "id": role.get("id", ""),
                "title": role.get("title", ""),
                "company": role.get("company", ""),
                "location": role.get("location", "Remote"),
                "career_url": role.get("career_url", ""),
                "score": score,
                "fit_level": fit_level,
                "matched_skills": matched,
                "gap_skills": gaps,
                "fit_rationale": rationale,
                "candidate_skills_count": len(candidate_skills),
            })

        # Sort descending by score, then company name
        results.sort(key=lambda r: (-r["score"], r["company"]))
        return results

    @classmethod
    def fetch_live_roles(cls, query: str = "", limit: int = 30) -> list[dict[str, Any]]:
        """Fetch authentic live job vacancies from Arbeitnow open public API."""
        import httpx
        url = "https://www.arbeitnow.com/api/job-board-api"
        try:
            with httpx.Client(timeout=6.0) as client:
                res = client.get(url)
                if res.status_code == 200:
                    data = res.json()
                    jobs = data.get("data", [])
                    live_roles = []
                    for job in jobs[:limit]:
                        desc = job.get("description", "")
                        tags = job.get("tags", [])
                        req_skills = cls.extract_skills(desc + " " + " ".join(tags))
                        if not req_skills:
                            req_skills = ["Software Engineering", "Problem Solving"]
                        clean_desc = re.sub(r"<[^>]+>", " ", desc).strip()
                        clean_desc = " ".join(clean_desc.split())[:280] + "..."
                        live_roles.append({
                            "id": f"live-{job.get('slug', '')[:32]}",
                            "title": job.get("title", "Software Engineer"),
                            "company": job.get("company_name", "Tech Company"),
                            "location": job.get("location", "Remote"),
                            "career_url": job.get("url", "https://www.arbeitnow.com"),
                            "required_skills": req_skills,
                            "description": clean_desc,
                            "source": "Arbeitnow Live API",
                            "remote": bool(job.get("remote", True)),
                        })
                    if live_roles:
                        return live_roles
        except Exception:
            pass
        return []

    @classmethod
    def get_curated_roles(cls) -> list[dict[str, Any]]:
        """Return available live or curated tech roles."""
        live = cls.fetch_live_roles(limit=15)
        if live:
            return live + list(CURATED_ROLES)
        return list(CURATED_ROLES)

    @classmethod
    async def crawl_and_match_live_url(
        cls,
        career_url: str,
        cv_text: str,
    ) -> dict[str, Any]:
        """Crawl a real-time company career page or job listing, extract requirements, and match CV."""
        from .browser_agent import BrowserAgent
        import hashlib
        from urllib.parse import urlparse

        page_result = await BrowserAgent.extract_page_content(career_url)
        if not page_result.get("success"):
            return {
                "success": False,
                "error": page_result.get("error", "Web crawling failed."),
                "url": career_url,
                "match": None,
            }

        text_snippet = page_result.get("text_snippet", "")
        extracted_skills = cls.extract_skills(text_snippet)
        if not extracted_skills:
            # Fallback to key canonical tech skills if none explicitly matched
            extracted_skills = ["Software Engineering", "Problem Solving"]

        domain = urlparse(career_url).hostname or "Company"
        if domain.startswith("www."):
            domain = domain[4:]
        company_name = domain.split(".")[0].capitalize()

        dynamic_role = {
            "id": f"crawl-{hashlib.sha256(career_url.encode()).hexdigest()[:8]}",
            "title": page_result.get("title", f"Role at {company_name}"),
            "company": company_name,
            "location": "Live Scraped",
            "career_url": career_url,
            "required_skills": extracted_skills,
            "description": text_snippet[:400] + "...",
        }

        matches = cls.match_cv(cv_text=cv_text, custom_roles=[dynamic_role])
        match_obj = matches[0] if matches else None

        return {
            "success": True,
            "url": career_url,
            "title": page_result.get("title", ""),
            "company": company_name,
            "detected_skills": extracted_skills,
            "match": match_obj,
            "character_count": page_result.get("character_count", 0),
        }
