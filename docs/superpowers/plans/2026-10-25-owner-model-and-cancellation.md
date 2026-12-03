# Owner model and cancellation implementation plan

> For agentic workers: use the existing debugging/test workflow and isolated backend runner. Steps use checkbox syntax for checkpoint continuity.

**Goal:** Add a pinned offline speaker-model component and complete the remaining owned cancellation boundaries while preserving default-deny production intake.

**Architecture:** Keep diagnostic 192-dimensional profiles unchanged. A separately versioned speaker-model contract produces 256-dimensional evidence from verified WeSpeaker assets through Sherpa CPU preprocessing. Backend-owned ASR and exact action bindings compose with explicitly provisioned enrollment/acceptance evidence; absence of real acceptance keeps the authority unavailable. Conversation synthesis and direct builds run in owned subprocesses with bounded cleanup.

**Tech stack:** Python 3.12, FastAPI, NumPy, pinned Sherpa ONNX, existing Whisper/selected voices and Windows Job helpers.

**Spec:** AGENTS.md, docs/PROJECT-HANDOFF.md, Documatiation.md fixed owner-only/local/free requirements.

## Global constraints

- No model download unless explicit setup is invoked; no cloud or heuristic fallback.
- Bengali/English/Auto; preserve Puck/Tapan and Heart/Rashmi.
- Preserve existing main/Voice environments and personal runtime profiles.
- Production mic and routine commands remain locked until complete trusted acceptance.
- Internal agents own disjoint source files; root integrates app and continuity docs.

## Review focus

- Same-size model tampering must fail before native model load.
- Profiles from a different model/preprocessor cannot match or authorize.
- ASR evidence and speaker evidence must cover identical audio; client text is not ASR.
- Stop during late spawn/publication must reap owned descendants and prevent stale output.
- Exit code zero without a built artifact must not become completion/device verification.

### Task 1: Pinned speaker component (root)

- [x] Add manifest/runtime pins and explicit read-only/default setup script.
- [x] Add negative tests for changed assets, missing runtime, dimension/nonfinite output and no fallback.
- [x] Implement canonical model provenance and bounded worker using official Sherpa stream preprocessing.
- [x] Add separate encrypted enrollment/provenance and backend ASR/evidence composition; keep acceptance disabled by default.
- [x] Run focused isolated tests and record actual limitations.

### Task 2: Conversation TTS cancellation (tts_cancellation agent; root API integration)

- [x] Reproduce missing ownership contract; implement approved-voice-only worker/service.
- [x] Test cancellation/deadline/late-spawn/output atomicity with controlled workers.
- [x] Replace app synchronous synthesis call and isolated-runner sink; connect Stop/shutdown.

### Task 3: Direct builder ownership (builder_ownership agent; root API integration)

- [x] Implement serialized owned scaffold/build service and negative cancellation tests.
- [x] Reject missing output artifacts/false device verification; escape source title literals.
- [x] Connect async direct routes, Stop and shutdown without executing real builds.

### Task 4: Integration and continuity (root)

- [x] Inspect saved agent edits, run meaningful integration regressions and full isolated checks.
- [x] Record counts/warnings/unaccepted hardware/assets in handoff/status/README.
- [x] Keep installer unchanged until release acceptance; no mock completion claims.

Verification:652 backend in both environments;172 frontend;19 packaging; Ruff/build/
208 Python syntax checks pass. Actual pinned model and Heart/Rashmi/Whisper component
probes are recorded in docs/PROJECT-REPAIR-2026-10-25.md, including ASR errors. This plan
does not establish real owner acceptance or enable production command intake.
