# ADEX Client briefs document workspace

Updated: 29 October 2026, Asia/Dhaka. Implements the first R3 document unit in the
existing ADIX Windows application. This is not full R3 agency execution or installed
Windows release acceptance. Current checkpoint overrides historical readiness claims.

## What is implemented

Projects now has a separate, lazy **Client briefs** tab alongside the existing
Website, Games, Android and iOS targets. The default target remains Website.
The new workflow accepts supplied Bengali/English text, included/excluded scope,
requested acceptance criteria and assumptions/open questions.

Saving creates a server-assigned brief ID and append-only revision. Each revision
has an exact canonical document SHA256. Editing appends another revision; prior
text and document reviews remain inspectable. A scope review records explicit
confirmation against the current revision and digest. It is not client acceptance,
speaker identity, a TaskSpec source receipt or execution permission.

Proposal preview/export assembles an escaped Markdown draft locally from the saved
fields. The download uses an actual Blob and a server-controlled UUID/revision
filename. No model, build, workspace code generation, sending, payment, price or
delivery promise is inferred. Acceptance criteria remain unverified. Commercial
terms and client acceptance are not separately structured in this document unit.

## Use the source application

1. Start `Start-ADIX.cmd`, or run
   `.venv/Scripts/python.exe scripts/run.py --no-browser` in the workspace root.
2. Use Settings → Security & Owner Verification to verify Windows setup identity.
   This grants temporary document/setup access, not routine voice command authority.
3. Open Projects → Client briefs. Enter a title, supplied client brief, included
   scope and acceptance criteria. Lists accept up to12 items of240 characters each.
4. Click Save brief. Inspect the saved revision. To record document review, tick
   the exact-scope confirmation and click Record scope review.
5. Use Revision history to inspect older read-only versions. Preview proposal draft
   or Download proposal draft uses the selected saved revision.

Save before closing/reloading the application. Unsaved editor state stays only in
the current app session, including navigation to Settings and back. There is no
new localStorage/sessionStorage copy. On an interrupted save/review reply, retry the
same action; the request ID and exact inputs are retained to recover its outcome.
After returning to a pending review, explicitly reconfirm the same scope. Conflicting
edits preserve your text and require inspecting the newer saved version.

## Implementation and preservation

- `backend/adix/agency/briefs.py`: strict bounded documents/request models,
  canonical digests, safe error codes and literal Markdown formatting.
- `backend/adix/agency/repository.py`: additive document, revision, review and
  idempotency tables using the existing Store.path. It never constructs Store,
  resets old data or creates tasks. Atomic transactions reject stale competing edits.
- `backend/adix/agency/routes.py`: exact local document API adapters.
- `backend/adix/app.py`, `owner/access.py`: repository lifetime, private validation
  errors and native setup identity for exact content/list/history/export routes;
  mutations retain existing Origin/CSRF checks. Unknown execute/send routes stay locked.
- `frontend/src/{types.ts,api.ts,App.tsx,views/Projects.tsx}` and
  `components/AgencyBriefPanel.tsx`: shared contracts, lazy navigation, app-session
  draft retention, runtime response guards, explicit review and real file download.
- `backend/tests/test_agency_briefs.py`, `test_agency_brief_api.py`,
  `frontend/tests/{AgencyBriefs,Projects}.test.tsx`: persistence, boundaries, races,
  revisions, proposal safety, navigation and actual retry regressions.

Existing saved settings, task records, assets, private runtime, recordings, profiles,
provider routes, selected voices and external Ollama were not reset, moved or copied.
No new dependency, native installer or application replacement was introduced.
The touched web/game evidence rows now say **Source draft** and **Not exercised**
instead of inferring runtime verification from generated files alone.

## Preview-origin boundary and compatibility limit

Self-review found existing project previews combined allow-scripts with
allow-same-origin while sharing the private application's origin. The iframe now
uses allow-scripts only. Preview HTML, nested HTML and SVG responses also carry a
CSP sandbox without allow-same-origin, connect-src 'none', form-action 'none' and
denied microphone/camera/geolocation. Header enforcement covers direct-tab documents.
Origin:null requests cannot read private brief APIs.

This follows the [MDN iframe sandbox guidance](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)
and [CSP sandbox origin rules](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/sandbox).
Existing restrictive frame-src/frame-ancestors rules were not loosened. No claim
that live project previews now render or execute is made. Opaque-origin documents
cannot use the app-origin localStorage; trusted-template runtime and persistence
need a separately accepted, project-scoped preview boundary. Project source files
and existing storage were not deleted. A folder/iframe timeout is not a constrained
build worker, and no arbitrary client/generated build scripts are admitted here.

Ruling: preserve the private app origin boundary instead of giving preview scripts
access to client documents. Cost: same-origin-dependent preview behavior/storage is
unaccepted until an isolated project runtime is implemented and browser-verified.

## Verification ledger

Observed RED before implementation/fixes: missing repository/component,10 document
API failures, invalid control/session-state cases, false web/game verification
claims,3 missing preview-header cases and2 interrupted-request lifecycle cases.

Latest focused evidence:16 repository tests; related63 backend tests8.79s before
preview coverage,53 preview/builder/lock tests8.51s; final20 frontend tests across
AgencyBriefs/Projects2.04s. The lifecycle failures were reproduced before the fixes.

Full frozen-source verification: **1383 backend passed,0 failed99.27s** (one
existing AnyIO rewrite warning), **278 frontend passed/38files8.40s**, strict
TypeScript/Vite1603modules328ms, Ruff pass and **20 packaging passed7.67s**.
AgencyBriefPanel is lazy12.74kB; main chunk497.22kB. Logs are kept under
`.superpowers/agency-final-{backend,frontend,build,ruff,packaging}.log`. Selected15
source/test hashes are saved in `ADEX-AGENCY-BRIEFS-SOURCE-2026-10-29.json`; no
production source changed after the full checks. Earlier voice/foundation snapshots
are retained as historical evidence, not replaced with this unit's hash manifest.

All backend runs use `scripts/test-backend-isolated.py`, which redirects data and
blocks real network/native effects. Tests use synthetic public fixtures, temporary
databases and explicit model/native identity doubles. No live cloud, microphone,
owner accuracy, actual provider voice, browser viewport or clean-Windows installed
acceptance follows from these results. Browser rendering remains unverified after
the prior Work-settings browser restriction; no alternate bypass was used.

Two bounded implementation workers hit workspace credits before writing files;
root inspected actual files and implemented all code. Initial read-only recon
completed. Final source review is root self-review; a fresh independent review is
not claimed. No paid/cloud fallback was used.

## Exact next work

1. Finish the user-operated ADEX/MIMI public auditions and calibrated real
   owner/non-owner/replay acceptance in the existing voice checklist. Routine
   microphone, command intake and dictation remain locked until an accepted
   backend-owned per-utterance issuer is integrated.
2. Specify/prove the R3 constrained build environment before executing arbitrary
   generated/client scripts: disposable execution state, filesystem boundary, no
   host secrets, controlled network and enforced time/resource limits. A cloud
   worker also needs explicit source-upload consent and a configured spending cap.
3. Bind any later brief-to-task flow to fresh authorized utterance provenance and
   exact reviewed revision. Document review alone must never create this authority.
   Add checked artifacts/evidence and explicit external-delivery approval separately.
4. Accept the isolated preview runtime in a real browser, then progress the Windows
   packaged release gates. Full agency/swarm and standalone EXE readiness are open.
