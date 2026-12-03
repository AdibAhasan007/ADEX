"""ADEX Autonomous B2B Lead Hunting & Proposal Generation Engine.

Synthesizes high-converting, tailored client proposals, technical architectures,
and milestone estimates by matching client RFPs/job postings against CEO Adib's
verified CV dossier. Cloud-first with deterministic offline executive fallbacks.
"""

from __future__ import annotations

from typing import Any, Literal

from ..specialists.career import CareerSpecialist

DEFAULT_CEO_SKILLS: list[str] = [
    "Python",
    "TypeScript",
    "React",
    "FastAPI",
    "Docker",
    "Machine Learning",
    "LLM",
    "REST API",
    "Git",
    "Next.js",
    "SQL",
    "PostgreSQL",
    "Linux",
    "CI/CD",
]

DEFAULT_CEO_NAME = "Adib Ahasan Chowdhury"
DEFAULT_CEO_TITLE = "Founder & Chief Executive Officer, ADEX"


def evaluate_job_match(
    job_description: str,
    cv_text: str | None = None,
) -> dict[str, Any]:
    """Analyze a job or project description against the CEO's profile."""
    required_skills = CareerSpecialist.extract_skills(job_description)
    if not required_skills:
        # Default baseline if no canonical skills found in text
        required_skills = ["Software Engineering", "System Architecture", "Problem Solving"]

    if cv_text and cv_text.strip():
        candidate_skills = CareerSpecialist.extract_skills(cv_text)
        if not candidate_skills:
            candidate_skills = list(DEFAULT_CEO_SKILLS)
    else:
        candidate_skills = list(DEFAULT_CEO_SKILLS)

    candidate_set = set(candidate_skills)
    matched = [s for s in required_skills if s in candidate_set]
    gaps = [s for s in required_skills if s not in candidate_set]

    score = round(100 * len(matched) / len(required_skills)) if required_skills else 80

    if score >= 75:
        readiness = "High Match (Prime Opportunity)"
        rationale = (
            f"Strong strategic fit ({score}%). Your verified proficiency in "
            f"{', '.join(matched[:4]) if matched else 'core modern architecture'} directly matches the client's stack."
        )
    elif score >= 50:
        readiness = "Competitive Match"
        rationale = (
            f"Solid technical alignment ({score}%). You possess {len(matched)} of {len(required_skills)} requirements "
            f"({', '.join(matched)}). Highlight cross-domain engineering strength."
        )
    else:
        readiness = "Growth / Transferable Opportunity"
        rationale = (
            f"Pivot potential ({score}%). Transferable architecture skills apply; "
            f"emphasize agile execution for {', '.join(gaps[:3])}."
        )

    return {
        "score": score,
        "readiness": readiness,
        "matched_skills": matched,
        "gap_skills": gaps,
        "required_skills": required_skills,
        "candidate_skills": candidate_skills,
        "fit_rationale": rationale,
    }


def generate_deterministic_proposal(
    job_title: str,
    job_description: str,
    company_name: str | None = None,
    client_budget: str | None = None,
    target_timeline: str | None = None,
    cv_text: str | None = None,
    language: Literal["en", "bn", "auto"] = "en",
) -> dict[str, Any]:
    """Generate a clean, high-converting executive proposal without external AI."""
    match_eval = evaluate_job_match(job_description, cv_text)
    matched_skills = match_eval["matched_skills"]
    matched_str = ", ".join(matched_skills[:5]) if matched_skills else "Python, TypeScript, FastAPI, React"

    client = company_name.strip() if company_name and company_name.strip() else "Valued Client"
    budget = client_budget.strip() if client_budget and client_budget.strip() else "$2,500 – $4,500"
    timeline = target_timeline.strip() if target_timeline and target_timeline.strip() else "2 – 3 Weeks"

    if language == "bn":
        proposal_md = f"""# এক্সিকিউটিভ প্রপোজাল: {job_title}
**প্রস্তুতকারক:** {DEFAULT_CEO_NAME} ({DEFAULT_CEO_TITLE})
**ক্লায়েন্ট:** {client}
**আনুমানিক সময়সীমা:** {timeline}
**প্রস্তাবিত বাজেট:** {budget}

---

### ১. এক্সিকিউটিভ সারসংক্ষেপ ও সমস্যা অনুধাবন
আমরা আপনার `{job_title}`-এর রিকোয়ারমেন্ট গভীরভাবে বিশ্লেষণ করেছি। আপনার প্রধান লক্ষ্য হলো দ্রুত, স্কেলেবল এবং অত্যন্ত নির্ভরযোগ্য ডিজিটাল আর্কিটেকচার বাস্তবায়ন করা। ADEX-এর এজাইল ও টেস্ট-ড্রিভেন অ্যাপ্রোচ দিয়ে আমরা নির্ধারিত সময়ের মধ্যেই ত্রুটিমুক্ত ডেলিভারি নিশ্চিত করব।

### ২. প্রস্তাবিত টেকনিক্যাল আর্কিটেকচার ও টেক-স্ট্যাক
আপনার প্রজেক্টের সর্বোচ্চ পারফরম্যান্স নিশ্চিত করতে আমরা নিচের স্ট্যাক ব্যবহার করব:
- **কোর আর্কিটেকচার:** {matched_str}
- **কোয়ালিটি ও সিকিউরিটি:** automated unit & integration testing, zero-trust credential encapsulation.
- **ডকুমেন্টেশন ও হ্যান্ডঅফ:** ক্লিন API ডকস এবং স্টেজিং প্রিভিউ।

### ৩. পর্যায়ক্রমিক বাস্তবায়ন পরিকল্পনা (Milestones)
1. **মাইলস্টোন ১ (প্রথম সপ্তাহ) — আর্কিটেকচার ব্লুপ্রিন্ট ও কোর প্রোটোটাইপ:**
   - ডেটা মডেল ও হাই-লেভেল আর্কিটেকচার ডিজাইন।
   - কোর API এন্ডপয়েন্ট ও ফ্রন্টএন্ড স্কেলিটন সেটআপ।
2. **মাইলস্টোন ২ (দ্বিতীয় সপ্তাহ) — ফিচার ইমপ্লিমেন্টেশন ও ইন্টিগ্রেশন:**
   - সম্পূর্ণ ফিচার কোডিং এবং থার্ড-পার্টি সার্ভিস ইন্টিগ্রেশন।
   - স্বয়ংক্রিয় টেস্ট স্যুট দিয়ে কোড কভারেজ নিশ্চিতকরণ।
3. **মাইলস্টোন ৩ (তৃতীয় সপ্তাহ) — হার্ডেনিং, অপটিমাইজেশন ও ফাইনাল ডেলিভারি:**
   - এন্ড-টু-এন্ড পারফরম্যান্স ও সিকিউরিটি রিভিউ।
   - লাইভ প্রোডাকশন ডিপ্লয়মেন্ট ও ক্লায়েন্ট সাইন-অফ।

### ৪. কেন ADEX ও {DEFAULT_CEO_NAME}?
- **১০০% টেস্ট-ভেরিফাইড ডেলিভারি:** প্রতিটি ফিচারের সাথে স্বয়ংক্রিয় রিগ্রেশন টেস্ট প্রদান করা হয়।
- **স্বচ্ছ কমিউনিকেশন:** প্রতিদিনের প্রগ্রেস আপডেট এবং ইন্টারেক্টিভ স্টেজিং ইউআরএল।
- **জিরো টেকনিক্যাল ডেব্ট:** আধুনিক ক্লিন-কোড ও মডুলার আর্কিটেকচার।

---
*আপনার সুবিধাজনক সময়ে একটি ১০ মিনিটের ডিসকভারি কলের মাধ্যমে প্রজেক্টটি চূড়ান্ত করার জন্য আমন্ত্রণ জানাচ্ছি।*
"""
    else:
        proposal_md = f"""# Executive Project Proposal: {job_title}
**Prepared For:** {client}
**Prepared By:** {DEFAULT_CEO_NAME} · {DEFAULT_CEO_TITLE}
**Estimated Delivery:** {timeline}
**Commercial Framework:** {budget}

---

### 1. Executive Summary & Problem Understanding
We thoroughly reviewed your requirements for **{job_title}**. Delivering this scope effectively demands modern architecture, high performance, and uncompromising quality assurance. As Founder & CEO of ADEX, I specialize in architecting production-grade software engines that scale seamlessly while remaining maintainable and secure.

### 2. Tailored Technical Architecture & Stack
Based on your specifications, we propose an agile, cloud-hardened tech stack aligned with proven engineering standards:
* **Core Technology Matrix:** {matched_str}
* **Testing & Quality Assurance:** Comprehensive automated unit and integration suites (100% green verification baseline).
* **Security & Reliability:** Zero-trust secret management, strict input validation, and containerized deployment.

### 3. Phased Implementation Roadmap
* **Milestone 1 · Architectural Foundation & Core Engine (Days 1–5):**
  * Finalize schema contracts, API endpoints, and structural repository scaffolding.
  * Establish continuous integration (CI) pipeline with automated linting.
* **Milestone 2 · Feature Assembly & Full Integration (Days 6–12):**
  * Build core business workflows and interactive user interfaces.
  * Execute comprehensive test suites ensuring zero regressions.
* **Milestone 3 · Security Hardening, Verification & Final Handover (Days 13–18):**
  * Production performance profiling and stress testing.
  * Live deployment, documentation handover, and post-launch verification.

### 4. Why ADEX & {DEFAULT_CEO_NAME}?
* **Direct Senior Executive Attention:** You work directly with senior leadership—zero junior pass-through or bloated agency overhead.
* **Test-Driven Velocity:** Every milestone ships with passing test suites and verifiable verification logs.
* **Post-Handover Warranty:** Full operational support during deployment sign-off.

---
*I welcome the opportunity to schedule a focused 15-minute alignment call to review your milestones and initiate work.*
"""

    return {
        "job_title": job_title,
        "company_name": client,
        "match_score": match_eval["score"],
        "readiness": match_eval["readiness"],
        "matched_skills": match_eval["matched_skills"],
        "gap_skills": match_eval["gap_skills"],
        "fit_rationale": match_eval["fit_rationale"],
        "estimated_timeline": timeline,
        "estimated_quote": budget,
        "proposal_markdown": proposal_md.strip(),
        "language": language if language in ("en", "bn") else "en",
        "generated_by": "deterministic_executive_engine",
    }


async def generate_proposal(
    job_title: str,
    job_description: str,
    company_name: str | None = None,
    client_budget: str | None = None,
    target_timeline: str | None = None,
    cv_text: str | None = None,
    language: Literal["en", "bn", "auto"] = "en",
    tone: Literal["executive", "technical", "consultative"] = "executive",
    router: Any = None,
) -> dict[str, Any]:
    """Generate high-converting client proposal with Gemini cloud router or deterministic fallback."""
    deterministic = generate_deterministic_proposal(
        job_title=job_title,
        job_description=job_description,
        company_name=company_name,
        client_budget=client_budget,
        target_timeline=target_timeline,
        cv_text=cv_text,
        language=language,
    )

    if router is None:
        return deterministic

    lang_instruction = "Bengali (বাংলা)" if language == "bn" else "English"
    client = company_name.strip() if company_name and company_name.strip() else "Valued Client"
    matched_skills = deterministic["matched_skills"]

    prompt = (
        f"You are the Lead Executive Proposal Architect for ADEX, representing {DEFAULT_CEO_NAME} ({DEFAULT_CEO_TITLE}).\n"
        f"Draft a winning, high-converting B2B proposal for the following client requirement:\n\n"
        f"Client / Company: {client}\n"
        f"Job / Project Title: {job_title}\n"
        f"Job Details / RFP:\n{job_description[:3000]}\n\n"
        f"Verified Matched Skills: {', '.join(matched_skills)}\n"
        f"Target Timeline: {deterministic['estimated_timeline']}\n"
        f"Budget Frame: {deterministic['estimated_quote']}\n"
        f"Tone: {tone}\n"
        f"Language: {lang_instruction}\n\n"
        "Structure the proposal with these exact sections:\n"
        "1. Executive Summary & Value Proposition\n"
        "2. Proposed Architecture & Tech Stack (Highlighting matched skills)\n"
        "3. Milestone Breakdown (Phased delivery with days/weeks)\n"
        "4. Why Work with CEO Adib & ADEX (Emphasize test-driven quality, senior engineering, no agency bloat)\n"
        "5. Next Steps / Call to Action (Inviting to a 10-15 min discovery call)\n\n"
        "Format cleanly in Markdown with bold headers and bullet points. Do not include meta tags or pleasantries before the title."
    )

    try:
        response = await router.generate(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=2048,
        )
        raw_text = getattr(response, "text", None) or getattr(response, "content", "") or ""
        content = raw_text.strip() if response else ""
        if isinstance(content, str) and len(content) > 50:
            deterministic["proposal_markdown"] = content
            deterministic["generated_by"] = "gemini_cloud_router"
    except Exception:
        # Gracefully preserve deterministic fallback on network or API boundaries
        pass

    return deterministic
