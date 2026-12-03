# Docker Desktop setup for ADIX

Completed29October2026, Asia/Dhaka, after the user explicitly approved installation
and setup. This installs the local runtime prerequisite. It does not accept an
isolated build worker or authorize client/generated code execution.

Later same-day checkpoint: fixed public image and six live qualification checks
now passed; see `ADEX-PUBLIC-WORKER-QUALIFICATION-2026-10-29.md`. Missing-image values
below are the earlier setup snapshot, not the current pinned-image metadata state.

## Actual installed result

- Docker Desktop **4.97.0.244584**, official AMD64 build244584; installer exit **0**.
- Per-user installation under `%LOCALAPPDATA%/Programs/DockerDesktop`, WSL2 Linux
  backend. Existing WSL **2.6.3**, kernel **6.6.87.2** retained. No WSL update or
  Windows feature/reboot change was required by this successful setup.
- Docker CLI/server **29.9.2**; actual fixed-pipe metadata reports OSType=linux,
  OperatingSystem=Docker Desktop. At verification: **0 containers,0 images**.
- New Docker data at **E:/ADEX/DockerDesktopData** with new disk/main VHDs. The
  directory did not exist before setup. No existing ADIX/runtime data was moved.
- Docker Desktop is running for the next development step. Stored Docker setting
  **AutoStart=false**. Vendor HKCU Run bookkeeping exists; its presence alone does
  not override that setting and is not a reason to delete it.
- WSL's vmcompute is Running/Manual; privileged com.docker.service is absent, as
  expected for this per-user mode. No TCP2375/2376 daemon listeners were found.

Download came from Docker's exact versioned HTTPS installer URL. Its SHA256 matched
both the Docker-published checksum and winget metadata:
`2668273f82b342a058a28f9ab53ea7bddde10bb6d51307ce2ec54c2d36459744`.
Authenticode status was Valid, publisher Docker Inc, before execution. Download and
installer outcome/PID logs remain in ignored `.superpowers/docker-setup/`; do not
ship them in a release or replay installation from a stale checkpoint.

Flags used: install, --user, --backend=wsl-2, --no-windows-containers,
--accept-license, --quiet, --wsl-default-data-root=E:/ADEX/DockerDesktopData.
The per-user WSL2 mode and flags are documented in the
[official Windows install guide](https://docs.docker.com/desktop/setup/install/windows-install/).
No privileged helper/group membership, paid subscription, cloud offload, Docker
account sign-in, image pull, build, container run or source upload was performed.

## ADIX integration and actual check

The previous readiness resolver only supported the all-users Program Files path.
`backend/adix/build_worker/readiness.py` now uses Windows SHGetFolderPathW for
CSIDL_LOCAL_APPDATA/current user and selects only the fixed official per-user CLI
when present. The fixed all-users fallback and explicit fixture injection remain.
It does not search PATH or use LOCALAPPDATA/USERPROFILE/DOCKER_HOST/context overrides
to select an executable. No directory creation or process starts on discovery/status.

Actual default WorkerReadiness check after setup:

| Field | Observed value |
|---|---|
| Passive state | inspection_required |
| Explicit check state | image_not_configured |
| Runtime detected | true |
| Metadata inspection | passed |
| Image pinned | false |
| Execution allowed | false |
| Isolation acceptance | not_run |

This is the correct current result: Docker works, but no reviewed worker image,
executable lifecycle or six live isolation probes exist yet. Do not replace this
with an accepted flag, choose an image from a name/key, or unlock task intake.

## Source verification

- New17 discovery cases plus readiness: **36 passed6.46s**, after an observed
  constructor RED against the actual per-user-path requirement; scoped Ruff passed.
- Installing Docker exposed a test isolation gap: the old API fixture would probe
  the real daemon. A native-spawn guard reproduced **1 RED plus teardown error**
  without starting Docker. The fixture now injects a missing synthetic executable;
  a new regression keeps installed hosts deterministic and free of real probes.
- Related discovery/readiness/policy/API/command-lock checks: **112 passed13.46s**.
- Full current isolated backend: **1457 passed,0 failed118.60s**; existing AnyIO
  rewrite warning only. Full backend Ruff: passed.
- Fresh read-only review found no important issue in discovery/fixture changes.
  Current discovery tests target Windows; no cross-platform product acceptance.
- Frontend/build/packaging source was unchanged; five prior frontend source/test
  hashes verified unchanged. Previous **293frontend/39files**, strictTS/Vite and
  **20packaging** results are retained baseline evidence, not rerun in this setup.

Logs: `.superpowers/docker-discovery-{red,green}.log`,
`docker-installed-fixture-red.log`, `docker-setup-related-green.log`,
`docker-setup-full-backend.log`, `docker-setup-ruff.log`. The current selected source
snapshot is `ADEX-DOCKER-SETUP-SOURCE-2026-10-29.json`; older snapshots are historical.

Existing cloud/local/voice settings, private profiles/recordings, selected data root,
model assets, main and Voice virtual environments and external Ollama were preserved.
No new browser/audio/owner/Windows installed-EXE acceptance is claimed.

## Use and next step

Docker Desktop is already running. After a later sign-in, start Docker Desktop
manually from Start when needed; automatic login startup is off. Start ADIX using
`Start-ADIX.cmd`, verify native Windows setup identity, then Settings → System &
Diagnostics → Check worker prerequisites. ADIX itself does not start Docker.

Next implement/review the fixed worker image/protocol and explicit image pin,
followed by owned disposable container lifecycle and controlled public probes for
filesystem, host secrets, network, resources, timeout and cleanup. Bind later code
execution to accepted backend-owned per-utterance authority and exact bounded source
snapshots. Image pulls/builds/client-code execution are not inferred from this setup.
Routine microphone/command/dictation remains locked; real voice/owner, isolated
preview and clean-Windows standalone EXE acceptance remain separate open gates.
