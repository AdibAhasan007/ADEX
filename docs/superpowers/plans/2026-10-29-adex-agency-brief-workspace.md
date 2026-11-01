# Agency brief workspace Implementation Plan

> **For agentic workers:** Use executing-plans with non-overlapping bounded workers; retain this dirty checkout, with no reset/stage/commit/push.

**Goal:** Add the first R3 document workflow: supplied brief → versioned scope/criteria → exact-version document review → local proposal draft export.

**Architecture:** Add bounded append-only agency document tables in the existing selected SQLite database through a separate repository (never construct Store again). Mount exact protected document routes and a separate lazy Client briefs panel in Projects. No task creation, provider call, workspace artifact generation or external action is admitted by this unit.

**Tech stack:** Existing Python/FastAPI/Pydantic/SQLite and React/TypeScript. No dependencies, new project or framework.

**Spec:** Approved enterprise guide R3, ADEX-DECISIONS D01/D05/D07/D08/D09/D11/D14/D15, current handoff. User/AGENTS explicitly delegate routine design/build decisions; this is the smallest document unit before verified execution and is not full R3 acceptance.

## Constraints and public contracts

- Typed brief is document data, not speaker identity, TaskSpec provenance or AgentAuthority. `scope_reviewed` means only document review. Never create queued tasks or source/workspace outputs on save/review/export.
- `BriefDocument`: exactly `{title,language,client_brief,included_scope,excluded_scope,acceptance_criteria,assumptions}`. Language auto/en/bn; title1..160 plain characters; client_brief1..12000; included_scope and acceptance_criteria each1..12 strings1..240; excluded_scope and assumptions0..12 strings1..240. Trim outer whitespace, preserve internal Unicode/newlines; reject unsupported controls and additional fields. Canonical UTF8 document bytes≤65536.
- Version: `{brief_id,revision,digest,document,created_at,review}`; review null or `{revision,digest,reviewed_at}`. Digest is SHA256 of exact canonical versioned document; server UUIDs/timestamps/revisions. Each edit creates a new append-only revision and clears current review; older versions/reviews remain inspectable.
- List: `{items:[{brief_id,title,language,revision,digest,created_at,reviewed}],next_cursor:number|null}`; limit20 default,1..50; before positive stable head-sequence cursor. Revisions endpoint returns `{items:[{revision,digest,created_at,reviewed}],next_cursor:number|null}` with bounded paging.
- Create `{request_id,document}`; edit `{request_id,expected_revision,document}`; review `{request_id,expected_revision,digest,confirmed:true}`. UUID request IDs are idempotency keys for document operations only, never grants. Same request/same payload replays its result, changed payload or stale revision/digest rejects with safe code. Atomic optimistic updates prevent lost writes; reviews bind the exact current revision. Restart preserves history; no execution replay.
- Exact native-Windows-setup-identity protection for ALL brief content/list/export/review routes, plus existing Origin/CSRF for mutation. No broad `/api/agency/*` exemption. Do not include submitted private text in validation/error responses/logs.
- Routes: GET/POST `/api/agency/briefs`; GET/PUT `/{brief_id}`; GET `/{brief_id}/revisions`; GET `/{brief_id}/revisions/{revision}`; POST `/{brief_id}/review`; GET `/{brief_id}/proposal?revision=n` (latest if absent). Unknown execution/send routes stay locked.
- Proposal JSON: `{brief_id,revision,digest,filename,media_type,content,content_sha256}`. Filename server UUID/revision only, media_type text/markdown, UTF8 content≤131072. Render all client fields literally/escaped; do not fetch links, execute HTML/scripts or invent price, deadline, client agreement, AI authorship or successful tests. Label assembled from supplied fields and document-review status; scope criteria remain unverified. Content generation is deterministic local document formatting.
- Repository `AgencyBriefs(database:Path)` exposes list_briefs(limit=20,before=None),create(request_id,document),get(brief_id,revision=None),update(brief_id,request_id,expected_revision,document),revisions(brief_id,limit=20,before=None),review(brief_id,request_id,expected_revision,digest,confirmed),proposal(brief_id,revision=None). Safe `AgencyBriefError.code`; no private contents in error strings. `install_routes(app)` uses app.state.agency_briefs; request models live in new agency module.
- No raw recording, attachment/path reads, remote research, LLM, sending, invoicing charges, code/build execution or microphone changes. No deletion/reset/migration of previous private runtime. No edit/delete history endpoint.
- Frontend AgencyBriefPanel props `{connected:boolean,identityVerified:boolean,onSetup?:()=>void}`. API methods named agencyBriefs,createAgencyBrief,getAgencyBrief,updateAgencyBrief,agencyBriefRevisions,reviewAgencyBrief,agencyBriefProposal. Root defines shared types/API before UI compile.
- Existing Website/Games/Android/iOS tabs and builders remain. Client briefs is a separate project target/subview, default stays Website. No fake Run button or generated/verified status for documents. Scope review control uses explicit confirmation; no task dispatch. Preserve unsaved edits during stale requests/refresh, bound inputs, validate response JSON and clean pending/unmounted updates.

## Review focus

1. Private/client text cannot leak through schema errors, SQL errors, HTML/Markdown rendering, provider calls or generic public status endpoints.
2. Concurrent stale edits/reviews and repeated request IDs never overwrite newer revisions or create duplicated effects.
3. Old/malformed stored versions and unknown enum/JSON types fail safely without resetting history or crashing the whole app.
4. Reviewing typed scope is not execution authority and cannot create a task, trigger a model or unlock intake.
5. New Projects navigation and malformed/stale API responses preserve existing targets and unsaved current editing state; runtime claims must reflect actual evidence.

## Task1: Bounded versioned document repository/routes

Original worker ownership was limited to new backend agency files/tests. Both coding
workers failed workspace credits before writing. Root inspected files and took all
ownership; no paid fallback or replacement checkout. Final review is root self-review.

- [x] Read current Store/authority/setup boundaries before edits; write RED migration/preservation/revision/idempotency/stale/concurrency/bounds/export tests.
- [x] Implement additive tables/strict document contract, append-only revisions/exact reviews, bounded queries and literal proposal drafts. No Store.create_task or external imports.
- [x] Implement routes via install_routes(app); error codes safe and private content absent. Root owns global admission/validation handler.
- [x] Run isolated focused tests/Ruff and record RED/GREEN; root owns all files.

## Task2: Projects document panel

Worker ownership ONLY new `frontend/src/components/AgencyBriefPanel.tsx` and `frontend/tests/AgencyBriefs.test.tsx`.

- [x] Write RED cases for identity/data-only boundaries, form validation, save/edit/review/version history/export, malformed/stale responses and cleanup.
- [x] Implement existing-style panel with local escaped text, optimistic revision handling, explicit document review and actual proposal download. No execution/sending or cloud call on mount/save.
- [x] Preserve unsaved work and rejected-conflict form state, and test actual behavior. Run focused tests/type check; root owns all files.

## Task3: Integration and truthful Projects evidence

Root owns `backend/adix/{app.py,owner/access.py}`, API integration tests; frontend types.ts/api.ts/views/Projects.tsx/App.tsx and relevant integration tests; continuity docs.

- [x] Add RED endpoint tests for exact identity/CSRF/origin, safe validation, immutable document behavior and unchanged task/microphone locks.
- [x] Instantiate repository once with existing store.path, install routes and exact access rules; never bootstrap Store again from repository.
- [x] Wire shared API/types and lazy Client briefs navigation; retain existing four target tabs. Fix touched web/game evidence UI if it infers runtime verification from files alone, with a meaningful regression.
- [x] Run related backend/frontend/build and root source self-review. Repair demonstrated bugs with RED→GREEN; full isolated backend/frontend/Ruff/build and appropriate packaging checks. Fresh independent review unavailable after worker credit failures.
- [x] Save exact results, limits and next R3 constrained/verified execution action in handoff/status/capabilities. Real owner/voice/EXE gates stay open.

## Final ledger

1383 backend passed99.27s;278frontend/38files8.40s;20packaging7.67s;
strictTS/Vite1603modules328ms and Ruffpass. Source report/user steps and limitations:
docs/ADEX-AGENCY-BRIEFS-2026-10-29.md. Selected15source/test hashes saved separately.
Ruling: preview code must not share the private app origin. Drop allow-same-origin
and enforce response CSP sandbox/connect-src none, retaining existing framing
restrictions. Cost: live rendering and same-origin storage compatibility are
unaccepted pending isolated project runtime/browser verification. No source/data
deletion or arbitrary build execution. Full R3/voice/owner/EXE acceptance remains open.
