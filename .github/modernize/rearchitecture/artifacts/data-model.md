# Existing data model

Scan date: 2026-11-01. This is an as-is inventory from `backend/adix/store.py`, schemas, and service persistence code. No schema redesign is proposed.

## SQLite schema in `Store.__init__` (`backend/adix/store.py:28-107`)

| Table | Columns and relationships |
|---|---|
| `settings` | `key` primary key, JSON `value`; stores preferences and is read by session, speech, AI, and desktop paths. |
| `tasks` | `id` primary key, `title`, `status`, `stage`, `created_at`; migrated columns include `artifacts_json`, `updated_at`, `project_id`, `steps_json`, `spec_json`, `authority_generation`, `attempt_id`, `lease_expires_at`, `error_code`, `error_stage`, `recovery_action`, `verification_json`. |
| `conversation` | `id` primary key, `role`, `text`, `language`, `verified`, `audio_path`, `created_at`; migration adds `modules_json`. |
| `core_memory` | `id` primary key, `category`, `key`, `fact`, `source`, `confidence`, `created_at`, `updated_at`; accessed by memory endpoints and dashboard. |
| `custom_skills` | `id` primary key, `name`, `description`, `instructions`, `created_at`; accessed by skills endpoints and agent tool paths. |
| `agency_deals` | `id` primary key, `job_title`, `company_name`, `quote`, `timeline`, `status`, `proposal_json`, `task_id`, `created_at`, `updated_at`; used by career dispatch and agency views. |

## Entity and contract classes

- `TaskSpec`, `AcceptanceCriterion`, and `ProviderPolicy` in `backend/adix/agent/task_spec.py` describe persisted execution scope, acceptance criteria, and provider constraints.
- `AgentAuthority`, `AgentStep`, `AgentExecutionReport`, `ArtifactDigest`, and `VerificationRecord` in `backend/adix/agent/contracts.py` describe ephemeral authority and persisted verification evidence.
- Owner identity/enrollment/validation dataclasses and Pydantic requests carry profile revisions, trial kind, challenge IDs, audio hashes, and receipt state.
- Frontend types in `frontend/src/types.ts` mirror snapshot, task, speech, AI, owner, builder, career, media, desktop, and approval response shapes.

## Relationships and ownership

- `tasks.project_id` links a task to a workspace project identity; `tasks.task_id` in `agency_deals` links a dispatched opportunity to its task when present.
- `tasks.spec_json` is parsed into `TaskSpec`; `authority_generation`, `attempt_id`, and `lease_expires_at` support task/authority lifecycle coupling.
- `conversation` records are associated with owner verification through `verified` and speech/action binding paths; `modules_json` records agent modules involved in a response.
- `agency_deals.proposal_json` stores the generated proposal payload as JSON rather than normalized child rows.
- Settings, AI provider settings, owner profile files, speech assets, and worker lock/qualification manifests live in separate runtime files under the selected data/config roots.

## Transaction and concurrency boundaries

- `Store.connection()` is a context-managed SQLite connection; each context commits on successful exit and rolls back on exception.
- Task updates use guarded SQL predicates and lease/authority-generation fields so cancellation and restart cannot resurrect terminal work.
- `TaskRunner` uses an asyncio poll/execution task and cancellation generation; owner/worker services use bounded background operations.
- Speech/persona routers serialize active synthesis/switch attempts and write audio evidence through pending files before commit.

## Key entities

1. **Task** — durable work item with status, project, serialized specification, steps, artifacts, leases, authority generation, and verification records.
2. **TaskSpec** — immutable execution scope, provider policy, tools, acceptance criteria, and step limits parsed from persisted JSON.
3. **AgentAuthority** — ephemeral capability bound to a task, project, goal digest, owner profile revision, cancellation generation, and bounded tools/steps.
4. **Owner profile/evidence** — local profile revision and backend-issued receipts/challenges that gate spoken actions.
5. **Conversation message** — language-tagged assistant/user text with verification and optional audio/module metadata.
6. **Core memory item** — categorized fact with source, confidence, and timestamps.
7. **Agency deal** — career/proposal record with company/job, quote/timeline/status, proposal JSON, and task link.
8. **Provider route/settings** — mode, provider/model routes, credentials, capability declarations, usage limits, and cloud consent.
