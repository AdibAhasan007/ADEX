# ADEX Enterprise Execution Guide and Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement the next scoped release task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. This master guide is a roadmap; each later release needs a focused implementation plan before code changes.

**Goal:** Extend the existing ADIX Windows application into a dependable ADEX/MIMI assistant and then a supervised, multi-department agency that produces checked deliverables from authorized client briefs.

**Architecture:** Preserve React/Vite, the FastAPI backend, SQLite, Tauri, existing builders, tools, memory and persona themes. Connect them through one authorization boundary, one provider policy, durable task/step records, verifiers, approvals and recorded events. Add the Virtual Office as a separate view of actual operations.

**Tech stack:** Existing Python 3.12+, FastAPI, SQLite, React/TypeScript, Tauri/Rust and Inno Setup; existing provider adapters and optional browser verification. New external integrations remain separate adapters, not replacements for the application.

**Date:** 28 October 2026, Asia/Dhaka. **Status:** Proposed execution guideline; no enterprise feature is shipped by writing this plan.

## 1. Product direction and sources of truth

The latest enterprise documents describe a Windows x64 application with a cloud-first operating mode, ADEX as male and MIMI as female, Bengali/English speech, CEO oversight and a dedicated Virtual Office tab. This plan uses that direction. It does not silently apply new defaults or erase earlier local-mode settings.

Source documents read:

- `docs/PROJECT-HANDOFF.md` and `docs/IMPLEMENTATION-STATUS.md`, latest 28 October sections.
- `C:/Users/prant/.gemini/antigravity/brain/14819cd4-e5c0-4d1f-81d3-175b8127912a/ADEX_ENTERPRISE_TRANSFORMATION_MASTER_PLAN.md`.
- `C:/Users/prant/.gemini/antigravity/brain/14819cd4-e5c0-4d1f-81d3-175b8127912a/ADEX_AGENTIC_IT_COMPANY_MASTER_BLUEPRINT.md`.
- Existing source, `AGENTS.md`, `README.md`, `Documatiation.md` and `docs/voice-preferences.json`.

Before implementation, reconcile these differences explicitly in a decision ledger:

| Topic | Proposed execution rule |
|---|---|
| Cloud versus old local-first instructions | Cloud-first enterprise profile; cloud-only must never start local LLM/STT/TTS engines. Local-only remains an explicit supported profile where assets are installed. No automatic change of mode. |
| Voice identity | ADEX male and MIMI female in both languages. Current cloud source maps Puck/Aoede; existing local pairs remain separately labelled. Verify actual provider availability and public auditions before accepting a mapping. |
| Payments and withdrawals | ADEX prepares requests/drafts. Human performs payments, charges, transfers and withdrawals; recorded approval is not a blanket payment mandate. |
| External communications | Draft by default. Sending a proposal, message, invoice or client delivery needs authorization for its exact recipient and payload. |
| Background activity | Off by default. On-demand research first; a document describing overnight work does not enable a monitor. |
| Product name | Existing `adix` package, API and data identities remain for compatibility. ADEX is the enterprise/assistant branding; do not rename databases or directories as a cosmetic change. |
| Data location | Preserve the current selected directory and encrypted material. Define an upgrade/migration contract before changing the installed app's data root. |

An API key does not imply unlimited API spending. Never promise free unlimited cloud access, fixed revenue, zero bugs, fixed CPU percentages or guaranteed delivery dates.

Cloud-only describes reasoning, transcription and speech generation. Microphone I/O, encryption, Windows identity and lightweight local owner verification remain control-plane responsibilities. Disclose their measured CPU cost: cloud-first cannot mean literally no computation on the PC. Changing where owner evidence is processed needs a separate privacy/identity decision, not an implicit speech-provider switch.

## 2. Starting point: evidence, not completion labels

The fresh scan inventoried 507 source/config/document files. All 240 project Python files parsed; Ruff and strict TypeScript checks passed. These were static checks, not a complete functional acceptance run.

Existing foundations: dashboard/live Core, personas/themes, provider adapters, Google TTS source, workspace tools, a bounded sequential agent loop, task history/resume UI, and Tauri backend supervision.

Open release blockers:

1. Production launchers enable a test bypass; trusted owner authorization is not established by that flag.
2. Persisted tasks lack the mode needed to reliably enter the agent loop.
3. The agent planner can use direct Ollama even when the enterprise profile says cloud-only.
4. Planner `block` and `finish` outcomes are conflated; files/evidence strings can pass weak completion checks.
5. Persona activation uses the local speech service while ordinary replies may use Google speech.
6. Multiple TTS attempts plus local fallback can exceed a useful voice-turn deadline.
7. Virtual Office, CEO dossier onboarding, department orchestration and financial approval records are not implemented.
8. Current installer/staging predates newer Google TTS/UI changes and still needs separately restored runtimes.

Track every capability as `planned`, `source_present`, `isolated_verified`, `live_verified` or `release_accepted`. A passing mocked test cannot promote a capability straight to release acceptance.

## 3. Recommended delivery strategy

Use vertical releases: one complete working flow at a time. A new swarm framework and 25 permanently running agents are not prerequisites for the first useful product.

```mermaid
flowchart LR
    R0[Reconcile baseline] --> R1[Trusted assistant foundation]
    R1 --> R2[Durable agent execution]
    R2 --> R3[One checked agency workflow]
    R3 --> R4[Installed Windows MVP]
    R2 --> R5[Real Virtual Office]
    R4 --> R6[Department adapters]
    R5 --> R6
    R6 --> R7[Measured multi-project operation]
```

Work on one release until its gate passes. Record results and a precise next action after every implementation unit. Calendar estimates come after the first measured slice; the older 3-phase and 4-phase documents are inputs, not independent schedules to run together.

## 4. Releases and acceptance gates

### R0 — Reconciled baseline

**Deliverable:** one capability inventory and decision ledger; a reproducible isolated test baseline; private data excluded from source/package tracking.

**Relevant files:** `AGENTS.md`, `README.md`, `Documatiation.md`, `docs/voice-preferences.json`, `.gitignore`, current handoff/status, provider configuration schemas and packaging manifests.

- [ ] Record which existing changes belong to the current source snapshot; preserve interrupted/uncommitted work.
- [ ] Reconcile cloud policy, voice identities, data location, approvals and optional local support.
- [ ] Review the isolated test harness so httpx, urllib, credentials, microphone/native actions and external sending cannot escape into personal runtime during tests.
- [ ] Run available checks in isolation and retain failures separately from new regressions. Correct inaccurate shipped labels without deleting historical evidence.

**Exit:** another assistant can resume from the handoff without guessing the current product direction or replaying an unsafe operation.

### R1 — Trustworthy bilingual assistant

**Deliverable:** actual ADEX male/MIMI female Bengali/English conversations, governed by one provider/voice policy and the existing owner restrictions.

**Relevant files:** `backend/adix/{app.py,personas.py}`, `owner/{access.py,evidence_pipeline.py,action_binding.py,verifier.py}`, `speech/{google_tts.py,conversation_service.py,recognition_service.py}`, provider router and `frontend/src/{useAdix.ts,views/Dashboard.tsx}`.

- [ ] Remove normal-launch test bypasses only with setup/recovery access preserved; routine intake stays locked until the trusted path passes acceptance.
- [ ] Bind backend-owned recognition, owner evidence, request/action digest, expiry and Stop generation to each new spoken instruction. A client token/score/transcript cannot establish identity.
- [ ] Use one speech router for replies, persona activation and previews. Commit a switch only after the requested voice/provider returns valid audio for that request.
- [ ] Enforce mode before any network/model operation: cloud-only has no silent local LLM/STT/TTS fallback; local-only makes no cloud call; optional fallback requires explicit configuration and a remaining deadline. Keep owner verification governed by its separate identity policy.
- [ ] Give a voice turn one overall deadline, stage deadlines and bounded retries. Show recording/transcribing/verifying/generating/synthesizing/playing or a precise failure; Stop cancels and joins owned work and rejects late publication.
- [ ] Preserve text/audio consistency. Reject repeated or unusable model text, do not truncate a word silently, and do not mark missing audio as spoken success.
- [ ] Test short speech, code switching, wrong speaker, playback, revoked identity, provider quota, network loss and a switch during playback.

**Exit:** four persona/language combinations pass controlled public checks and user-operated listening tests. Measure warm/cold p50/p95 by stage; the first status update should be immediate and no stage may remain indefinitely at Thinking. Initial owner/non-owner/replay trials are regression evidence, not a statistical identity/liveness guarantee.

For the initial human regression set, retain the existing roadmap's minimum of 20 owner utterances (10 per language), 10 consenting non-owner trials and 10 physical playback trials. Record recognition errors, rejected/uncertain decisions and Stop behavior without copying raw audio or biometric measurements into handoffs. A calibrated production policy still needs separate held-out acceptance; do not choose a similarity threshold from one successful recording.

### R2 — Durable agent execution

**Deliverable:** an authorized goal follows `plan → scoped tool → observation → verification → next step`, with honest terminal states and safe continuation.

**Relevant files:** `backend/adix/{store.py,app.py,tasks/runner.py,agent/*,ai/model_router.py}`; Activity types/state/UI.

- [ ] Persist versioned execution mode, workflow kind, provider policy, scope/acceptance criteria and task lineage. Migrate existing tasks without resetting them.
- [ ] Pass scoped server-owned authority into the engine; the planner/engine cannot grant itself identity or expanded permissions. Resume requires renewed authority and inspection of existing effects.
- [ ] Separate `tool`, `finish` and `block` planner decisions. Distinguish failed, blocked, interrupted, cancelled and completed in storage and UI.
- [ ] Route the planner through the same configured provider policy as conversation. No direct Ollama dependency in cloud-only mode.
- [ ] Require verifier-produced evidence identifying artifacts and actual checks. A model verdict, arbitrary file or evidence string is insufficient.
- [ ] Claim tasks transactionally with a lease; persist ordered events with transitions. Cancel/restart must prevent duplicate claims, late completion and repeated external effects.
- [ ] Begin with 12 tool steps, 2 repair attempts and a 10-minute task deadline as bounded defaults; enforce each during waits as well as between steps.

**Exit:** success, forced verifier failure, quota failure, Stop and restart/resume each produce correct persisted outcomes. No work becomes completed solely because a model says so.

### R3 — First useful agency workflow

**Deliverable:** a user supplies a client brief; ADEX produces a scope/proposal draft, a reviewable web work package, a verification report, preview/export and delivery/invoice drafts.

**Relevant files:** existing builders/workspace/specialists, agent gateway/verifiers; proposed `backend/adix/agency/{briefs.py,deliverables.py,approvals.py}`; Projects/Activity UI.

- [ ] Start with a manually supplied brief. Save acceptance criteria and let the user inspect scope before work starts.
- [ ] Begin with trusted bounded templates and allowlisted checks. A new directory plus a subprocess timeout is not a security sandbox.
- [ ] Before executing arbitrary generated/client build scripts, prove a constrained build worker: isolated filesystem, no host secrets/mounts, controlled network, resource/time limits and disposable execution state. Cloud worker use requires source-upload consent and a configured spending limit.
- [ ] Verify requested behavior in a browser when supported; export source, artifact hashes, test results and explicit limitations. Failed checks trigger bounded repair or a blocker.
- [ ] Keep proposals, delivery messages, invoices and contracts as drafts. No automated marketplace submission or payment operation is required for this release.

**Exit:** complete three varied briefs, including an injected defect and a cancelled/interrupted run. User can inspect usable results and the verification evidence; originals remain preserved.

### R4 — Installable Windows MVP and onboarding

**Deliverable:** versioned installer EXE and installed app EXE that run the accepted R1–R3 workflow without the development checkout.

**Relevant files:** `desktop/src/main.rs`, `desktop/tauri.conf.json`, `packaging/{build_installer.py,adix_setup.iss,tests/*}`; new frontend onboarding flow.

- [ ] Bundle a reviewed relocatable backend runtime; do not copy developer venvs or require a developer terminal. Cloud-only setup must not force unused local models/CUDA packages.
- [ ] Implement first-run identity, cloud consent/key setup, voice checks and capability validation. CV upload is optional and must not block using the assistant.
- [ ] Build all components from the same source revision; publish a manifest with version, source/build identity, included runtime versions and artifact hashes.
- [ ] Exercise duplicate launch, foreign port conflict, worker crash, app shutdown, no internet, denied mic permission and upgrade/recovery.
- [ ] Test Windows 10/11 x64 in clean environments without Python/Node/developer profiles. Handle the required WebView runtime explicitly.
- [ ] Preserve encrypted user data across upgrade/uninstall decisions. Autostart stays optional/off until selected; never transplant personal credentials or biometric material into the installer.

**Exit:** clean-machine install→onboard→accepted task→close→upgrade/recover works. An EXE existing on disk is not this acceptance test.

### R5 — CEO workspace and real Virtual Office

**Deliverable:** optional CV-derived CEO dossier and a separate `Virtual Office` navigation tab consuming real worker/task/approval events.

**Relevant files:** `frontend/src/{types.ts,App.tsx,components/Shell.tsx}`, proposed `views/VirtualOffice.tsx`, `components/AgentInspectionDrawer.tsx`; proposed `backend/adix/agency/{ceo_profile.py,events.py,workers.py}`.

- [ ] Extract PDF/Word CV facts into a reviewable draft; user confirms them before durable memory. Define retention/delete and explicit cloud-upload handling; do not invent achievements.
- [ ] Add snapshot plus ordered event replay, worker heartbeat and stale/offline states. Event payloads contain concise actions/results, not planner reasoning, secrets or private console dumps.
- [ ] Render working, idle, blocked, awaiting approval, failed and offline from that state. Never animate fictional work to fill empty desks.
- [ ] Agent drawer shows task, last event, verification, reported usage/cost and available controls; unknown cost remains unknown.
- [ ] Use current compatible Canvas/CSS, reduced motion, hidden-view pause and adaptive effects. Measure actual overhead rather than promising zero GPU/CPU consumption.

**Exit:** reconnect reconstructs the same office; pausing/stopping changes real backend execution; stale workers are never shown as healthy/available. Assistant dashboard remains uncluttered.

### R6 — Department capabilities and approval system

**Deliverable:** one capability adapter at a time, registered with input/output, tool scope, provider, budget, verifier and recovery policy.

Roll out four initial roles: coordinator/project manager, engineer, independent verifier and operations drafts. Add acquisition drafts, knowledge-graph/source analysis, media, support and finance only after their workflows repeat reliably.

- [ ] Implement durable `ActionRequest` approvals with immutable payload hash, destination, amount/currency when relevant, expiry, authorizing identity and one-use consumption.
- [ ] Revalidate permission immediately before external execution. Editing recipient, amount or attachment invalidates the approval; unknown outcomes enter reconciliation instead of blind retry.
- [ ] Enforce task and daily API budgets with reservations, token/request caps, bounded retry and a stop condition. Never show an unknown price as zero.
- [ ] Evaluate Ruflo, FounderOS, ECC, Graphify, REA and VoiceStudio independently for actual capability, licensing, maintenance, isolation and Windows compatibility. Integrate through narrow adapters only when a concrete workflow needs them.
- [ ] Use supported access for lead research and hand restricted/challenge steps to the user. No anti-bot bypass promise or background outreach default.
- [ ] Source modernization analyses use owned/authorized materials. Voice/media work uses authorized content and separately configured retention.

**Exit:** each enabled department has a demonstrated task, denied-action tests, measurable result and recovery exercise. Uninstalled/unconfigured adapters remain visibly unavailable.

### R7 — Measured multi-project company operation

**Deliverable:** bounded multi-project scheduling, inter-department handoffs, operational dashboards and independent review.

- [ ] Keep 25 departments as logical role definitions; do not start 25 permanent model sessions. Start with one active execution worker; raise to two only after provider quotas, cost and project-isolation checks pass.
- [ ] Children inherit narrower authority, remaining budget/deadline, parent/task IDs and permitted tool sets. They cannot create unrestricted children or approve themselves.
- [ ] Isolate client projects and credentials, persist dependencies/handoffs, and prevent cross-client data appearing in prompts, events or memory.
- [ ] Add adversarial tool-output tests, quota/cost alarms, audit retention, backup/restore, canary upgrades and cross-project cancellation tests.
- [ ] Run a user-operated rehearsal of the complete lead/brief→draft→approved work→verified deliverable→approved sending workflow. Payment settlement requires verified reconciliation or explicit human recording.

**Exit:** concurrent projects stay isolated and recover without duplicated effects. Only demonstrated capabilities are labelled available.

## 5. Proposed complete department registry

This fills the missing 01/07 entries in the earlier diagram. It is a proposed role catalog, not a claim that any department is implemented or authorized to act externally.

| ID | Logical department | Initial output |
|---|---|---|
| 01 | Executive coordination / COO | Plan, delegation and review brief |
| 02 | Full-stack web and mobile engineering | Scoped implementation artifacts |
| 03 | AI/ML and automation | Evaluated model/API workflow |
| 04 | UI/UX and design systems | Design and interaction specification |
| 05 | SQA and verification | Independent behavior/test evidence |
| 06 | DevOps and release | Reviewed build/deployment draft |
| 07 | Data engineering and integrations | Validated data/API migration plan |
| 08 | Infrastructure, domains and servers | Configuration proposal and checks |
| 09 | Defensive security | Findings and verified repairs |
| 10 | Solution architecture and project management | Scope, dependencies and acceptance criteria |
| 11 | SaaS product architecture | Product/service implementation plan |
| 12 | Corporate B2B sales | CRM record and proposal draft |
| 13 | Marketplace proposals | User-reviewable bid draft |
| 14 | On-demand lead research | Sourced lead shortlist |
| 15 | SDR and email outreach | Recipient-specific message draft |
| 16 | Marketing strategy | Campaign proposal |
| 17 | Paid advertising | Unlaunched campaign/budget request |
| 18 | Technical SEO | Measured audit and proposed fixes |
| 19 | Content and social media | Reviewable content draft |
| 20 | Media and dubbing | Authorized media artifact and quality report |
| 21 | Customer support | Grounded reply draft/escalation |
| 22 | Agent fleet and usage operations | Worker health/usage report |
| 23 | Documents and administration | Validated report/document draft |
| 24 | Finance and invoicing | Invoice/budget draft and reconciliation record |
| 25 | Legal and agreements | Reviewable document/checklist; human approval |

## 6. Interfaces that keep the system maintainable

Implement these incrementally in the release that consumes them:

- **Authorized goal:** owner-verified request/action binding, scoped roots/tools, expiry and cancellation generation; never a browser-supplied authorization score.
- **Task specification:** schema version, execution/workflow mode, acceptance criteria, provider policy and scope; stored with the task rather than transient Python flags.
- **Planner decision:** a tagged tool/finish/block outcome; output cannot expand its own permissions.
- **Tool result:** observed status, bounded output and artifact references; retrieved text remains untrusted input.
- **Verification record:** task/attempt, named criterion, artifact digest, actual check result and source/build identity.
- **Action request:** exact pending external effect with approval/reconciliation state.
- **Task event:** ordered task/worker state with safe action summaries; published consistently with the saved transition.
- **Department definition:** role ID, capability allowlist, model policy, budget, verifier and child limits.

Avoid growing `app.py` with all enterprise logic. New cohesive services live under `agent/`, `agency/`, `speech/` or `ai/`; HTTP routes remain adapters. Refactor only the touched paths with regression coverage.

## 7. Engineering workflow and definition of done

For each implementation unit:

1. Read handoff/status and inspect current files/processes; choose non-overlapping ownership.
2. Record expected behavior and a meaningful failing regression for the changed contract.
3. Implement the smallest integration in existing code; preserve user data and unrelated updates.
4. Run focused checks, then the relevant wider suites. Tests must not call personal credentials, live paid APIs, native inputs or private recordings.
5. Exercise the actual flow where possible; synthetic speech/mocked browser evidence is labelled as such.
6. Review failures, cancellation, privacy and migration paths; correct inaccurate completion claims.
7. Update handoff/status with files, commands/results, limitations and exact next action. Do not auto-commit/push or release merely because a unit passed.

Typical commands, after checking isolation of newly added adapters:

```powershell
.venv/Scripts/python.exe scripts/test-backend-isolated.py backend/tests -q
.venv/Scripts/python.exe -m ruff check backend
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
.venv/Scripts/python.exe -m pytest packaging/tests -q
```

Release acceptance adds clean Windows, real microphone/playback, provider-authorized public smoke checks, upgrade, quota/network failure and a user-visible deliverable. Publish source/package fingerprints so a newer source fix is not confused with an older installer.

## Review focus

1. A cloud-only task, persona switch or failed TTS must not start a local LLM/STT/TTS engine: R1/R2 adapter-invocation tests.
2. A blocked planner or fabricated evidence must not complete a task: R2 outcome/verifier tests.
3. Stop/restart while a write/send is in flight must not replay effects: R2/R3/R6 cancellation, idempotency and reconciliation tests.
4. Generated/client code must not execute with host secrets: R3 isolation acceptance before arbitrary builds.
5. A stale event stream, missing provider or pending approval must not look like working/completed: R5/R6 state and UI tests.

## 8. Exact starting point

Start with `2026-10-28-adex-foundation-first-release.md` beside this document. Complete its foundation units, then write the R3 workflow plan from the verified interfaces. Do not begin the 25-department UI or external outreach while core authorization, task outcome and provider routing are still ambiguous.

This plan does not start a background monitor, send messages, deploy, spend money, download models or change credentials. Those actions need their own configured scope and authorization when implemented.
