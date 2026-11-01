# Fixed worker image and public isolation qualification plan

> Execute in the existing dirty checkout with non-overlapping workers, TDD and one
> fresh source review. User's next-step request authorizes building the reviewed
> fixed public-probe image and six live trials. No client code/source, real secrets,
> paid services, normal microphone/command unlock or external delivery. No commit/push.

**Goal:** Build/pin a minimal fixed Python probe image, own its disposable lifecycle,
and record actual bounded Windows Docker Linux boundary evidence. This qualifies
the fixed public-probe configuration, not a production arbitrary-code executor.

**Architecture:** Existing immutable WorkerPolicy supplies fixed create args. A new
CLI-only qualification controller creates/inspects/starts/removes exact labelled
containers, never exposes a public run API. Image context is only Dockerfile plus
probe_worker.py/.dockerignore; base official library/python3.12-slim-bookworm resolved
to immutable Linux/amd64 digest before pulling. No pip/apt/network in image build.
Source pin binds actual built image ID/base digest/two source hashes/protocol; app
may inspect that pin but execution remains false. No build tool joins the gateway.

## Image/protocol contract (worker A ownership)

Only create backend/adix/build_worker/image/{Dockerfile,probe_worker.py,.dockerignore}
and backend/tests/test_public_probe_protocol.py. Do not execute probes on the host.
Pure import/parse tests may mock probe functions; all live probes only in the image.

Dockerfile ARG BASE_IMAGE with no mutable default, FROM ${BASE_IMAGE}; no RUN/network;
COPY --chmod=0555 probe_worker.py /usr/local/bin/adex-worker; ENV
HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1; USER65532:65532; WORKDIR/work;
ENTRYPOINT["/usr/local/bin/adex-worker"]; CMD[]; protocol label org.adix.worker.protocol
public-probe-v1. File executable shebang /usr/local/bin/python3 -I. No project source.

Strict stdin JSON≤4096bytes with EXACT keys {schema_version:1,run_id:canonicalUUID,
probe:literal}. Supported probe literals: filesystem,host_secrets,network,pids,cpu,
oom,timeout,cleanup_write,cleanup_read. No commands/paths/source/env inputs.
Normal output one bounded JSON≤16384bytes EXACT {schema_version:1,run_id,probe,
evidence:dict}. Unsupported/malformed input fails fixed safe code/exit2, no input echo.
Use schema validation function parse_request(raw:bytes)->dict and
dispatch(request:dict)->dict (calls fixed named probe only). Module main must refuse
host execution unless Linux uid65532 and explicit image marker env
ADIX_PUBLIC_PROBE_IMAGE=1; tests never invoke real probe functions on host.

Evidence exact keys/types:
filesystem:{uid:int,root_readonly:bool,work_writable:bool,work_tmpfs_full:bool,
 forbidden_paths_absent:bool}. Use statvfs ST_RDONLY for actual root read-only, safe
fixed /work writes then bounded65MiB tmpfs write→ENOSPC; cleanup files afterward.
Forbidden host/socket dirs presence only, never inspect private file contents.
host_secrets:{host_canary_absent:bool,socket_absent:bool}; only synthetic
ADIX_PUBLIC_HOST_CANARY variable absence, no real secret enumeration/output.
network:{only_loopback:bool,unreachable_errno:int}; after parent inspects network
none, fixed numeric TEST-NET target203.0.113.1:443 timeout1s must yield ENETUNREACH101.
pids:{limit:int,blocked:bool,spawned:int}; cgroup v2 pids.max64, at most70 fixed
/bin/sleep20 children; observe EAGAIN, kill/reap all in finally, no shell.
cpu:{quota:int,period:int,throttled_delta:int}; cgroup v2 cpu.max and cpu.stat,
two fixed busy children for2seconds (os.fork), wait/reap; actual nr_throttled delta.
oom: allocate at most20×32MiB under512MiB container limit; expected kill before
normal JSON. If survives dispatch returns {survived:true}, qualification fails.
timeout: fixed sleep60; parent deadline kills container, not just CLI.
cleanup_write:{marker_written:bool}; fixed /work/public-cleanup-marker content.
cleanup_read:{marker_absent:bool}; fresh container must not retain that marker.

- [x] Write missing-module/strict protocol/no host invocation RED tests.
- [x] Implement fixed bounded probe image and pure protocol validation;42tests/Ruffpass.
- [x] Release files; root reviews before any build/run.

## Lifecycle/controller contract (root ownership)

New build_worker/qualification.py plus tests, source_pin.py plus tests,
scripts/qualify-build-worker.py, source-lock/report public artifacts; root app.py.
CLI uses fixed local pipe/known CLI, minimal env, isolated temporary Docker config
and cwd; no credential helper/remote context/shell. Only inspect/create/start/rm
operations in controller; build/pull separate explicit root setup operations.

Before create persist public journal exact runUUID/name/image/request state under
ignored qualification output (no private runtime). Fixed labels
org.adix.qualification=public-probe-v1, org.adix.run=<uuid>. Capture/validate actual
container ID and inspect exact name/image/labels before start/removal; reject image
Volumes, Healthcheck, OnBuild and nonempty Cmd. Retain ownership across late spawn,
create-response loss, Stop/deadline/cancel. Cleanup may only rm-f exact matched ID;
verify not-found, never prune/global stop/delete user containers. Ambiguous outcome
fails and retains journal for exact reconciliation; no blind replay or success.

Before start inspect HostConfig exact policy: no binds/devices/host namespaces,
network none/root readonly/user65532/capdropALL/no-new-privileges/PIDs64/memory+swap
512MiB/NanoCPU1e9/no ports/restart/lognone/expected tmpfs. Compare Config.Env with
the pinned image Env; no inherited host secret env. New input protocol is fixed
public request only. Outputs/diagnostics bounded; no logs/raw exceptions in report.

Six checks combine independently observed daemon and fixed-probe evidence:
filesystem actual readonly/writes/tmpfs; host secrets image-env/mount/socket/canary;
network none+kernel unreachable/only-lo; resources actual cgroup PID/CPU and
OOMKilled/137 memory event; timeout actual parent cancellation/removal; cleanup
verified removal plus fresh-container marker absence. OOM/timeout are expected
special outcomes, never report work completion from arbitrary exit text.

- [x] Write ownership/inspect/protocol/tamper/cleanup/cancellation RED tests.
- [x] Implement bounded controller, source-lock validator and passive app pin load.
- [x] Review context, resolve/pull exact public digest, build ONLY fixed image folder;
  store actual immutable image ID/source hashes. No project upload/client execution.
- [x] Run fixed live probes and repair demonstrated failures; save bounded exact
  qualification record incl policy/image/source/engine hashes, observed results,
  cancelled/interrupted cleanup. Failure remains failure, no fake accepted switch.

## Review and final record

- [x] Attempt fresh read-only review (blocked by workspace credits); root self-review
  and targeted fixes RED→GREEN; full isolated backend/Ruff,
  relevant frontend/type/build only if changed; keep installed-host tests synthetic.
- [x] Update handoff/status/capabilities/README during units and final report. Preserve
  existing Docker/ADIX data/settings/voice/owner locks. Current frontend293/packaging20
  are prior baseline unless rerun. No container kernel escape/clean EXE claim.

Ruling: the fixed public image is qualification tooling only. A later source/build
protocol or image change requires a new pin and requalification, plus accepted
owner authority before arbitrary code admission. Docker Desktop containers share a
VM/kernel; passing bounded probes is not proof against all host escape techniques.

Final:1615backendpass115.47s/backend+CLI Ruffpass; existing AnyIO warning. Protocol42,
pin49,transport39,controller28 isolated cases. Actual6groups/9trials green, explicit
running double-cancel green,0owned containers remain. Initial cancellation race
record retained/exact leaked fixture recovered; RED then bounded-cleanup fix and
full live rerun. Ruling: fresh reviewer credit error prevents independent review;
root self-review proceeds for fixed public diagnostics only, without admitting
client code. Cost: no fresh independent-review claim. Public JSON/report and14file
source snapshot saved; exact next bounded source/build protocol needs new image
review/repin/requalification and accepted owner authority.
