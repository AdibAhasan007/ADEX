# ADEX Foundation First Release Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repair the existing execution/voice foundation so one authorized task uses its configured provider, has truthful persisted outcomes and can be stopped/recovered without fabricated completion or silent fallback.

**Architecture:** Extend existing SQLite Store, TaskRunner, AgentEngine, provider router, owner evidence and personas. Add typed contracts and narrow adapters, keeping current successful HTTP responses and existing tasks compatible. Keep routine intake locked until trusted owner evidence is integrated and accepted.

**Tech stack:** Existing Python/FastAPI/SQLite, React/TypeScript and Tauri. No new swarm framework, arbitrary code execution service or external account setup in this release.

**Date:** 28 October 2026. **Status:** Proposed plan; expected test outcomes below are instructions, not tests already run.

**Design reference:** `2026-10-28-adex-enterprise-execution-guide.md`, R0–R2. User's latest enterprise direction is cloud-first; reconciliation is documented before implementation and does not reset existing settings.

## Review focus

1. Existing task rows and paused work survive schema migration: Task 1 migration tests.
2. A client/LLM cannot manufacture or renew tool authority: Task 2 denial tests.
3. Cloud-only execution, persona activation and transcription cannot fall into local LLM/STT/TTS engines: Tasks 3/4/5 invocation tests.
4. `block`, empty workspaces and invented evidence cannot become completed: Task 6 verifier tests.
5. Stop/restart/retry cannot resurrect work or duplicate an effect: Task 7 controlled-race tests.

## Task 0: Reconcile and record the baseline

**Files:** inspect `AGENTS.md`, `README.md`, `Documatiation.md`, `docs/voice-preferences.json`, current handoff/status, `scripts/test-backend-isolated.py`, `.gitignore`; create `docs/ADEX-DECISIONS.md` and `docs/ADEX-CAPABILITIES.md`.

**Interface:** produces a versioned decision ledger and capability rows with evidence state (`planned`, `source_present`, `isolated_verified`, `live_verified`, `release_accepted`). No private contents or keys.

- [x] Record cloud/local policy, active voice engine/identifiers, default data location, owner requirements and action approvals; identify any unresolved user decision before its dependent implementation.
- [x] Keep current source/Antigravity changes; record a source inventory/fingerprint and migration recovery paths without copying runtime data into source.
- [x] Check that the isolated runner denies urllib as well as httpx network/native effects before including new Google TTS/provider tests; fix harness isolation with a controlled URL-call regression if absent.
- [x] Run baseline checks from the guide, record actual failures, and mark existing incomplete features accurately. Do not fix a failure by deleting an assertion.
- [x] Update handoff with the first failing unit and non-overlapping ownership. Do not change application defaults simply by editing the ledger.

**Acceptance:** a reviewer can identify baseline failures and the intended policy without reading historical chat.

## Task 1: Persist the task specification and dispatch mode

**Files:** modify `backend/adix/{store.py,app.py,tasks/runner.py}`; create `backend/adix/agent/task_spec.py`; add `backend/tests/test_task_spec_persistence.py` and update existing Store/runner/API fixtures as needed.

**Interfaces:**

- `TaskSpec` schema version 1 contains `execution_mode: Literal['legacy','agentic']`, `workflow_kind: str`, `source_request_id: str`, `acceptance_criteria: list[dict]`, `provider_policy: dict`, and `scope_id: str`.
- `Store.create_task(title: str, stage: str = 'Queued', *, spec: TaskSpec | None = None) -> dict` preserves old callers. Add nullable `spec_json`; absent specs deserialize as legacy, not implicitly agentic.
- `parse_task_spec(value: object) -> TaskSpec` rejects unsupported versions, modes and invalid shapes. Resolve provider/scope fields server-side; they are not authority granted by an API caller.

- [x] Write migration and restart tests: an old task remains readable; a newly stored agentic spec retains mode/policy; corrupt/unknown specs cannot execute; a plain task remains legacy.
- [x] Run `.venv/Scripts/python.exe scripts/test-backend-isolated.py backend/tests/test_task_spec_persistence.py -q`; observe the missing-contract failures.
- [x] Implement additive migration/serialization and update runner dispatch to use parsed persisted specs, replacing transient `task['agentic']` flags for new work. Preserve old response fields.
- [x] Change authorized task-creation paths to attach the server-derived spec. Denied requests must not insert tasks. Update tests that currently inject in-memory flags to exercise the real persistence boundary.
- [x] Rerun the focused tests and relevant Store/runner/command-lock suites; record actual results and migration limits.

**Acceptance:** task creation, polling and restart choose the same execution path from saved data; no data reset or accidental promotion of legacy tasks.

## Task 2: Pass trusted scoped authority into execution

**Files:** modify `backend/adix/{app.py,agent/contracts.py,agent/engine.py,agent/permissions.py,tasks/runner.py}`, `owner/{access.py,evidence_pipeline.py,action_binding.py}` and launchers `scripts/run.py`, `desktop/src/main.rs`; add `backend/tests/test_agent_goal_authority.py` and launcher regressions.

**Interfaces:**

- Extend `AgentAuthority` with `source_request_id`, `scope_id`, `goal_sha256`, `cancel_generation`, allowed project/root identity and inherited remaining limits. It remains a server-owned object; no route accepts a serialized authority as identity proof.
- `AgentEngine.run_goal(..., *, authority: AgentAuthority, ...)` consumes authority minted by the trusted owner/action boundary; remove self-granting authority construction. Keep diagnostic test authority explicit in fixtures.
- Resuming a task never extends an old authority automatically. The authorized continuation request creates a fresh scoped context after examining saved outcomes.

- [x] Add RED cases for no authority, client score/token as identity, wrong goal/task/project, expired context, changed profile, replay, Stop generation and attempted scope expansion.
- [x] Run the new authority tests plus existing default-runtime/command-lock tests to retain failure evidence.
- [x] Trace the existing owned speaker/ASR evidence boundary into the immutable action context; integrate it before dispatch rather than routing through the legacy pinned facade.
- [x] Remove normal-source/native launcher `ADIX_ALLOW_TEST_BYPASS=1`; preserve authenticated setup/recovery and physical Stop. Explicit isolated test factories remain visibly separate from production.
- [x] Pass the bounded authority through runner and gateway; validate before each effect and after awaits. No planner-selected tool can expand roots, recipients or expiry.
- [x] Run denial/expiry/profile/Stop tests. If real trusted acceptance is still incomplete, keep ordinary capture/commands locked and report the remaining condition.

**Acceptance:** missing/uncertain owner evidence cannot create or run a task. A valid server-owned context can run only its declared goal/scope; first-run setup remains accessible.

## Task 3: Route agent reasoning through the configured provider policy

**Files:** modify `backend/adix/{app.py,tasks/runner.py,ai/model_router.py}`; create `backend/adix/agent/model_adapter.py`; add `backend/tests/test_agent_provider_policy.py`.

**Interfaces:**

- `RoutedPlannerModel(router, policy: dict)` exposes `async generate(messages: list[dict]) -> dict` with a validated `text` string and provider/model identifiers; adapt the existing `ProviderResponse` shape without exposing credentials.
- Policy contains only mode/provider/model, consent/policy version and limits. Save no API key or raw authorization receipt in task specs/events.
- Runner injects this adapter instead of `app.state.ai.model`/direct `LocalModel`. Changed/revoked provider policy interrupts/blocks work rather than silently rerouting a saved task.

- [x] Write invocation-recording tests: cloud-only calls the selected cloud provider once and never Ollama; local-only never invokes a cloud client; disabled/missing/quota-limited provider gives a truthful blocker.
- [x] Run the focused new test file and confirm failures against direct LocalModel wiring.
- [x] Implement the adapter and inject it in the runner using the persisted policy. Enforce one deadline and bounded request/token allowance; no duplicate hidden same-model retry.
- [x] Test cancelled requests, malformed/incomplete model output and policy revocation before a tool call. Capture safe stage/code errors without raw credential/provider bodies.
- [x] Run router/agent/Stop regressions and record actual invocation evidence. No live cloud request is required for these tests.

**Acceptance:** agent execution obeys the same mode/consent rules as the UI advertises, including failure paths.

## Task 4: Unify persona activation and spoken reply selection

**Files:** create `backend/adix/speech/router.py`; modify `backend/adix/{app.py,personas.py,speech/google_tts.py,speech/conversation_service.py}` and persona status types/UI labels; add `backend/tests/test_speech_provider_policy.py` and frontend persona-state tests.

**Interfaces:**

- `VoiceSelection(provider_id: str, model_id: str, voice_id: str, language: Literal['bn','en'], gender: Literal['male','female'])` is immutable and validated from available configured engines.
- `SpeechEvidence(path: Path, selection: VoiceSelection, request_sha256: str, audio_sha256: str)` is returned by `SpeechRouter.synthesize(text: str, selection: VoiceSelection, output_path: Path, *, deadline: float) -> SpeechEvidence` (async).
- Both normal replies and `PersonaCoordinator` use this router. Commit active persona only after matching request/selection/audio evidence; preserve existing external success fields and add actual engine/voice metadata where useful.

- [x] Add RED tests for all four persona/language combinations, local-only/cloud-only invocations, missing voice, quota/network failure, mismatched evidence and Stop during synthesis.
- [x] Run focused speech/persona tests to demonstrate the local-activation/Google-reply split.
- [x] Implement one provider/mode resolver and one overall synthesis deadline. Retry/fallback requires explicit configured permission and enough remaining budget; otherwise return a stage-specific error. Do not loop through unverified model IDs as an availability strategy.
- [x] Make the Google HTTP operation bounded/cancellable without leaving a background thread able to publish late audio. Validate bounded response size, declared audio format, requested voice and WAV before publication; never log credential-bearing URLs or raw private text.
- [x] Update UI to show actual active/activating/unavailable state. Language changes retain the persona; failed activation preserves the previous persona/theme. Preserve original local voice assets/preferences as an explicit separate mode.
- [x] Run mocked integration tests and frontend checks (see execution ledger for actual results).
- [ ] Perform separately authorized public phrase auditions for ADEX/MIMI in both languages; record intelligibility and timings without private recordings. Do not mark gender/voice quality accepted from a label or WAV header alone.

**Acceptance:** the voice that was validated is the voice used; cloud-only has no local speech startup; failed activation never appears successful.

## Task 5: Make transcription follow the selected mode

**Files:** create `backend/adix/speech/{recognition_router.py,cloud_recognition.py}`; adapt `speech/recognition_service.py`, `owner/evidence_pipeline.py`, diagnostic provenance and the voice route; add `backend/tests/test_recognition_provider_policy.py`.

**Interfaces:**

- `TranscriptionEvidence` contains exact returned `text`, supported `language`, input `audio_sha256`, `provider_id`, `model_id`, model/policy revision and elapsed time. None of these fields is a speaker identity decision.
- `RecognitionRouter.transcribe(data: bytes, language: str, policy: dict, *, deadline: float) -> TranscriptionEvidence` is async. Cloud-only selects a configured audio-capable provider; local-only delegates to the existing bounded local worker. Explicitly supported fallback consumes the same remaining deadline/budget.
- Adapt evidence validation/action binding to the selected recognizer's provenance without relabelling cloud output as pinned local Whisper evidence. Changed comparison provenance can require a new explicitly archived comparison round; it does not reset enrolled biometric templates.

- [x] Write RED tests: cloud-only never starts Whisper, local-only never uploads audio, missing audio capability/consent blocks, returned digest/language/provenance mismatch is rejected, and timeout/Stop leaves no late transcript/authority.
- [x] Run `.venv/Scripts/python.exe scripts/test-backend-isolated.py backend/tests/test_recognition_provider_policy.py -q` and retain the failing contract evidence.
- [x] Validate and bound audio before sending; implement the configured provider adapter after checking its actual supported model/API contract. Pass only static domain vocabulary when supported, never the random challenge answer. Preserve raw returned words for diagnostic scoring.
- [x] Integrate with backend-owned owner verification for the same audio/action context. Silence padding must not count as genuine speech duration or establish identity. Owner rejection cannot be overridden by successful cloud transcription.
- [x] Test quota, unavailable provider, short/quiet speech, both languages, actual WAV sample rates and concurrent Stop. No private recording/cloud call in isolated tests.
- [ ] Perform separately consented public and user-operated microphone acceptance with the actual selected recognizer. Record recognition errors honestly; do not mark misheard text as a phrase/wake match to improve a score.

**Acceptance:** provider mode governs transcription as well as generation/TTS; every accepted utterance retains verifiable audio provenance and independent owner authorization.

## Task 6: Separate planner outcomes and require real completion evidence

**Files:** modify `backend/adix/agent/{contracts.py,planner.py,engine.py,tools.py}`; create `backend/adix/agent/verification.py`; add `backend/tests/test_agent_outcomes.py` and `test_agent_verification.py`.

**Interfaces:**

- `PlannerDecision` is a tagged union: `ToolDecision(call)`, `FinishDecision(summary)`, `BlockDecision(reason)`. `plan_next_step(...) -> PlannerDecision`; no shared finish/block verdict tuple.
- `VerificationRecord` contains `task_id`, `attempt_id`, `criterion_id`, artifact references/digests, verifier name/version, pass/fail and bounded observed summary.
- `CompletionVerifier.verify(task_spec, tool_history, artifacts) -> list[VerificationRecord]` creates evidence from actual approved checks, not planner strings. Required criteria must all pass for the current artifact digests/attempt.

- [x] Write RED cases: `block` stays blocked, a pre-existing file does not prove completion, invented evidence is ignored, failed criteria cannot complete, and edited artifacts invalidate old checks.
- [x] Run both new test files, then retain their exact failing assertions.
- [x] Replace planner tuple ambiguity, remove heuristic `workspace_verified` completion shortcuts, and centralize the completion gate in the engine.
- [x] Replace filename-only verification labels with honest structural checks. Behavioral success requires an actual behavior verifier; unavailable browser/build isolation yields unavailable/blocked, never fabricated pass.
- [x] Integrate scoped approved verifiers for the first supported workflow. Arbitrary client code execution remains disabled until the R3 constrained worker gate passes.
- [x] Run outcome/verifier/agent tests. Tests that relied on fake evidence should assert the corrected behavior, not silently keep an unsafe success path.

**Acceptance:** terminal status follows observed acceptance criteria; unsupported work has a clear blocker and does not masquerade as completed.

## Task 7: Prove cancellation, restart and frontend truth

**Files:** modify `backend/adix/{store.py,tasks/runner.py,agent/engine.py}`, existing owned-worker services as required; `frontend/src/{types.ts,useAdix.ts,views/Activity.tsx,views/Dashboard.tsx}`; add `backend/tests/test_agent_lifecycle.py` and `frontend/tests/AgentTaskLifecycle.test.tsx`.

**Interface:** existing task IDs are stable; transitions include `queued`, `running`, `verifying`, `blocked`, `failed`, `interrupted`, `cancelled`, `completed`. A cancellation generation/attempt identifier prevents late writes; task claiming uses an expiring owner lease persisted transactionally.

- [x] Add controlled-race RED cases for duplicate claim, Stop during model/tool/verification/TTS, restart during a write, expired resume authority and late completion after cancellation.
- [x] Run focused lifecycle tests to establish the missing guarantees.
- [x] Implement bounded owned cleanup and guarded transitions/events. On restart mark in-flight work interrupted; never replay a write/send automatically. Resume re-inspects artifacts/effects and requires renewed scoped authority.
- [x] Display the actual stage, error code and available recovery action in Activity/dashboard. Show blocked/interrupted separately from failed; no indefinite generic Thinking or success when required speech/verification failed.
- [x] Run frontend/backend lifecycle and security regressions; disposable real HTTP smoke verifies locked intake, persisted interrupted/blocked state and Stop.
- [ ] Exercise the rendered controlled task/Stop/restart workflow. Local browser use is disabled in Work settings; no rendered UI/viewport validation is claimed from HTTP or jsdom.
- [x] Update handoff/status and capability states. Record unsatisfied real owner/voice/build acceptance honestly; do not mark the entire enterprise complete. Final source result:1304backend/245frontend/20packaging/1native test pass; live gates above remain open.

**Acceptance:** work cannot resurrect or run twice after Stop/restart, and the UI agrees with persisted backend state.

## Release review and next plan

Run isolated backend, Ruff, frontend tests/build and relevant packaging checks only after inspecting the current harness/new adapters. Expected success is all applicable checks passing with actual counts recorded; any environmental or pre-existing failures remain explicit.

Review the five Review Focus cases against their tests. Verify policy/config migrations preserve credentials, profiles and user data. This release is a trustworthy foundation, not 25-department delivery or a clean-Windows installer claim.

Next create the R3 agency-workflow implementation plan from the accepted interfaces: supplied client brief → scope/proposal drafts → trusted bounded web artifact → actual verification → preview/export → delivery/invoice drafts. No external messages, charges, deployments or background monitoring are initiated by this plan.
