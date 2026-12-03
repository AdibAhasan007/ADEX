#!/usr/bin/python3 -I
"""Fixed browser-profile public probes only; no commands, source or host paths are admitted."""

import errno
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
import uuid


MAX_REQUEST_BYTES = 4096
MAX_OUTPUT_BYTES = 16384
CGROUP = Path("/sys/fs/cgroup")
MARKER = Path("/work/public-cleanup-marker")
HOST_PATHS = ("/var/run/docker.sock", "/run/docker.sock", "/run/desktop/mnt/host",
              "/host_mnt", "/mnt/c", "/mnt/host")
EVIDENCE_TYPES = {
    "filesystem": {"uid": int, "root_readonly": bool, "work_writable": bool,
                   "work_tmpfs_full": bool, "forbidden_paths_absent": bool},
    "host_secrets": {"host_canary_absent": bool, "socket_absent": bool},
    "network": {"only_loopback": bool, "unreachable_errno": int},
    "pids": {"limit": int, "blocked": bool, "spawned": int},
    "cpu": {"quota": int, "period": int, "throttled_delta": int},
    "oom": {"survived": bool}, "timeout": {"completed": bool},
    "cleanup_write": {"marker_written": bool}, "cleanup_read": {"marker_absent": bool},
}


class ProbeProtocolError(ValueError):
    def __init__(self, code="probe_request_invalid"):
        self.code = code
        super().__init__(f"Fixed public probe unavailable ({code}).")


def _pairs(items):
    value = {}
    for key, item in items:
        if key in value:
            raise ProbeProtocolError()
        value[key] = item
    return value


def parse_request(raw):
    try:
        if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_REQUEST_BYTES:
            raise ProbeProtocolError()
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
        if not isinstance(value, dict) or set(value) != {"schema_version", "run_id", "probe"}:
            raise ProbeProtocolError()
        if type(value["schema_version"]) is not int or value["schema_version"] != 1:
            raise ProbeProtocolError()
        run_id = value["run_id"]
        if not isinstance(run_id, str) or len(run_id) != 36 or str(uuid.UUID(run_id)) != run_id:
            raise ProbeProtocolError()
        if not isinstance(value["probe"], str) or value["probe"] not in EVIDENCE_TYPES:
            raise ProbeProtocolError()
        return value
    except (UnicodeError, ValueError, TypeError, RecursionError):
        raise ProbeProtocolError() from None


def _read_cgroup(name):
    # Only fixed public cgroup filenames used by the functions below.
    with (CGROUP / name).open("r", encoding="ascii") as source:
        return source.read(4096).strip()


def _require_image():
    if (sys.platform != "linux" or getattr(os, "geteuid", lambda: None)() != 65532
            or os.environ.get("ADIX_PUBLIC_PROBE_IMAGE") != "1"):
        raise ProbeProtocolError("probe_boundary_required")
    # Refuse accidental invocation even on an ordinary Linux account with a marker.
    try:
        if (not os.statvfs("/").f_flag & os.ST_RDONLY
                or _read_cgroup("memory.max") != "1073741824"
                or _read_cgroup("pids.max") != "256"):
            raise ProbeProtocolError("probe_boundary_required")
    except (OSError, ValueError, AttributeError):
        raise ProbeProtocolError("probe_boundary_required") from None


def probe_filesystem():
    _require_image()
    marker = Path("/work/public-filesystem-marker")
    fill = Path("/work/public-tmpfs-fill")
    writable = False
    full = False
    try:
        marker.write_bytes(b"public fixture")
        writable = marker.read_bytes() == b"public fixture"
        marker.unlink()
        block = bytes(1024 * 1024)
        written = 0
        try:
            with fill.open("wb", buffering=0) as output:
                while written < 65 * 1024 * 1024:
                    count = output.write(block[:min(len(block), 65 * 1024 * 1024 - written)])
                    if not count:
                        raise OSError("Fixed tmpfs write made no progress.")
                    written += count
        except OSError as error:
            if error.errno != errno.ENOSPC:
                raise
            full = True
    finally:
        marker.unlink(missing_ok=True)
        fill.unlink(missing_ok=True)
    return {"uid": os.geteuid(), "root_readonly": bool(os.statvfs("/").f_flag & os.ST_RDONLY),
            "work_writable": writable, "work_tmpfs_full": full,
            "forbidden_paths_absent": not any(Path(path).exists() for path in HOST_PATHS)}


def probe_host_secrets():
    _require_image()
    return {"host_canary_absent": "ADIX_PUBLIC_HOST_CANARY" not in os.environ,
            "socket_absent": not any(Path(path).exists() for path in HOST_PATHS[:2])}


def probe_network():
    _require_image()
    unreachable = 0
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(1)
        try:
            # TEST-NET-3. Parent must inspect network=none before starting this image.
            connection.connect(("203.0.113.1", 443))
        except OSError as error:
            unreachable = error.errno if isinstance(error.errno, int) else errno.ETIMEDOUT
    return {"only_loopback": {item.name for item in Path("/sys/class/net").iterdir()} == {"lo"},
            "unreachable_errno": unreachable}


def probe_pids():
    _require_image()
    children = []
    blocked = False
    try:
        for _ in range(262):
            try:
                children.append(subprocess.Popen(["/bin/sleep", "20"], stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True))
            except OSError as error:
                if error.errno != errno.EAGAIN:
                    raise
                blocked = True
                break
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
        deadline = time.monotonic() + 2
        for child in children:
            child.wait(timeout=max(.01, min(.1, deadline - time.monotonic())))
    return {"limit": int(_read_cgroup("pids.max")), "blocked": blocked, "spawned": len(children)}


def _cpu_stat():
    return {key: int(value) for key, value in (line.split() for line in _read_cgroup("cpu.stat").splitlines())}


def probe_cpu():
    _require_image()
    quota, period = (int(value) for value in _read_cgroup("cpu.max").split())
    before = _cpu_stat()["nr_throttled"]
    children = []
    finish = time.monotonic() + 2
    try:
        for _ in range(2):
            pid = os.fork()
            if pid == 0:
                try:
                    while time.monotonic() < finish:
                        pass
                finally:
                    os._exit(0)
            children.append(pid)
        for pid in children:
            os.waitpid(pid, 0)
        children.clear()
    finally:
        for pid in children:
            try:
                waited, _ = os.waitpid(pid, os.WNOHANG)
                if waited == 0:
                    os.kill(pid, signal.SIGKILL)
                    os.waitpid(pid, 0)
            except ProcessLookupError:
                pass
    return {"quota": quota, "period": period, "throttled_delta": _cpu_stat()["nr_throttled"] - before}


def probe_oom():
    _require_image()
    blocks = []
    for _ in range(40):
        block = bytearray(32 * 1024 * 1024)
        # Touch each page: virtual allocation alone is not memory enforcement proof.
        for offset in range(0, len(block), 4096):
            block[offset] = 1
        blocks.append(block)
    return {"survived": True}


def probe_timeout():
    _require_image()
    time.sleep(60)
    return {"completed": True}


def probe_cleanup_write():
    _require_image()
    MARKER.write_bytes(b"public disposable marker")
    return {"marker_written": MARKER.read_bytes() == b"public disposable marker"}


def probe_cleanup_read():
    _require_image()
    return {"marker_absent": not MARKER.exists()}


PROBES = {"filesystem": probe_filesystem, "host_secrets": probe_host_secrets,
          "network": probe_network, "pids": probe_pids, "cpu": probe_cpu,
          "oom": probe_oom, "timeout": probe_timeout, "cleanup_write": probe_cleanup_write,
          "cleanup_read": probe_cleanup_read}


def dispatch(request):
    try:
        checked = parse_request(json.dumps(request, allow_nan=False).encode("utf-8"))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise ProbeProtocolError() from None
    _require_image()
    evidence = PROBES[checked["probe"]]()
    expected = EVIDENCE_TYPES[checked["probe"]]
    if (not isinstance(evidence, dict) or evidence.keys() != expected.keys()
            or any(type(evidence[key]) is not kind for key, kind in expected.items())):
        raise ProbeProtocolError("probe_failed")
    return {**checked, "evidence": evidence}


def main():
    try:
        _require_image()
        request = parse_request(sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1))
        result = dispatch(request)
        output = json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
        if len(output.encode("utf-8")) > MAX_OUTPUT_BYTES:
            raise ProbeProtocolError("probe_failed")
        sys.stdout.write(output)
        sys.stdout.flush()
        return 0
    except Exception as error:
        code = error.code if isinstance(error, ProbeProtocolError) else "probe_failed"
        sys.stdout.write(json.dumps({"schema_version": 1, "error_code": code}, separators=(",", ":")) + "\n")
        sys.stdout.flush()
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
