# Specialist Tools Integration Implementation Plan

**Goal:** Implement Phase 3, Step 4 — Specialist Tools Integration (CV-matched career research, local media processing, and document operations) with robust backend engines, API endpoints, enhanced frontend views, and comprehensive verification tests.

---

## Proposed Work Breakdown

### Task 1: Backend Specialist Engines (`backend/adix/specialists/`)
- Create `backend/adix/specialists/__init__.py`.
- Create `backend/adix/specialists/career.py`:
  - `CareerSpecialist` class:
    - Pre-defined list of verified tech roles from official company career pages (e.g. Frontend Engineer, Full-Stack Python/TypeScript, Mobile Flutter/iOS, ML/AI Systems Engineer).
    - `extract_skills(text: str) -> list[str]`: scans text for key technical keywords and frameworks.
    - `match_cv(cv_text: str, filter_keyword: str = "") -> list[dict]`: calculates match score, lists matched skills, gap skills, fit rationale, and company link.
- Create `backend/adix/specialists/media.py`:
  - `MediaSpecialist` class:
    - `preflight() -> dict`: checks for `ffmpeg` and `ffprobe` on PATH.
    - `probe_media(file_path: Path) -> dict`: runs `ffprobe` to extract duration, streams, codec, resolution.
    - `transform(input_path: Path, output_path: Path, op: str, params: dict) -> dict`: handles `trim`, `extract_audio`, `convert`.
- Create `backend/adix/specialists/documents.py`:
  - `DocumentSpecialist` class:
    - `summarize(text: str) -> dict`: produces `executive_summary`, `key_takeaways`, `action_items`.
    - `draft_email(intent: str, recipient: str, tone: str, context: str) -> dict`: produces `to`, `subject`, `body`.
    - `research_brief(topic: str, notes: str) -> dict`: produces `title`, `key_findings`, `sources`, `next_steps`.
- Write unit tests:
  - `backend/tests/test_career_specialist.py`
  - `backend/tests/test_media_specialist.py`
  - `backend/tests/test_document_specialist.py`
- Run pytest and ruff check.

---

### Task 2: Backend Specialist API (`backend/adix/app.py`)
- Add endpoints:
  - Career:
    - `POST /api/career/match`: body `{ "cv_text": str, "filter": str }` -> returns match results.
    - `GET /api/career/roles`: returns curated available opportunities.
  - Media:
    - `GET /api/media/status`: returns `{ ready: bool, tools: dict }`.
    - `POST /api/media/probe`: body `{ "file_path": str }` -> returns probe metadata.
    - `POST /api/media/transform`: body `{ "input_path": str, "output_path": str, "operation": str, "params": dict }`.
  - Documents:
    - `POST /api/documents/summarize`: body `{ "text": str }` -> returns summary.
    - `POST /api/documents/draft-email`: body `{ "intent": str, "recipient": str, "tone": str, "context": str }`.
    - `POST /api/documents/research-brief`: body `{ "topic": str, "notes": str }`.
- Write API integration tests in `backend/tests/test_specialist_api.py`.
- Run pytest and ruff check.

---

### Task 3: Frontend API & Types (`frontend/src/`)
- In `frontend/src/types.ts`:
  - Add types: `CareerMatch`, `CareerMatchResponse`, `MediaStatus`, `MediaProbeResult`, `DocumentSummary`, `EmailDraft`, `ResearchBrief`.
- In `frontend/src/api.ts`:
  - Add API client methods: `matchCareer()`, `getCareerRoles()`, `getMediaStatus()`, `probeMedia()`, `transformMedia()`, `summarizeDocument()`, `draftEmail()`, `generateResearchBrief()`.

---

### Task 4: Frontend View Enhancements (`frontend/src/views/LocalFiles.tsx`, `frontend/src/styles.css`)
- Upgrade `Career` component:
  - Add "Analyze & Match CV" button when CV is loaded.
  - Display matched role cards with score pill (`92% MATCH`), matched skill chips (cyan), gap skill chips (amber), fit rationale, and career link.
  - Role filter input.
- Upgrade `Documents` component:
  - Tab 1: Document preview + "Generate Summary & Action Items" button, rendering structured cards in evidence panel.
  - Tab 2: Email drafts: form with intent, recipient, tone selector (Professional, Casual, Urgent), "Generate Draft" button, preview card with Copy button.
  - Tab 3: Research: topic and notes input, "Create Research Brief" button, structured preview with key findings and next steps.
- Upgrade `Media` component:
  - Tool readiness indicator (FFmpeg status).
  - Transform toolbar (Trim, Audio Extract, Transcode) with input fields.
  - Transform action button and result card in evidence panel.
- Update `frontend/src/styles.css` with sleek dark glassmorphism styling for match cards, chips, email cards, and media toolbars.

---

### Task 5: Testing, Verification & Continuous Documentation
- Update `frontend/tests/LocalFiles.test.tsx` with comprehensive tests for career matching, document summarization, email drafting, and media controls.
- Run complete test suite:
  - `npm.cmd --prefix frontend test -- --run`
  - `npm.cmd --prefix frontend run build`
  - `.venv/Scripts/python.exe -m pytest backend/tests -q`
  - `.venv/Scripts/python.exe -m ruff check backend`
- Update `Documatiation.md` to v0.20.
- Update `docs/IMPLEMENTATION-STATUS.md` and `docs/PROJECT-HANDOFF.md`.
