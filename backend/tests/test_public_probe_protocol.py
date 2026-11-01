"""Pure protocol tests: real filesystem/network/resource probes never run on host."""

from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO, StringIO
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


IMAGE = Path(__file__).resolve().parents[1] / "adix" / "build_worker" / "image"
SPEC = spec_from_file_location("public_probe_fixture", IMAGE / "probe_worker.py")
worker = module_from_spec(SPEC)
SPEC.loader.exec_module(worker)

RUN = "16bd2e52-ad76-46a7-8367-5700ca931be5"
REQUEST = {"schema_version": 1, "run_id": RUN, "probe": "filesystem"}
EVIDENCE = {
    "filesystem": {"uid": 65532, "root_readonly": True, "work_writable": True,
                   "work_tmpfs_full": True, "forbidden_paths_absent": True},
    "host_secrets": {"host_canary_absent": True, "socket_absent": True},
    "network": {"only_loopback": True, "unreachable_errno": 101},
    "pids": {"limit": 64, "blocked": True, "spawned": 62},
    "cpu": {"quota": 100000, "period": 100000, "throttled_delta": 1},
    "oom": {"survived": True},
    "timeout": {"completed": True},
    "cleanup_write": {"marker_written": True},
    "cleanup_read": {"marker_absent": True},
}


@pytest.mark.parametrize("probe", tuple(EVIDENCE))
def test_protocol_accepts_only_the_exact_fixed_public_request(probe):
    request = {**REQUEST, "probe": probe}
    assert worker.parse_request(json.dumps(request).encode()) == request


@pytest.mark.parametrize("raw", [
    b"", b"[1]", b"null", b"PRIVATE", b"\xff", b"x" * 4097,
    json.dumps({**REQUEST, "schema_version": True}).encode(),
    json.dumps({**REQUEST, "schema_version": 2}).encode(),
    json.dumps({**REQUEST, "run_id": RUN.upper()}).encode(),
    json.dumps({**REQUEST, "run_id": "PRIVATE"}).encode(),
    json.dumps({**REQUEST, "probe": "execute"}).encode(),
    json.dumps({**REQUEST, "probe": ["filesystem"]}).encode(),
    json.dumps({**REQUEST, "command": "PRIVATE"}).encode(),
    json.dumps({key: value for key, value in REQUEST.items() if key != "probe"}).encode(),
    b'{"schema_version":1,"schema_version":1,"run_id":"' + RUN.encode() + b'","probe":"filesystem"}',
    b'{"schema_version":NaN,"run_id":"' + RUN.encode() + b'","probe":"filesystem"}',
])
def test_malformed_and_extended_requests_fail_without_echoing_input(raw):
    with pytest.raises(worker.ProbeProtocolError) as error:
        worker.parse_request(raw)
    assert "PRIVATE" not in str(error.value)
    assert error.value.code == "probe_request_invalid"


@pytest.mark.parametrize("probe,evidence", tuple(EVIDENCE.items()))
def test_dispatch_calls_a_mocked_fixed_target_and_binds_the_exact_request(monkeypatch, probe, evidence):
    boundary = Mock()
    target = Mock(return_value=evidence)
    monkeypatch.setattr(worker, "_require_image", boundary)
    monkeypatch.setattr(worker, "PROBES", {probe: target})
    result = worker.dispatch({**REQUEST, "probe": probe})
    assert result == {**REQUEST, "probe": probe, "evidence": evidence}
    boundary.assert_called_once()
    target.assert_called_once_with()


def test_dispatch_revalidates_input_without_calling_a_probe(monkeypatch):
    target = Mock(side_effect=AssertionError("No actual host probe"))
    monkeypatch.setattr(worker, "PROBES", {"filesystem": target})
    with pytest.raises(worker.ProbeProtocolError):
        worker.dispatch({**REQUEST, "path": "PRIVATE"})
    target.assert_not_called()


@pytest.mark.parametrize("evidence", [{}, {**EVIDENCE["network"], "raw": "PRIVATE"},
                                     {"only_loopback": True, "unreachable_errno": True}])
def test_dispatch_rejects_invalid_internal_evidence_without_echo(monkeypatch, evidence):
    monkeypatch.setattr(worker, "_require_image", Mock())
    monkeypatch.setattr(worker, "PROBES", {"network": Mock(return_value=evidence)})
    with pytest.raises(worker.ProbeProtocolError) as error:
        worker.dispatch({**REQUEST, "probe": "network"})
    assert "PRIVATE" not in str(error.value)


def test_main_refuses_host_execution_before_reading_or_dispatching(monkeypatch):
    target = Mock(side_effect=AssertionError("Host must never reach a real probe"))
    source = Mock(side_effect=AssertionError("Refuse before consuming private input"))
    monkeypatch.setattr(worker.sys, "platform", "win32")
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=SimpleNamespace(read=source)))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "stdout", output)
    monkeypatch.setattr(worker, "PROBES", {"filesystem": target})
    assert worker.main() == 2
    assert json.loads(output.getvalue()) == {"schema_version": 1, "error_code": "probe_boundary_required"}
    target.assert_not_called()
    source.assert_not_called()


def test_main_outputs_one_bounded_json_envelope_using_mocked_probe(monkeypatch):
    monkeypatch.setattr(worker, "_require_image", Mock())
    monkeypatch.setattr(worker, "PROBES", {"network": Mock(return_value=EVIDENCE["network"])})
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=BytesIO(json.dumps({**REQUEST, "probe": "network"}).encode())))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 0
    assert len(output.getvalue().encode()) <= 16384 and output.getvalue().count("\n") == 1
    assert json.loads(output.getvalue())["evidence"] == EVIDENCE["network"]


def test_main_suppresses_raw_internal_exception_details(monkeypatch):
    monkeypatch.setattr(worker, "_require_image", Mock())
    monkeypatch.setattr(worker, "PROBES", {"filesystem": Mock(side_effect=RuntimeError("PRIVATE"))})
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=BytesIO(json.dumps(REQUEST).encode())))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 2
    assert "PRIVATE" not in output.getvalue()
    assert json.loads(output.getvalue())["error_code"] == "probe_failed"


def test_image_context_is_fixed_unprivileged_and_clears_inherited_command():
    dockerfile = (IMAGE / "Dockerfile").read_text(encoding="utf-8")
    assert "ARG BASE_IMAGE\nFROM ${BASE_IMAGE}" in dockerfile
    assert "RUN " not in dockerfile and "COPY ." not in dockerfile
    assert "COPY --chmod=0555 probe_worker.py /usr/local/bin/adex-worker" in dockerfile
    assert "USER 65532:65532" in dockerfile and "WORKDIR /work" in dockerfile
    assert 'ENTRYPOINT ["/usr/local/bin/adex-worker"]' in dockerfile and "CMD []" in dockerfile
    assert "ADIX_PUBLIC_PROBE_IMAGE=1" in dockerfile and 'org.adix.worker.protocol="public-probe-v1"' in dockerfile
    assert (IMAGE / "probe_worker.py").read_bytes().startswith(b"#!/usr/local/bin/python3 -I\n")
    assert (IMAGE / ".dockerignore").read_text(encoding="utf-8").splitlines() == ["**", "!Dockerfile", "!probe_worker.py", "!.dockerignore"]
