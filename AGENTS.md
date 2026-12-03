# ADIX project instructions

These workspace instructions apply to Codex, Antigravity and other coding assistants.

## Resume before editing

1. Read `docs/PROJECT-HANDOFF.md` for the latest checkpoint, active work and exact next step.
2. Read the latest section of `docs/IMPLEMENTATION-STATUS.md`, then `README.md` for commands.
3. Use `Documatiation.md` for the full requirements/roadmap and `docs/voice-preferences.json`
   for approved voices. Current handoff/status override historical plans and measurements.
4. Inspect actual files and relevant running processes. A checkpoint may predate interrupted
   edits. Verify uncertain work before replaying commands or marking it complete.

## Fixed product decisions

- ADIX is Adib's existing Windows assistant and the foundation for the ADEX enterprise.
  The user-approved 28 October execution guide is cloud-first; preserve explicit local-only
  support and existing saved settings/assets. Cloud-only must not silently start local
  LLM/STT/TTS engines, and local-only must not upload to cloud. No unbounded paid use or
  provider/model fallback from API-key presence alone. See `docs/ADEX-DECISIONS.md`.
- Current languages: Bengali and English only, with Auto preference. Hindi was removed by
  the user. Preserve historical evidence; do not restore Hindi from an old plan/report.
- Personas are bilingual: ADEX male and MIMI female. Current cloud source maps Puck/Aoede;
  verify actual provider availability and voice quality. Preserve the existing local pairs:
  male English Puck (`am_puck`)/Bengali Tapan; female Heart (`af_heart`)/Rashmi. Keep actual
  engine/voice identity explicit; local asset labels do not validate a cloud voice.
- Routine voice interaction is available to every authenticated local speaker; it does not
  require owner enrollment, speaker matching, Windows identity verification, or pinned
  profile acceptance. Recognition/transcription validation, trusted local session access,
  and physical Stop/mute controls remain active. Typed commands, dictation, and other
  high-impact protected routes retain their separate backend authorization requirements.
- Building on request includes routine design choices, implementation and appropriate
  verification. Do not ask the user to approve each routine coding step.
- On-demand CV-matched job search is planned; background monitoring and auto-apply are not
  authorized defaults. Website/Android/iOS builders, games/media tools and autostart remain
  requirements, not existing capabilities unless verified in current status.

## Working rules

- Continue this existing implementation; do not scaffold a replacement project or erase
  changes because they are absent from an older plan. Git now exists; inspect its actual
  branch/dirty state and preserve it. Do not automatically reset, stage, commit or push.
- Only one coding assistant should edit this folder at a time. Internal parallel subtasks
  must have non-overlapping file ownership.
- Main backend `.venv` and isolated `Voice/.venv` are separate. Preserve pinned model hashes,
  offline settings, worker isolation and bounded cancellation. Preserve the selected
  `ADIX_DATA_DIR`/data-root contract (current source also supports workspace `.adix_data`,
  with platform defaults when absent). Keep private runtime out of Git, release payloads
  and handoffs. Do not reset, relocate or copy it as part of an unrelated repair.
- Read relevant code/tests before editing. Run checks appropriate to the change and record
  actual outcomes. Synthetic speech checks do not establish real microphone accuracy or
  owner verification. No mock completion/progress claims.
- Keep credentials, personal documents, microphone recordings and biometric profiles out
  of project handoffs. Record paths and setup state instead of private contents.
- Before stopping and after each completed implementation unit, update
  `docs/PROJECT-HANDOFF.md` with changed files, verified results, unfinished work, failures
  and the exact next action. Update `docs/IMPLEMENTATION-STATUS.md` for shipped checkpoints.
  Do this during work, not only in a final chat reply: an account limit may interrupt a turn.
- Handoff is file-based continuity. It does not transfer chat history, bypass limits, switch
  accounts automatically or make an interrupted side effect safe to replay.

## Optional local CodexSaver worker

CodexSaver is installed with existing Ollama `qwen3.5:4b`; only
`delegate_work_packet` is enabled. Use it when a bounded explanation/docs task
benefits from local delegation. Always provide an explicit workspace. For research,
use `delegation_level="research"`, `forbidden_paths=["*"]` and no allowed commands.
For patches, use a minimal scratch workspace with explicit allowed files/checks;
upstream copies the entire workspace for checks. Review returned patches in Codex.
Do not enable v1/Pi tools or paid/cloud fallback. See `docs/CODEXSAVER-SETUP.md`.

## Verification commands (PowerShell, workspace root)

```powershell
.venv/Scripts/python.exe -m pytest backend/tests -q
.venv/Scripts/python.exe -m ruff check backend
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

Start source mode with `Start-ADIX.cmd`, or `.venv/Scripts/python.exe scripts/run.py
--no-browser`. A source launcher is not an installer or login-startup integration.
