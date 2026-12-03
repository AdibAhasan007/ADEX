# Bounded source snapshot and scoped audit adapter plan

User approved the announced next source/build-protocol/task-adapter step. Continue
the existing dirty checkout, no reset/stage/commit/push/private data movement.

**Goal:** Pass an immutable authorized web/game source snapshot to a separate
requalified static-audit image, bind its result to task+attempt+source hashes, and
publish a parent-verified structural report through the existing verify_project
gateway. Project JavaScript/Python is data only; no imports/eval/build scripts.

**Architecture:** Pure stdlib source_contracts shared with the isolated image;
separate source-audit image/lock preserves the v1 public-probe profile. Existing
owned lifecycle reused for cleanup, with a dedicated bounded source session.
Agent adapter revalidates live authority/current bytes after awaits and before
single-report publication. Normal owner/mic/command lock stays; no new run API.

Ruling: first protocol operation is static web/game structure, not arbitrary code
build. Existing criteria are structural and owner issuer is unaccepted; adding a
code-running worker now would exceed those verified boundaries. Cost: browser,
JavaScript correctness and arbitrary package builds remain unimplemented/unaccepted.

## Task1: Pure contracts (worker ownership ONLY)

Create backend/adix/build_worker/source_contracts.py and
backend/tests/test_source_contracts.py, no other edits. Stdlib only; no filesystem,
subprocess, environment or ADIX imports. Safe SourceContractError.code.

Public interfaces: canonical(value)->bytes (sorted compact ensure_ascii=False JSON),
valid_path(value)->str, create_snapshot(files:dict[str,bytes])->SourceSnapshot,
parse_request(raw:bytes)->AuditRequest, make_request(run_id,binding,target,snapshot)
->AuditRequest, validate_result(raw:bytes,request:AuditRequest)->dict,
declared_paths(index:bytes)->tuple[str,...], audit_snapshot(snapshot,target)->dict.
Frozen SourceSnapshot has .files tuple and .sha256, .to_dict(); each frozen
SourceFile path,content_base64,sha256,size_bytes and .data()->bytes. Frozen
AuditRequest .run_id,.binding,.target,.snapshot,.to_dict(),.to_bytes(). Binding may
be stored canonical immutable pairs, but .to_dict()['binding'] returns exact dict.

Snapshot:1..16 files, each1..32768 raw bytes, total≤131072, strict UTF8 (no NUL or
unsupported controls exceptCR/LF/tab), HTML/JS/CSS only, canonical ASCII relative
posix path≤200, components≤80, no backslash/absolute/dot/hidden/ADS/percent/space/
Windows device/trailing-dot aliases; casefold unique. Index.html mandatory. Paths
sort ordinal. Wire snapshot exactly {files:[{path,content_base64,sha256,size_bytes}],
sha256}. SHA256 over canonical {schema_version:1,files:[{path,sha256,size_bytes}]}.
Verify strict base64 (re-encode canonical), exact raw hashes/sizes and no extras.

Request exactly {schema_version:1,kind:'source_audit',run_id:canonicalUUID,target:
web|game,binding:{task_id,project_id,attempt_id,source_request_id,scope_id,goal_sha256,
spec_sha256,cancel_generation,task_generation},snapshot}. task/project1..100 ASCII
alnum_-; attempt/source/scope canonical UUIDs; digest64lower; generations int0..2^31-1
(no bool). Request≤262144 bytes, reject duplicate JSON keys/nonfinite/unknowns.

Result exactly {schema_version:1,kind:'source_audit_result',run_id,binding,target,
snapshot_sha256,artifact_digests:{path:sha256},checks:{valid_document,local_assets,
has_stylesheet,has_javascript,has_canvas},verified:bool,verification_level:'structural',
runtime_exercised:false}. Output≤65536; exact typed fields/hash bindings, verified
must equal valid_document and local_assets and (web or has_canvas+has_javascript).
audit_snapshot pure returns that checks dict; no source/exception echo. Parse only
HTML tags/closing/doctype/nonemptytitle and declared local JS/CSS; no external links
for script/styles. declared_paths includes index.html+declared assets; no fetch/eval.

- [x] RED strict path/bounds/hash/provenance/result mismatch; pure implementation,
  isolated tests/Ruff, release files to root. No real source/host effects.

## Task2: Separate static image (worker ownership ONLY)

Create build_worker/audit_image/{Dockerfile,audit_worker.py,.dockerignore,.gitattributes}
and backend/tests/test_source_audit_worker.py. No other edits or image/runtime calls.
Root staging context copies only Dockerfile/audit_worker.py/.dockerignore plus exact
source_contracts.py and unchanged v1 image/probe_worker.py renamed public_probes.py.
Dockerfile ARG BASE_IMAGE pinned externally, no RUN/ADD/packages, same nonroot/env/
entrypoint/WORKDIR/CMD[] as old image, label org.adix.worker.protocol=source-audit-v1.
COPY contract and public_probes to /usr/local/lib/adix-source-audit/, wrapper to
/usr/local/bin/adex-worker; fixed protected import path. ENV same old public marker
so existing qualification guards work; no new arbitrary environment keys.

Wrapper import-safe pure functions, main checks Linux UID/rootreadonly/cgroup/image
boundary via public_probes._require_image before reading≤262144. If exact v1 probe
request, delegate parse/dispatch unchanged and output preserved; if source request,
parse_request+audit_snapshot only, output exact result contract. No filesystem writes
of project data, source execution or client exception text. Safe error code/exit2,
bounded stdout≤65536, fixed error JSON. Tests never run real probes on host; mock
guard/probe effects and pure public fixture data. Source contract file may be in
progress; coordinate names, do not edit worker1 files.

- [x] RED missing/hostguard/strict request/result; implement fixture tests/Ruff and
  release. Root reviews before separate-image build/qualification.

## Root: session/pin/authority/gateway integration

Create audit_pin.py (separate audit-image.lock.json, schema1/protocolsource-audit-v1,
exact image/base + fixed5context hashes), source_session.py and task_adapter.py;
tests for all. Preserve source_pin.py/v1 image/hash/qualification report unchanged.
DockerTransport gains explicitly bounded input_limit constructor default4096,
max262144; old behavior/tests retained, source session opts in. No new command family.

StaticAuditSession uses new pin plus current owned identity/policy/cleanup machinery;
request only validated AuditRequest and positive qualified static profile. New run
UUID parent-generated, never accepts project paths/commands. Serialize one snapshot
over stdin, validate exact response, inspect exit, verify cleanup BEFORE result is
admitted; cancellation/unknown cleanup prevent any later report/publication.

TaskAdapter.verify(authority,target) requires real AgentAuthority context and
verify_project allowance (already dispatch consumed step), gets immutable task spec
from registry.specification(authority), binds source provenance AND current attempt,
scope/goal/spec/cancel/task generations. Recheck authority before any file read,
before container creation/transfer, after await, and final publication. Read only
index+canonical declared JS/CSS in the bound project, no mkdir/symlink/junction/
hardlink/device/alias/hidden file, bound raw reads with pre/open/post identity checks.
After result, snapshot current files again and compare original bytes/hashes. Recompute
parent inspect_project_structure and require matching structural hashes/checks.

Publish one parent-generated reports/source-audit-<attempt>-<run>.json via existing
publication_scope+authority.publication_guard. Preserve existing result fields and
source-only artifact_digests so CompletionVerifier recomputes the same structure;
return report_path/report_sha256 separately (full output remains gateway sealed).
Do not emit raw source/provider/worker error. False structural result remains false;
no runtime criteria broadened. Selected unavailable worker must fail, no fallback.

ToolGateway optional source_auditor constructor param; verify_project delegates only
when explicitly configured, default parent path unchanged. Root app may configure
only after separate image's exact6qualification+public static positive/fault/cancel
trial; no process/daemon startup. Keep runtime factories' owner intake unaccepted.

- [x] RED adapter forged/revoked/copied/stale authority and file alias/hash races,
  request/result binding/tamper/cleanup failures, guarded report publication.
- [x] Implement typed adapter/session/pin and narrow gateway injection; appropriate
  engine/app lifetime wiring without unrelated backend changes.
- [x] Build separate fixed context from existing public base digest (no private/client
  upload), pin actual image; run6qualification again plus public good/broken/malformed/
  cancelled source snapshots, no ordinary client execution.
- [x] Fresh read-only review if available, observed fixes, full isolated backend/Ruff
  and relevant frontend/build only if changed; save exact current results/limits in
  handoff/status/capabilities/README. No fabricated owner/voice/preview/EXE readiness.

Completed29October2026:1832backendpass112.66s, backend+four scripts Ruffpass;
actual9probe/sixgroup requalification +running double-cancel +6public source cases,
0owned containers remain. Exact evidence/limits: docs/ADEX-SOURCE-AUDIT-2026-10-29.md.
Fresh review findings reproduced/fixed; no final independent re-review after last
cleanup fix. Browser, arbitrary builds and accepted real owner issuance remain gates.
