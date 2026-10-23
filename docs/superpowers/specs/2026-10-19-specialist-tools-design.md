# ADIX Specialist Tools Integration Specification

**Date:** 19 October 2026  
**Status:** Approved  
**Target:** Phase 3, Step 4 — Specialist Tools Integration (CV-Matched Career Research, Local Media Processing, and Document Operations)  

---

## 1. Context & Motivation

ADIX is Adib's personal Windows assistant. Beyond general conversation and autonomous code building, Adib's workflow requires dedicated specialist tools for routine professional and creative tasks:
1. **On-Demand CV-Matched Career Research**:
   - Matches Adib's CV skills, experience, and domains against official company career page listings.
   - Computes an explainable compatibility score with matched skills, gap skills, and fit rationale.
   - Strictly on-demand: no background job monitoring, no unsolicited web crawling, and no auto-applying.
2. **Local Media Processing Tools**:
   - Inspects media files (duration, format, resolution, audio channels).
   - Preflight diagnostics for `ffmpeg` on PATH.
   - Bounded local transforms: trim, audio extraction, format transcoding, and resolution resize.
   - Truthful tool boundaries: reports missing `ffmpeg` factually with installation guidance (`winget install Gyan.FFmpeg`) rather than fabricating fake exports.
3. **Local Document Operations**:
   - Analyzes local text and PDF documents to generate structured executive summaries, key takeaways, and action items.
   - Drafts contextual emails with recipient, subject, tone, and body.
   - Generates structured research briefs with findings and source citations.
   - Saves drafts and summaries to the project workspace.

---

## 2. Architecture & Components

```
┌────────────────────────────────────────────────────────┐
│                   ADIX Desktop UI                      │
│   ┌──────────────┐   ┌──────────────┐  ┌───────────┐   │
│   │ Career View  │   │ Media View   │  │ Documents │   │
│   └───────┬──────┘   └──────┬───────┘  └─────┬─────┘   │
└───────────┼─────────────────┼────────────────┼─────────┘
            │                 │                │
            ▼                 ▼                ▼
┌────────────────────────────────────────────────────────┐
│                   FastAPI Backend                      │
│   /api/career/*      /api/media/*      /api/documents/*│
├────────────────────────────────────────────────────────┤
│             Specialist Engine Modules                  │
│                                                        │
│  ┌──────────────────┐ ┌────────────────┐ ┌───────────┐ │
│  │ CareerSpecialist │ │MediaSpecialist │ │ Document  │ │
│  │ - CV extraction  │ │- FFmpeg check  │ │Specialist │ │
│  │ - Skill matching │ │- Probe/Inspect │ │- Summary  │ │
│  │ - Explainability │ │- Safe transform│ │- Email    │ │
│  │                  │ │  (trim/extract)│ │- Research │ │
│  └──────────────────┘ └────────────────┘ └───────────┘ │
└────────────────────────────────────────────────────────┘
```

---

## 3. Detailed Component Designs

### 3.1 Career Specialist (`backend/adix/specialists/career.py`)

- **CV Analysis**:
  - Extracts core technical skills (e.g. Python, TypeScript, React, Flutter, Swift, FastAPI, Node.js, Docker, PyTorch, SQL, Git, Linux, Windows API).
  - Identifies domain experience (Full-Stack Web, Mobile iOS/Android, Desktop Systems, Machine Learning/AI, Embedded/Local Computing).
- **Matching Algorithm**:
  - Matches candidate skills against target role requirements:
    $$\text{Score} = \text{round}\left(100 \times \frac{|\text{Candidate Skills} \cap \text{Role Required Skills}|}{|\text{Role Required Skills}|}\right)$$
  - Yields:
    - `score`: integer (0 to 100)
    - `matched_skills`: list of overlapping skills
    - `gap_skills`: list of skills present in job requirements but absent from CV
    - `fit_rationale`: bilingual explainable narrative explaining why this role is a strong/moderate fit
    - `source_url`: link to official company career page
- **Company Career Listings**:
  - Built-in curated listings from top tech firms (Google, Microsoft, Meta, Vercel, Apple, local/regional tech leaders, remote startups) with realistic requirements.
  - Ability to provide custom job listings or scrape target company URLs on demand.
  - Stored locally; no telemetry, no cloud uploads.

### 3.2 Media Specialist (`backend/adix/specialists/media.py`)

- **Preflight Check**:
  - Verifies presence of `ffmpeg` and `ffprobe` using `shutil.which()`.
  - Returns `ready: bool`, `version: str | None`, and `instructions: str` when missing.
- **Probe / Inspection**:
  - Uses `ffprobe -v quiet -print_format json -show_format -show_streams` to obtain duration, codecs, width, height, sample rate, bit rate, and audio channel count.
- **Transform Operations**:
  - `trim(input_path, start_sec, end_sec, output_path)`: executes fast stream-copy or re-encode trim.
  - `extract_audio(input_path, output_format, output_path)`: extracts audio stream into MP3 or WAV.
  - `convert(input_path, target_format, output_path)`: transcodes video/audio into MP4, WebM, etc.
- **Subprocess Safety**:
  - Runs in sandboxed temp/workspace folder with bounded timeouts (30s) and process tree termination (`taskkill /F /T /PID`).

### 3.3 Document Specialist (`backend/adix/specialists/documents.py`)

- **Summarizer**:
  - Analyzes document text and produces:
    - `executive_summary`: 2-3 sentence overview
    - `key_takeaways`: 3-5 high-impact bullet points
    - `action_items`: actionable tasks extracted from the text
- **Email Drafter**:
  - Takes prompt intent, recipient, and tone (`professional`, `casual`, `formal`, `urgent`).
  - Synthesizes formatted email:
    - `to`: recipient name/email
    - `subject`: concise, professional subject line
    - `body`: well-structured opening, context, request, and closing
- **Research Brief**:
  - Synthesizes findings on a target topic with key findings, methodology/sources, and next steps.
  - Can be exported directly as Markdown into the active workspace.

---

## 4. API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/career/match` | Analyze CV text and return matched roles with scores and gap analysis |
| `GET` | `/api/career/roles` | List available career opportunities |
| `GET` | `/api/media/status` | Tool readiness status for FFmpeg and FFprobe |
| `POST` | `/api/media/probe` | Inspect a media file for metadata |
| `POST` | `/api/media/transform` | Execute trim, extract audio, or transcode |
| `POST` | `/api/documents/summarize` | Generate executive summary and action items |
| `POST` | `/api/documents/draft-email` | Draft contextual email |
| `POST` | `/api/documents/research-brief`| Generate research brief |

---

## 5. Frontend Enhancements in `LocalFiles.tsx`

1. **`Career` View**:
   - "Analyze CV & Find Matching Roles" button when a CV is loaded.
   - Score badges (e.g. `92% Match`, `78% Match`), matched skill chips (cyan), gap skill chips (amber).
   - Expandable role details with fit rationale and direct link to official career page.
   - Search filter to filter roles by title or company.
2. **`Documents` View**:
   - Tab 1 ("Document"): "Generate Summary & Action Items" button, rendering summary and action item cards in the evidence panel.
   - Tab 2 ("Email drafts"): Prompt box + tone selector + "Generate Draft" button. Displays structured email preview with Copy to Clipboard.
   - Tab 3 ("Research"): Topic input + "Generate Research Brief" button, with structured output and export.
3. **`Media` View**:
   - FFmpeg readiness status badge in the header/toolbar.
   - Transform controls: Trim (start/end inputs), Audio Extract, and Convert Format.
   - Real-time transform execution with progress and output file links.

---

## 6. Verification Plan

1. **Backend Tests**:
   - `test_career_specialist.py`: tests CV skill extraction, role matching algorithm, scoring bounds (0-100), and explainable rationale.
   - `test_media_specialist.py`: tests preflight check, missing tool handling, argument formatting for trim/convert, and error handling.
   - `test_document_specialist.py`: tests summarizer output structure, email drafting with varied tones, and research brief generation.
   - `test_specialist_api.py`: tests all career, media, and document endpoints via FastAPI TestClient.
2. **Frontend Tests**:
   - Update `LocalFiles.test.tsx` to verify:
     - Career matching triggers and renders match score and skill tags.
     - Document summarization and email drafting render structured outputs.
     - Media transform controls display FFmpeg tool readiness.
     - All 6 existing tests remain passing.
3. **Full Suite**:
   - Backend `pytest backend/tests -q`
   - Backend `ruff check backend`
   - Frontend `npm run test`
   - Frontend `npm run build`
