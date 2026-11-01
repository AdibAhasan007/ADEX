# ADEX decision ledger

Updated: 28 October 2026, Asia/Dhaka. User approved step-by-step execution of the
enterprise guide and foundation plan. This ledger reconciles older project rules;
it does not itself change saved runtime settings or authorize external actions.

## Accepted direction

| ID | Decision | Meaning for implementation |
|---|---|---|
| D01 | Continue the existing Windows application | Preserve React/FastAPI/SQLite/Tauri, current user data and Antigravity work. Keep `adix` API/package/database compatibility while ADEX is enterprise branding. |
| D02 | Cloud-first enterprise profile | Use the configured cloud provider for enterprise reasoning/STT/TTS after explicit configuration/consent. Preserve current saved settings; do not silently migrate the user's selected mode. Local-only remains an explicitly selected profile. |
| D03 | Enforce modes throughout every pipeline | Cloud-only cannot invoke local LLM, Whisper or local TTS as fallback; local-only cannot upload data to cloud. Fallback needs explicit configuration, remaining deadline and budget. Lightweight owner verification, encryption, microphone I/O and Stop remain local control-plane functions. |
| D04 | Two bilingual personas | ADEX uses a male voice and MIMI a female voice in Bengali and English. Current cloud mapping is Puck/Aoede; availability/quality require actual provider checks and auditions. Preserve Puck/Tapan and Heart/Rashmi assets/preferences as explicitly labelled local profiles. |
| D05 | Backend-owned owner authorization remains required | Every new routine spoken instruction/dictation chunk needs independent owner evidence bound to the audio, transcript/action, profile revision, expiry and cancellation context. A token, typed text or client score is not speaker identity. |
| D06 | Production test bypass is a defect | Existing launcher flags do not establish owner readiness. Remove them in the authorization unit while preserving setup/recovery; never call a bypassed conversation an owner-verified acceptance result. |
| D07 | Preserve selected private storage | Current source supports `ADIX_DATA_DIR`, workspace `.adix_data`, then platform defaults. Do not relocate/reset these during foundation repair. Keep `.adix_data` out of Git, packages and handoffs. Installed-data migration is a separately tested release contract. |
| D08 | Bounded task authority | A planner cannot grant itself authority. Persist execution policy/scope/acceptance metadata; mint actual authority at the trusted backend boundary and revalidate it before effects. Resume does not renew authority automatically. |
| D09 | Explicit external effects | Draft proposals, email, invoices, contracts and deployments for review. Sending/publishing/deployment needs authorization for the exact action, target and payload. Human performs financial charges, transfers and withdrawals; an approval record is not a standing payment mandate. |
| D10 | No unbounded spending or hidden cloud use | Credentials alone do not authorize unlimited consumption. Add per-task/daily request/token/cost controls and reservations. Unknown prices stay unknown; no paid provider/model substitution without configured permission. No promise of unlimited free cloud access. |
| D11 | One useful workflow before department scale | Start with a supplied client brief, scope/proposal draft, bounded web work package, actual verification, preview/export and delivery/invoice drafts. Lead collection and background outreach are not defaults. |
| D12 | Virtual Office reflects actual operations | Separate navigation tab, with persisted worker/task/approval state and stale/offline handling. No synthetic work/cost/progress. Main Assistant layout stays focused. |
| D13 | Departments are logical roles | Start with coordinator, engineer, verifier and operations drafts; one active execution worker initially. Expand capabilities and concurrency only after isolation, quota and recovery checks. |
| D14 | Treat generated/client code as untrusted | A project folder and timeout are not a sandbox. Use trusted templates/allowlisted checks until a real constrained build worker passes acceptance; never expose host secrets or an unrestricted shell. |
| D15 | Preserve proof standards | Source present, mocked tests, live integration and release acceptance are different states. A filename or a model saying done cannot establish completion. Record actual checks/limitations, not revenue/latency/CPU guarantees. |

## Superseded assumptions and retained compatibility

- Older local-first-only instructions are superseded as the enterprise target by
  the user-approved cloud-first guide. Existing local settings/assets are retained;
  this documentation update does not enable a cloud request or paid service.
- The old four-voice local configuration is not the active cloud mapping. Do not
  rename or remove those assets to make the labels look consistent. The speech
  routing unit must make engine/voice identity explicit and truthful.
- Historical claims that Virtual Office, a 25-department swarm or clean-Windows
  release acceptance are shipped are not supported by the current source/evidence.
- The existing production bypass and automatic local fallbacks are recorded defects,
  not exceptions to D03/D05. Current behavior must not be mistaken for target policy.

## Decisions required at the relevant future release gate

These do not block isolated foundation implementation:

- Exact installed data directory/migration and backup behavior, preserving existing
  encrypted data; no copying a developer profile onto another Windows account.
- Actual provider/model availability, quota and the user's allowed spending limits;
  never infer these from a model name or API-key presence.
- Independent real owner/non-owner/replay acceptance and calibrated identity policy.
- The constrained build environment before arbitrary generated/client scripts run.
- Per-integration authority for client code, content, external sending and deployment.

Implementation plan:
`docs/superpowers/plans/2026-10-28-adex-foundation-first-release.md`.
Evidence: `docs/ADEX-CAPABILITIES.md`; execution: `docs/ADEX-FOUNDATION-EXECUTION.md`.
