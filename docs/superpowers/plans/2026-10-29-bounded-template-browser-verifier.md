# Bounded trusted-template browser verifier implementation plan

> Agentic workers: execute this finite unit with TDD, disjoint file ownership and
> final review. User authorized the announced next browser-verification unit and
> delegated routine implementation choices; do not request repeated plan approval.

**Goal:** Actually exercise the existing public showcase and Snake templates in a
separate constrained browser worker, with scoped parent reports and truthful named
behavior evidence. No arbitrary client source/package scripts or intake unlock.

**Architecture:** Separate browser-template-v1 image/profile/protocol/qualification;
reuse bounded source contracts and exact owned CLI/container cleanup. Only exact
public catalog snapshots execute. Distinct behavior result/criteria preserve static
verification semantics. Existing app preview origin/CSP stays unchanged.

**Stack:** Existing Python backend, approved Docker Desktop Linux, pinned official
Playwright Python1.64.0 Linux/amd64 base and hash-pinned offline Linux wheels.

**Spec:** Current PROJECT-HANDOFF.md exact-next unit and28October execution guideR3.

## Decisions and constraints

- Keep the dirty current checkout; no reset/stage/commit/push/private data movement.
- Host browser/cache/IAB settings are not used or bypassed. This implements the
  product's explicitly requested constrained worker using public fixed fixtures.
- Considered host Playwright (rejected: host/private-origin exposure), static-only
  checks (already shipped, cannot prove interaction), separate pinned container
  (selected: explicit boundary/cleanup and behavior evidence).
- Only exact three-file showcase/Snake public catalog snapshots admit. All HTML,
  CSS and JS hashes must match; template titles/prompts currently interpolate HTML,
  so JS-only trust is insufficient. Unknown customization fails before runtime.
- Known diagnostic variants replace JS with one fixed missing-handler or bounded
  parent-timeout fixture; production adapter admits normal catalog bytes only.
- No model repair. Repair budget: at most one explicit restoration of a public
  diagnostic fixture to its exact trusted catalog bytes and one observed rerun.
- Separate limits:1CPU,1GiB RAM/no swap,256PIDs, readonly root, UID65532, dropped
  capabilities/no-new-privileges, networknone, no host mounts/ports/devices, private
  IPC64MiB shared memory, /work64MiB and/tmp64MiB noexec/nosuid/nodev. Requalify all
  six boundary groups under these limits; old image reports cannot qualify it.
- Explicit chromium_sandbox=True. Vendor officialv1.64.0 seccomp profile, remove
  comments/empty optional fields only, preserve allow/deny semantics and pin bytes;
  compact inline7865bytes fits existing8192arg limit. No root/no-sandbox/SYS_ADMIN/
  hostIPC/unconfined fallback. Require actual chrome://sandbox namespace+BPF proof.
- Official Linux/amd64 base manifest bytes SHA verified07c5362a4512ffca347cc5d1a888ff5e6375ff6b9314e97813effcc0fc7d5593;
  tag index response header/body differed, so index header is not used as byte proof.
  Only platform manifest digest is used. Public base ~1.03GB compressed; no private
  upload, daemon install/restart, cloud account, paid service or local model call.
- New backend/mic/owner authority remains locked. Synthetic owner fixture is test
  evidence only. Browser success does not establish opaque embedded-preview behavior.

## Review focus

Unknown/modified HTML must reject before browser; revoked/changed source must not
publish; false interaction/sandbox evidence must not become completion; failed or
cancelled cleanup must surface Stop failure; renderer hangs/external requests must
not escape deadline/network or retain ownership silently.

## Task1: Pure browser contracts and public catalog (worker1)

Own only build_worker/browser_contracts.py, browser_image/templates.json and
tests/test_browser_contracts.py. Generate catalog through actual WebBuilder and
GameBuilder using recording manager, fixed public title/prompt, no fs/native effects.
Catalog schema1: profiles showcase_v1/snake_v1 -> SourceSnapshot.to_dict().
Expose load_catalog(raw)->dict, catalog_snapshot(catalog,profile,variant='normal')
->SourceSnapshot; variants normal/missing_handler/hang fixed JS bytes only.
BrowserRequest frozen wraps .audit:AuditRequest,.profile,.variant, .run_id,.to_dict(),
.to_bytes(); make_browser_request(audit,profile,variant,catalog), parse_browser_request
(raw,catalog), validate_browser_result(raw,request). Exact request schema1/kind
template_browser_verify/profile/variant/audit. Audit target web/showcase or game/snake.
Exact result schema1/kind template_browser_result/run_id/binding/profile/variant/
snapshot_sha256/artifact_digests/checks/browser_version/verified/verification_level/
runtime_exercised. checks exact sandbox,desktop_layout,mobile_layout,primary_action,
secondary_action,no_page_errors,no_unexpected_requests boolean. verified=all checks,
level browser_template_v1, runtime_exercised True. Strict version dotted digits,
exact bindings/hashes/fields/bounds/duplicate rejection; source result remains separate.
- [ ] Missing-module/schema/hash/catalog/variant/result RED, pure implementation,
  scoped isolated tests/Ruff; release. No real browser/native call.

## Task2: Separate browser image (worker2)

Own browser_image/{Dockerfile,browser_worker.py,browser_probes.py,.dockerignore,
.gitattributes} and tests/test_template_browser_worker.py. Uses Task1 interfaces.
Image /usr/bin/python3 -I protected imports /opt/adix-browser, UID65532, /work,
/usr/local/bin/adex-worker, protocol browser-template-v1, fixed HOME/tmp/no bytecode.
Stage exactly reviewed source/catalog/seccomp/requirements/runtime lock+3public
wheels. Offline hash-required pip install during build only, no project build.
Browser probes fork old public source into separate pinned file with new1GiB/256
guards, bounded262child PID trial andOOM max40x32MiB; old source unchanged.
Guard before stdin/imports. Exact nine public probes or strict browser request only.
Serve snapshot in memory via route.fulfill at fixed https://adix-template.invalid/;
all other requests abort/count, serviceworkers/downloads/devices denied; fresh
contexts, CSP constrained to this origin, no unsafe-eval. No source fs writes.
Launch matching Chromium/channelchromium with sandboxTrue, prove namespace+BPF via
internal sandbox page first, bounded selectors/error collection/cleanup.
Showcase: desktop tab2 changes panel/active, mobile menu toggles; Snake: Start hides
overlay and canvas bytes change. Layout checks desktop1280x800/mobile390x844 no
horizontal overflow. No arbitrary supplied selectors/evaluate scripts.
- [ ] Hostguard/sandbox/route/result/known actions RED; fixture browser tests/Ruff.
  No actual image/runtime until root reviews; release fixed LF files.

## Task3: Separate policy/pin (worker3)

Own browser_policy.py, browser_pin.py and tests/test_browser_policy.py,
test_browser_pin.py. Immutable BrowserPolicy(image_id,seccomp_json) with exact new
limits above and strict pinned default-deny seccomp semantics; inline only, no path.
BrowserPin image/base/context hashes, protocol browser-template-v1, .as_dict();
load_browser_pin(directory=None) validates fixed browser-image.lock.json and current
context files; qualification_ready validates exact current pin/policy hash/sixchecks/
nine unique cleaned runs/0owned/config-only. No subprocess/owner approval.
Root writes runtime.lock.json, requirements.txt and seccomp.json public metadata.
Context hash names Dockerfile,browser_worker.py,browser_probes.py,.dockerignore,
browser_contracts.py,source_contracts.py,templates.json,seccomp.json,requirements.txt,
runtime.lock.json (paths fixed; current catalog262144bound, other65536).
- [ ] RED strict current-source/config/protocol/resources/false-authority cases,
  implement tests/Ruff; release. No actual pin fabricated or runtime operation.

## Root: lifecycle, scoped integration and actual qualification

- [ ] Minimal default-preserving QualificationRunner hooks for new image/container/
  evidence validator and memory expectation; subclass browser runner with separate
  policy. Own tests prove old behavior unchanged/new actual limits checked.
- [ ] BrowserSession strict request/result+context checks and exact owned cleanup,
  browser adapter reuse source read/authority/cancel guards. New dedicated gateway
  tool verify_template_behavior and named browser criteria; no static promotion.
  App lazy lifetime/Stop and explicit isolated API fixture boundary.
- [ ] Trusted offline image setup helper downloads only exact public version/digest/
  wheel SHA, bounded owned build; pin actual image. Requalify9trials/sixgroups,
  running cancel; public showcase/Snake good, missing-handler false, one predefined
  restoration/rerun, unknown hash rejection, hang/cancel cleanup. Sandbox must be
  observed; unsupported sandbox fails safely without weakening policy.
- [ ] Fresh read-only review, observed fixes, full isolated backend/Ruff; no frontend
  change required. Save exact evidence/hash snapshot/report/limits, update handoff/
  implementation status/capability inventory/README during work and before stop.
