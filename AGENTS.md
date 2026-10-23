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

- ADIX is Adib's personal Windows assistant: free software/local inference, no required paid
  APIs, subscriptions or trials. Setup downloads are explicit; no silent cloud/model fallback.
- Current languages: Bengali and English only, with Auto preference. Hindi was removed by
  the user. Preserve historical evidence; do not restore Hindi from an old plan/report.
- Approved pairs: male English Puck (`am_puck`), Bengali Tapan; female English Heart
  (`af_heart`), Bengali Rashmi. Preserve user preferences and verified local assets.
- Routine commands and dictation require backend-owned, per-utterance owner verification.
  Until implemented, keep microphone capture off and command intake locked. A browser token,
  typed text or client-provided match score is not speaker identity. Keep physical Stop/mute.
- Building on request includes routine design choices, implementation and appropriate
  verification. Do not ask the user to approve each routine coding step.
- On-demand CV-matched job search is planned; background monitoring and auto-apply are not
  authorized defaults. Website/Android/iOS builders, games/media tools and autostart remain
  requirements, not existing capabilities unless verified in current status.

## Working rules

- Continue this existing implementation; do not scaffold a replacement project or erase
  changes because they are absent from an older plan. No Git repository is currently set up.
- Only one coding assistant should edit this folder at a time. Internal parallel subtasks
  must have non-overlapping file ownership.
- Main backend `.venv` and isolated `Voice/.venv` are separate. Preserve pinned model hashes,
  offline settings, worker isolation and bounded cancellation. Runtime data is under
  `%LOCALAPPDATA%/ADIX`, outside the source folder; do not reset or copy it into handoff files.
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

## Verification commands (PowerShell, workspace root)

```powershell
.venv/Scripts/python.exe -m pytest backend/tests -q
.venv/Scripts/python.exe -m ruff check backend
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
```

Start source mode with `Start-ADIX.cmd`, or `.venv/Scripts/python.exe scripts/run.py
--no-browser`. A source launcher is not an installer or login-startup integration.
