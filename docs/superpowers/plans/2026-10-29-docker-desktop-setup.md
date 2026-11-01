# Docker Desktop setup and per-user compatibility plan

User explicitly approved Docker Desktop install/setup on29October. Continue the
existing dirty checkout; preserve all project/private data, no stage/commit/push.

Scope: official signed/checksummed AMD64 Docker Desktop4.97.0 installer; per-user
WSL2 Linux setup, no Windows containers/privileged helper/group membership, no
paid account/image pull/client-code execution/source upload/autostart. Prefer a
new E:/ADEX/DockerDesktopData root for new Docker data because C has24.6GiB free.
Never move/copy existing ADIX data. Existing WSL2.6.3 satisfies documented minimum.

- [x] Download exact official build244584, SHA256
  2668273f82b342a058a28f9ab53ea7bddde10bb6d51307ce2ec54c2d36459744;
  verify Authenticode publisher/status before running. Inspect existing process/
  installation state before any retry; no reboot or manual account sign-in.
- [x] Install with official --user --backend=wsl-2 --no-windows-containers
  --accept-license --quiet and new --wsl-default-data-root. Do not enable startup.
- [x] Compatibility worker owns ONLY readiness.py and new discovery test file;
  add RED fixed official per-user discovery without PATH/DOCKER_HOST/context or
  arbitrary environment executable fallback. Prefer Windows known-folder API
  (CSIDL_LOCAL_APPDATA), with existing all-user path retained. Failure remains
  runtime_missing; no installation/process on discovery/status. Tests plus Ruff.
- [x] Root start installed Desktop hidden, inspect actual Linux engine via fixed
  local named pipe/minimal empty-config metadata path. No container/image command.
  Verify ADIX service status reaches image_not_configured while execution false.
- [x] Run relevant service/API/lock checks and Ruff; full checks if source review
  or failures justify. Record actual versions/paths/checks/limits in handoff/status,
  capability inventory and setup report. Installed Docker is not live worker acceptance.

All installer/service actions root only. Read-only review worker may implement the
bounded discovery patch only after root transfers that explicit ownership.

## Verified outcome

Installer exit0, Desktop4.97.0.244584/CLI+engine29.9.2;0containers/0images, local Linux
metadata passed; ADIX image_not_configured/execution false/acceptance not_run.
New E data VHDs confirmed, AutoStart=false, no privileged Docker service/TCP daemon.
Discovery17newcases + readiness36pass6.46s; native fixture guardRED then related112
pass13.46s. Final full1457backend118.60s/Ruffpass, one existing AnyIO warning.
Fresh review no important issue, Windows-only fixture note. UI/build/packaging
unchanged;5prior frontend hashes verified, previous293/20 retained baseline.
Report: docs/ADEX-DOCKER-SETUP-2026-10-29.md; selected3source snapshot saved. No image
pull/build/run or client-source upload. Actual worker image/protocol/live isolation
and real per-utterance owner/voice/browser/ADIX EXE acceptance remain open.
