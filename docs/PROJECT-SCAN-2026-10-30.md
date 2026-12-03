# ADIX/ADEX current-source audit — 30 October 2026

This is an audit of the existing checkout, not an implementation checkpoint.
No production code, saved settings, credentials, personal documents, recordings,
biometric profiles, Docker images or running application state were changed.
Only test-generated output and audit/continuity notes were written.

## Scope and current architecture

Inspected the project structure, latest handoff/status, requirements/enterprise
execution guide, backend/frontend integration paths, worker profiles, native host,
packaging and current tests. Inventory covered687 nonignored project files outside
the excluded dependency/model/private-runtime/generated directories. Core code
groups include170 backend modules,51 frontend source files, Rust desktop host,
packaging and21 project scripts. This is not a claim that every possible defect
or every runtime/provider/device has been exercised.

- Existing FastAPI/Python backend and React19/TypeScript/Vite frontend remain.
- SQLite task/spec/history and guarded workspace publication, bounded agent loop,
  provider routing, owner diagnostics, speech/persona modules and isolated worker
  infrastructure are present.
- New30October source adds CV parsing, supplied-RFP matching/proposal UI, Virtual
  Office roster/campus, deal badges and proposal-to-prototype buttons.
- Rust/Tauri native lifecycle and older native/installer artifacts exist. Current
  packaging still distributes source plus development prerequisites.
- Latest handoff's end-to-end shipped language exceeds what the normal production
  admission path and saved browser evidence establish. Old capability inventory
  also lags new source: it still describes Virtual Office as absent/planned.

## Fresh verification

| Check | Observed result |
|---|---|
| Isolated complete backend suite |2190passed,2failed,139.62seconds; existing AnyIO rewrite warning |
| Complete frontend suite |298passed across41files,12.15seconds |
| Packaging unit suite |20passed,11.91seconds |
| Strict TypeScript, no output emission |Passed |
| Backend Ruff |Passed |
| Current static-source worker pin/configuration |Valid/ready configuration; not a production authority grant |
| Current browser worker pin |Rejected: worker_browser_pin_source_mismatch |
| Saved actual browser fixture report |passed=false, zero completed cases, source_worker_failed |

Commands used:

```powershell
.venv/Scripts/python.exe scripts/test-backend-isolated.py
.venv/Scripts/python.exe -m ruff check backend
npm.cmd --prefix frontend test
.venv/Scripts/python.exe -m pytest packaging/tests -q
frontend/node_modules/.bin/tsc.cmd --noEmit --incremental false -p frontend/tsconfig.json
```

Logs: ignored `.superpowers/audit-2026-10-30-{backend,frontend,packaging,typescript,ruff}.log`.
No production build overwrote the served frontend. No microphone, real cloud model,
browser runtime, live project build, external sending or installation was exercised
during this audit. Passing mocked/unit tests is not live workflow acceptance.

## Concrete integration defects and policy mismatches

1. **CV/proposal cloud integration is disconnected.** Runtime initializes
   `app.state.ai_router` at `backend/adix/app.py:296`, but new endpoints at2056/2091
   retrieve `app.state.model_router`, with no assignment found. They passNone and
   use deterministic fallback. Furthermore `owner/cv_parser.py:103` and
   `owner/proposal_generator.py:252` read response.content, whereas actual
   `ai/provider_interface.py:78` declares ProviderResponse.text. A bounded public
   fake-router reproduction using that actual response class confirmed both
   discard the cloud response even after a router is supplied. Their new unit
   mocks use content, so do not cover this real contract.

2. **Access policy has two fresh suite failures.**
   `test_command_lock.py:96` expects403 for POST/api/career/match; current code
   returns200. Line102 expects403 for GET/api/career/roles; current code returns200.
   `owner/access.py` now deliberately places them in available setup/read lists.
   Decide/document intended authorization, then align routes and regressions.
   This mismatch alone does not prove an exploit or justify removing security.

3. **Normal proposal-to-Auto-Build admission is incomplete.**
   `frontend/src/api.ts:287` calls POST/api/projects/build; unlike career setup
   routes, this route is locked by `owner/access.py:90` and middleware
   `app.py:431`. Production owner issuance remains unaccepted. Projects ignores
   build errors (`Projects.tsx:180–194`); proposal action catches failure and still
   navigates (`LocalFiles.tsx:2076–2082`). Integrate a legitimate authorized path,
   visible failure and resulting project ID without test-bypass activation.

4. **Preview framing policies conflict with intended iframe navigation.**
   `app.py:445–451` supplies parent frame-src blob: and child frame-ancestors none,
   while `Projects.tsx:516–520` uses an ordinary HTTP preview URL. Middleware
   overwrites the route-specific header. This is a code-derived mismatch; live
   browser rendering was not performed. Keep source isolation and implement a
   compatible explicitly isolated preview/framing policy, then exercise it.

5. **Proposal requirements do not reach a custom implementation.**
   `LocalFiles.tsx:2079` passes job title/company/quote boilerplate rather than
   full RFP/acceptance criteria. `builders/web.py:30–52` selects predefined
   calculator/todo/showcase templates. Custom API, database, authentication and
   business logic generation/verification are not established by that action.
   Raw title/prompt HTML interpolation also needs a safe customization review.

6. **Proposal/deal state is not a durable agency workflow.** Proposal body lives
   in component state (`LocalFiles.tsx:1428–1455`); navigation unmounts Career.
   Dispatch stores only a few metadata fields, so returning from Office cannot
   reconstruct the complete proposal. The handoff's claimed full-proposal review
   shortcut was not found in current VirtualOffice source.

## Capability work still required

| Area | Present | Remaining |
|---|---|---|
| Voice/personas | Mode-aware STT/TTS, ADEX/MIMI activation and diagnostic workflows | Actual Bengali/English male/female listening acceptance, accurate short/code-switched recognition, measured stage latency and robust failure/Stop trials |
| Owner authorization | Enrollment, backend-owned evidence composition, scoped authority registry | Accepted per-utterance issuer and real owner/non-owner/replay checks; review.authorization_ready remainsFalse at owner/evidence_pipeline.py32 |
| Agentic execution | Bounded planner/tool/observation/verifier loop, durable task metadata, leases and Stop | Normal authorized intake/resume into the loop; /api/requests still creates legacy mode at app.py826 |
| Virtual Office | Real visual navigation, filters, zoom/pan, rooms and inspection drawers | Real worker registry, durable events/replay/heartbeat, actual task/status/cost bindings, stale/offline states |
| Sales dispatch | localStorage metadata and synthetic storage event | Actual backend task dispatch, scoped worker assignment and durable inter-department handoff |
| Browser verification | Separate constrained image/profile/protocol/session and fixed probe qualification | Finish startup diagnostics, rebuild/repin/requalify current bytes; real sandbox/interaction/good/defect/repair/hang/cancel acceptance |
| Web/game delivery | Template scaffolds, source inspector, viewport controls and static evidence | Accepted preview origin, real requested behavior tests, bounded repair and inspectable source/test/artifact exports for varied briefs |
| Company budgets | Basic daily/token checks and audio reservations | Unknown price must not count as0; atomic task/dollar reservations and concurrency-safe spend accounting |
| External actions | Individual tool/source implementations and local drafts | Durable exact-payload destination approval, expiry, one-use consumption and unknown-outcome reconciliation before sending/deploying/delivering |
| Windows release | Native lifecycle/mutex/JobObject, old EXEs/installer/source ZIP | Current-source portable runtime/package/manifest, onboarding and clean Windows10/11 install/start/close/upgrade/recovery acceptance |
| Android/iOS | Android scaffold/toolchain/debug build code; iOS scaffolding/explicit unavailable states | Actual APK/device permission/runtime checks; owned WSL lifecycle, SDK/signing/physical-device iOS acceptance |
| Career/media | Supplied CV/RFP analysis, curated/static-page matching, bounded FFmpeg transforms | Real authorized source coverage and end-to-end quality acceptance; JS-only career sites and broad generative editing remain unsupported |
| Office performance/accessibility | Extensive SVG/CSS interaction | Reduced-motion integration, keyboard/mobile flow tests, hidden-view pause and measured CPU/GPU/rendering behavior |
| Documentation/release traceability | Multiple plans and historical result reports | One current capability inventory tied to source hashes; historical1832 count and old installer cannot certify current source |

Virtual Office details: its state parameter is unused (`VirtualOffice.tsx:1543`),
departments/work status are static definitions (`:35–458`), and badges read browser
localStorage (`:1560–1620`). `LocalFiles.tsx:1457–1474` performs that dispatch without
a backend worker request. Displayed checks/performance/model/account labels are
not live telemetry. This does not diminish the UI implementation; backend operation
and measured evidence must be connected before calling it a working swarm.

Preview compatibility also remains: games/Todo read localStorage while the current
preview has opaque sandbox origin; calculator uses Function(...) under CSP without
unsafe-eval. Fix compatibility through proper isolation, not a broad CSP relaxation.

Release details: `desktop/tauri.conf.json` sets bundle.active=false;
`desktop/src/main.rs:201–238` finds the checkout's venv; source installer instructions
at `packaging/build_installer.py:133–134` require Python/Node. Existing28October
installer/native artifacts are real, but the staged payload differs from current
app/LocalFiles and lacks the new proposal/VirtualOffice sources. Native lifecycle
and optional autostart source already exist; they should not be described as absent.

## Recommended execution order

1. Reconcile authorization policy/tests and fix router/actual-response integration.
2. Make supplied brief→durable proposal→authorized build preserve scope, surface
   errors and select the correct project. Demonstrate the normal production path.
3. Finish owner/voice acceptance and bounded browser/preview verification. Require
   observed runtime evidence before completed/delivered labels.
4. Connect real backend tasks/events to the Office; start with a small bounded
   coordinator/engineer/verifier workflow, then extend departments.
5. Add durable approvals, real usage/cost reservations and recovery; exercise three
   varied briefs including failure and cancellation before wider client operation.
6. Package that accepted source into the current standalone Windows application,
   then expand mobile/media and measured multi-project operation.

No percentages or delivery-time promises are inferred from UI count or test count.
The project has substantial assistant/agentic infrastructure and a new agency UI;
it is not yet an accepted fully autonomous Windows agency application.
