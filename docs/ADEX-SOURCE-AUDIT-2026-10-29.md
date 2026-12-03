# Bounded source snapshot and scoped static audit

29 October2026, Asia/Dhaka. The existing `verify_project` gateway now has a selected,
separately pinned source-as-data worker. Actual public web/game source snapshots
passed through the worker and the parent-verified report path. This checks HTML and
declared assets; JavaScript, package scripts and browser behavior are not executed.

## Actual live evidence

The new image passed all nine fixed probes covering filesystem, host secrets,
network, resources, timeout and cleanup. UID65532, readonly root, bounded temporary
filesystem, no host mounts/socket, networknone, PID64/62children,1CPU throttling,
512MiB OOMKilled/137, parent deadline and exact owned removal were observed again.
A running fixed probe was cancelled twice; cancellation and container absence were
confirmed. These are bounded configuration trials, not a general escape proof.

| Public fixture | Observed result |
|---|---|
| Valid web snapshot | Structural verification true; exact hashes/binding retained; cleanup verified. |
| Valid canvas/game snapshot | Structural verification true; script/canvas presence only, no game execution. |
| Missing-title web snapshot | Worker returned verified=false; no false success. |
| Extra command field | Rejected by exact request contract before runtime/source transfer. |
| Cancel after create, before transfer | Cancellation observed, created container removed, journal cleaned. This was not cancellation during source parsing. |
| Actual gateway/adapter in disposable workspace | Worker request/result, parent recheck, report hash and gateway seal passed; revoked scope denied. Authority was an explicit synthetic test fixture, never a real owner approval. |

Successful final daemon listing showed **zero owned source-audit containers**.
Exact public evidence: `ADEX-SOURCE-AUDIT-2026-10-29.json`. No personal client
project, credentials, recording, profile, model inference or cloud service was used.

## Data and authority flow

1. Existing gateway validates registered owner authority and consumes a bounded step.
2. Adapter revalidates scope before each read; snapshots only `index.html` and its
   canonical declared local JS/CSS. Symlinks, junctions/reparse points, hardlinks,
   private-looking names, unsupported aliases and escaped paths reject.
3. Immutable request binds task/project, original source request, current attempt,
   scope, goal/spec hashes, cancellation/task generations and a fresh run UUID.
4. Parent verifies the qualified exact image and fixed container policy, journals
   ownership, then sends only bounded snapshot bytes over stdin. No host mount,
   project path, shell command or arbitrary environment reaches the worker.
5. Worker parses source as data, emits bounded structural evidence; parent checks
   exact bindings/hashes, recomputes checks and requires verified daemon cleanup.
6. Parent rereads current source, compares its own existing structural verifier,
   then writes one report through scoped publication/revocation guards. Gateway
   seals the complete output. CompletionVerifier retains its existing static
   criteria and requires earlier owned write/scaffold evidence.

Bounds:1–16files,1–32768bytes/file,131072raw bytes total,262144request bytes,
65536response/report bytes. UTF8/canonical base64/exact hashes and strict JSON;
unknown fields, duplicate keys, mismatched attempts and runtime-success claims deny.

## Implementation and compatibility

- `build_worker/source_contracts.py`: pure immutable stdlib protocol, path/hash/
  UTF8/bounds validation and deterministic structural checks; no filesystem/native
  operations. Shared into the image byte-for-byte, LF pinned in Git attributes.
- `audit_image/`: protected wrapper and static parser. Minimal five-file staged
  context includes unchanged old `probe_worker.py` as `public_probes.py`; no build
  RUN, package installation, Git provenance or private workspace context.
- `audit_pin.py`, `audit-image.lock.json`, `audit-qualification.json`: separate
  source-audit-v1 configuration. All five current source hashes and nine successful
  cleaned trials must match. Evidence is configuration, never owner authority.
- `source_session.py`: fixed policy, bounded input/deadline, context checks,
  exact response validation, owned cleanup and retained unresolved journals.
- `task_adapter.py`: scoped read/transfer/publication checks, source freshness,
  Stop/shutdown ownership and parent-created report. Unavailable selected profile
  fails without falling back to a host check.
- `agent/verification.py`: optional guarded immutable-source reader for the selected
  adapter; existing structural parser/default callers and completion criteria stay.
- `agent/tools.py`, `app.py`: optional library injection and selected lazy app
  adapter; no new run API or owner-acceptance toggle. Physical Stop includes it.
- `transport.py`: old4096byte input default retained; explicit static profile can
  choose262144. Fixed local pipe/commands, filtered environment and ownership stay.
- `test-backend-isolated.py`: app wiring fixtures substitute an explicitly labelled
  structural fixture auditor so installing this image cannot make ordinary API
  tests launch Docker. Dedicated adapter/session tests keep real implementation
  with fixture transports. Real public diagnostics use the actual daemon.

Actual image:
`sha256:1082d972d8af6a1f3cf17e44c0d0eee8964abdb90a856a53f8404de9d6304ad8`.
Base remains:
`docker.io/library/python@sha256:623674a14ef93d052bb9b0de4dbf5f28eb578a35263838941cc8aa43213c1487`.
Old public-probe image/source pin remain intact; historical reports are retained.
Installed Docker Desktop/runtime and selected private data root were preserved.

## Bugs found and verification

Initial image failed all nine startup trials because COPY0444 also made the module
directory0444. Stopped exact-owned image metadata confirmed the mode; COPY0555
restored non-root traversal without weakening any guard. Recipe RED passed after
fix, image was rebuilt/repinned and all nine actual trials reran successfully.
The failed record remains in ignored `initial-qualification-failed.json`.

Fresh review found source reads after revocation during session creation/between
files. Two observed REDs led to post-session/per-read authority checks;17adapter
tests passed, including actual Windows hardlink/symlink fixture denial. Reviewer
rechecked that fix. A second review found cancelled cleanup failure could be hidden
by cancellation, causing Stop to return success. Observed session and two adapter
REDs now propagate cleanup failure before cancellation and from physical Stop;
related32tests passed. New app Stop regression requires503 and muted capture.
Worker-produced fields never promote runtime criteria.

After the initial full1831green, root also reproduced a parent-parser reread outside
the adapter's guards. A new optional reader now feeds immutable bytes only after
the same current-source/scope checks; default callers retain existing behavior.
The regression and related parser/gateway/adapter/session/lifecycle55tests passed,
and all six actual public source fixtures reran successfully. Final checks below
supersede the initial1831 run and earlier public fixture UUIDs.

Final full isolated backend: **1832passed,0failed112.66s**; backend and all four
touched operator/isolation scripts passed Ruff. One existing AnyIO pytest rewrite
warning remains.27source/context/test/script hashes are saved in
`ADEX-SOURCE-AUDIT-SOURCE-2026-10-29.json`, fingerprint
`0c9ac3e5dfb9d259b1a3e19ad033b050d458db85ebeee9f362e7f1ddcf009e77`.
No production source changed after full checks. The fresh reviewer identified the
above issues; first fix was rechecked. Follow-on test worker later hit credits;
root completed its test file, observed REDs and verified the final fix. No final
independent re-review or paid/local model fallback is claimed.
Frontend/build/packaging are unchanged; prior293frontend/20packaging remain baseline,
not rerun in this unit. Real microphone, owner/non-owner/replay, voice quality,
browser/preview and clean-Windows standalone EXE acceptance remain separate gates.

## Repeatable operator checks

Use the existing checkout and an already running approved Docker Desktop. These
commands admit fixed public fixtures only; no client source argument is supported.

```powershell
.venv/Scripts/python.exe scripts/build-source-audit-image.py --build
.venv/Scripts/python.exe scripts/qualify-build-worker.py --source-audit-profile
.venv/Scripts/python.exe scripts/qualify-build-worker.py --source-audit-profile --cancellation-check
.venv/Scripts/python.exe scripts/check-source-audit-worker.py --public-fixtures
.venv/Scripts/python.exe scripts/test-backend-isolated.py
.venv/Scripts/python.exe -m ruff check backend scripts/build-source-audit-image.py scripts/check-source-audit-worker.py scripts/qualify-build-worker.py scripts/test-backend-isolated.py
```

Build stages only five fixed reviewed files, never pulls and has a180second setup
deadline. It writes a new immutable pin only after success/current-source check.
A rebuild can invalidate configuration; the exact successful qualification JSON
must be reviewed and copied to fixed `build_worker/audit-qualification.json`, then
`qualification_ready(load_audit_pin())` verified before source use. No route grants
authority from that file. Logs/journals: ignored `.superpowers/source-audit-worker`.
Do not delete unresolved journals or blindly replay creates; reconcile only exact
image/name/label-owned containers. Do not bypass unavailable Docker/browser access.

## Exact next unit

Design a bounded browser verifier for fixed trusted web/game templates: separate
reviewed image/protocol/pin, no app-origin access or host credentials, explicit
behavior criteria, task/attempt/source bindings, bounded repair/cancellation and
parent-verified artifacts. Exercise public good/fault/cancel fixtures before any
client admission. Arbitrary package/client builds remain unimplemented. Production
microphone/command intake stays locked until accepted backend-owned per-utterance
owner issuance; synthetic reviews, typed briefs and these reports cannot unlock it.
