# Fixed public worker qualification

29 October2026, Asia/Dhaka. Implements the next source/runtime unit on the existing
Windows ADIX application. **All six bounded public qualification checks passed.**
This qualifies the fixed image/configuration below, not arbitrary client execution,
production owner authority, browser behavior or an installed ADIX EXE.

## Actual live results

| Check | Actual evidence |
|---|---|
| Filesystem | Non-root UID65532, read-only root observed through statvfs, writable disposable /work,64MiB tmpfs reaches ENOSPC, fixed host/socket paths absent. |
| Host secrets | No host mounts or Docker socket; container environment matches the pinned public image. Synthetic process-only sentinel was not inherited. No real secret was read or tested. |
| Network | Parent inspected network=none; image saw only loopback and numeric TEST-NET connection returned ENETUNREACH101. |
| Resources | PID64 limit blocked after62 controlled sleep children;1CPU quota100000/100000 yielded20 throttle events;512MiB memory caused OOMKilled/exit137. Swap limit equals memory limit. |
| Timeout | Fixed60-second sleep exceeded1.5-second parent deadline; the owned running container was removed and absence verified. |
| Cleanup | Every trial's exact labelled container removed; fresh disposable instance could not see the earlier marker. Successful daemon listing confirmed absence. |

Nine fixed trials cover those six groups. Additional running-probe double-cancel
was observed on the daemon, raised cancellation, removed its container and verified
absence. At final inspection **zero owned qualification containers remained**.
Machine-readable evidence: `ADEX-PUBLIC-WORKER-QUALIFICATION-2026-10-29.json`.

First cancellation trial exposed a real race: a retiring attach CLI still owned
the transport, so immediate daemon cleanup returned busy and left a pending journal.
Only that exact image/name/label-matched container was manually removed; a successful
exact-name listing confirmed absence, and the failure record was preserved. Root
reproduced a focused RED, added bounded ownership-release retry within the24-second
cleanup deadline, then28 controller tests and the actual double-cancel passed.
The full nine fixed live trials were rerun successfully after that fix.

## Exact image and boundary

Official Python Linux/amd64 manifest was resolved and its bytes SHA256 verified
before pulling. Immutable base:
`docker.io/library/python@sha256:623674a14ef93d052bb9b0de4dbf5f28eb578a35263838941cc8aa43213c1487`.
Actual fixed image:
`sha256:0a3be4d75ba108eef6ecd3617f5a579ea959fc7143a84392b3c1ffa56110f354`.
Build context contains only the reviewed Dockerfile/probe script/ignore metadata;
no RUN/package download/client source. No Git build provenance or private root
folder was uploaded. LF attributes preserve the executable shebang.

Policy: non-root65532, no network/host mounts/devices/ports, read-only root, default
seccomp retained, capabilities dropped, no-new-privileges,64 PIDs,512MiB memory/no
swap,1CPU and bounded noexec/nosuid/nodev tmpfs. This follows Docker's
[resource semantics](https://docs.docker.com/engine/containers/resource_constraints/)
and Linux [cgroup v2 counters](https://docs.kernel.org/admin-guide/cgroup-v2.html).
Observed kernel enforcement is separate from inspect configuration; both were used.

Docker Desktop4.97.0/server29.9.2 local Linux engine and cgroup v2 were observed.
Containers share the Desktop VM/kernel. These fixed probes do not prove resistance
to all kernel/container escapes, malicious native code or every future build image.

## Source architecture

- `build_worker/image/{Dockerfile,probe_worker.py,.dockerignore,.gitattributes}`:
  fixed JSON-only protocol, bounded input/output, Linux UID/image/cgroup/rootfs guard,
  nine allowlisted benign probes. No commands, paths, environment or source inputs.
  Pure protocol tests mock effects; no probe executed on the Windows host.
- `source_pin.py` and `image.lock.json`: exact image/base/protocol plus three source
  byte hashes; unknown fields, duplicate keys, indirect/oversized files and stale
  sources fail safely. A source/image change needs a new pin and qualification.
- `transport.py`: fixed local pipe, filtered environment/empty CLI config/cwd,
  bounded streams/stdin/deadline, hidden owned CLI and retained cleanup. No pull,
  build, shell, remote context or arbitrary run/exec command in this transport.
- `qualification.py`: journals random IDs before create, independently validates
  image/container identity and policy before start, checks fixed evidence, owns
  exact-ID daemon removal and successful absence verification. Ambiguous create or
  failed cleanup retains its journal and prevents proceeding. No prune/global stop.
- `scripts/qualify-build-worker.py`: explicit operator CLI only. `app.py` passively
  loads the validated source pin for existing metadata inspection; no run API/tool,
  acceptance toggle, owner bypass or task grant was added.

Actual pinned WorkerReadiness now reports **image_pinned=true**, metadata passed,
**isolation_unaccepted**, **execution_allowed=false**, acceptance=not_run. Settings
remains a production-admission prerequisite view; it does not import this public
qualification report as authority. The report is data, not an execution grant.

## Reproduce using public fixtures only

Docker Desktop must already be running with this exact reviewed image locally.
The commands do not start a daemon, pull an image, read a client project or select
a cloud account. Run from the existing workspace root:

```powershell
.venv/Scripts/python.exe scripts/qualify-build-worker.py
.venv/Scripts/python.exe scripts/qualify-build-worker.py --cancellation-check
```

Public journals/logs live under ignored `.superpowers/public-worker-qualification`.
Do not delete an unresolved journal or blindly replay a create operation. If cleanup
is pending, inspect exact image/name/labels and reconcile only that owned container;
daemon unavailability or an empty inspect response is not a cleanup receipt.

## Code checks and limits

Observed REDs: missing image/pin/transport/controller modules, native-kill retention,
actual cancellation cleanup race. Image42, pin49, transport39 and controller28
isolated cases passed; related162pass2.07s predates four added lifecycle regressions.
Initial root formatting errors and two script import-sort findings were corrected.
Final full isolated backend **1615 passed,0 failed115.47s**, one existing AnyIO
rewrite warning; backend and qualification script Ruff pass. Selected14source/
context/test hashes saved in `ADEX-PUBLIC-WORKER-SOURCE-2026-10-29.json`, fingerprint
d85cbb6cf98b08acf534c3dbe0ddb54ae8ed5e9edbe6faf53f5a4289f3ccf23b. No production
source changed after these full checks. Frontend/build/packaging
source is unchanged; previous293frontend/20packaging results remain baseline.

The fresh reviewer failed with workspace credits before review; root self-review
and recorded tests/live trials were used. No fresh independent review pass claimed
and no paid/local model fallback used. Existing data/settings/voice assets/profiles/
recordings/Ollama are preserved. Ordinary microphone/command/dictation stays locked.

## Exact next unit

Design the bounded source-snapshot/build-result protocol and scoped task adapter.
The current image accepts fixed probes only, so a later code/build-capable image
must be reviewed, repinned and requalified. Admit only exact source/criteria/task/
attempt bindings through accepted backend-owned per-utterance authority, and keep
artifact verification/publication in the parent. Do not infer permission from typed
briefs, document review, this report or image availability. Real owner/non-owner/
replay and voice acceptance, isolated preview browser acceptance and clean-Windows
standalone ADIX EXE remain separate gates.
