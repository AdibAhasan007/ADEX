"""Pure static-image fixtures; no real resource/network/host probes are invoked."""

from importlib import import_module
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO, StringIO
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


IMAGE = Path(__file__).resolve().parents[1] / "adix" / "build_worker" / "audit_image"
SPEC = spec_from_file_location("source_audit_image_fixture", IMAGE / "audit_worker.py")
worker = module_from_spec(SPEC)
SPEC.loader.exec_module(worker)

RUN = "16bd2e52-ad76-46a7-8367-5700ca931be5"
SOURCE = "37cab162-c217-44fd-9f31-2b9ec8828803"
SCOPE = "6afc8921-fc4b-4a6c-96a9-67f177b333a3"
HTML = b'<!doctype html><html><head><title>Public fixture</title><link rel="stylesheet" href="styles.css"></head><body><script src="app.js"></script></body></html>'
BINDING = {"task_id": "task_public_fixture", "project_id": "project_public_fixture",
           "attempt_id": RUN, "source_request_id": SOURCE, "scope_id": SCOPE,
           "goal_sha256": "a" * 64, "spec_sha256": "b" * 64,
           "cancel_generation": 0, "task_generation": 0}


@pytest.fixture
def contracts():
    return import_module("adix.build_worker.source_contracts")


@pytest.fixture
def modules(monkeypatch, contracts):
    probes = SimpleNamespace(_require_image=Mock(), parse_request=Mock(), dispatch=Mock())
    monkeypatch.setattr(worker, "_boundary", Mock(return_value=(contracts, probes)))
    return contracts, probes


def request(contracts, *, target="web", index=HTML):
    snapshot = contracts.create_snapshot({"index.html": index, "styles.css": b"body { color: cyan; }", "app.js": b"window.publicFixture = true;"})
    return contracts.make_request(RUN, BINDING, target, snapshot)


def main_output(monkeypatch, raw):
    source, output = BytesIO(raw), StringIO()
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=source))
    monkeypatch.setattr(worker.sys, "stdout", output)
    code = worker.main()
    return code, json.loads(output.getvalue()), output.getvalue()


def test_main_refuses_windows_before_loading_dependencies_or_reading_input(monkeypatch):
    loader = Mock(side_effect=AssertionError("No image dependency load on host"))
    read = Mock(side_effect=AssertionError("Host guard must precede reading source"))
    output = StringIO()
    monkeypatch.setattr(worker.sys, "platform", "win32")
    monkeypatch.setattr(worker, "_dependencies", loader)
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=SimpleNamespace(read=read)))
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 2
    assert json.loads(output.getvalue()) == {"schema_version": 1, "error_code": "source_audit_boundary_required"}
    loader.assert_not_called()
    read.assert_not_called()


@pytest.mark.parametrize("uid,marker", [(0, "1"), (65532, "0"), (65532, "")])
def test_boundary_requires_image_identity_before_loading_dependencies(monkeypatch, uid, marker):
    loader = Mock(side_effect=AssertionError("No image load before boundary"))
    monkeypatch.setattr(worker.sys, "platform", "linux")
    monkeypatch.setattr(worker.os, "geteuid", lambda: uid, raising=False)
    monkeypatch.setenv("ADIX_PUBLIC_PROBE_IMAGE", marker)
    monkeypatch.setattr(worker, "_dependencies", loader)
    with pytest.raises(worker.AuditWorkerError) as error:
        worker.dispatch(b"PRIVATE")
    assert error.value.code == "source_audit_boundary_required"
    loader.assert_not_called()


def test_boundary_delegates_actual_rootfs_and_cgroup_guard_to_fixed_probe_module(monkeypatch, contracts):
    boundary = Mock()
    probes = SimpleNamespace(_require_image=boundary)
    monkeypatch.setattr(worker.sys, "platform", "linux")
    monkeypatch.setattr(worker.os, "geteuid", lambda: 65532, raising=False)
    monkeypatch.setenv("ADIX_PUBLIC_PROBE_IMAGE", "1")
    monkeypatch.setattr(worker, "_dependencies", lambda: (contracts, probes))
    assert worker._boundary() == (contracts, probes)
    boundary.assert_called_once_with()


def test_dependencies_use_fixed_image_modules_with_explicit_fixture_aliases(monkeypatch, contracts):
    probes = SimpleNamespace(_require_image=Mock())
    monkeypatch.setitem(worker.sys.modules, "source_contracts", contracts)
    monkeypatch.setitem(worker.sys.modules, "public_probes", probes)
    original = [path for path in worker.sys.path if path != worker.IMAGE_MODULE_PATH]
    monkeypatch.setattr(worker.sys, "path", ["/public-client-fixture-never-imported", *original])
    assert worker._dependencies() == (contracts, probes)
    assert worker.sys.path[0] == "/usr/local/lib/adix-source-audit"
    probes._require_image.assert_not_called()


def test_failed_fixed_image_guard_is_safe(monkeypatch, contracts):
    probes = SimpleNamespace(_require_image=Mock(side_effect=RuntimeError("PRIVATE")))
    monkeypatch.setattr(worker.sys, "platform", "linux")
    monkeypatch.setattr(worker.os, "geteuid", lambda: 65532, raising=False)
    monkeypatch.setenv("ADIX_PUBLIC_PROBE_IMAGE", "1")
    monkeypatch.setattr(worker, "_dependencies", lambda: (contracts, probes))
    code, value, raw = main_output(monkeypatch, b"PRIVATE")
    assert code == 2 and value["error_code"] == "source_audit_boundary_required"
    assert "PRIVATE" not in raw


def test_source_request_produces_hash_bound_structural_only_result(modules):
    contracts, probes = modules
    supplied = request(contracts)
    result = worker.dispatch(supplied.to_bytes())
    assert contracts.validate_result(contracts.canonical(result), supplied) == result
    assert result["verified"] is True and result["runtime_exercised"] is False
    assert result["verification_level"] == "structural" and result["kind"] == "source_audit_result"
    assert result["binding"] == BINDING and result["snapshot_sha256"] == supplied.snapshot.sha256
    assert set(result["artifact_digests"]) == {"index.html", "styles.css", "app.js"}
    assert "window.publicFixture" not in json.dumps(result)
    probes.dispatch.assert_not_called()


@pytest.mark.parametrize("target,index", [("web", b"<html><body>Incomplete</body></html>"), ("game", HTML)])
def test_broken_or_incomplete_source_stays_structurally_unverified(modules, target, index):
    contracts, _ = modules
    result = worker.dispatch(request(contracts, target=target, index=index).to_bytes())
    assert result["verified"] is False and result["runtime_exercised"] is False


def test_bengali_source_remains_data_and_is_not_echoed(modules):
    contracts, _ = modules
    index = HTML.replace(b"Public fixture", "বাংলা public fixture".encode())
    result = worker.dispatch(request(contracts, index=index).to_bytes())
    assert result["verified"] is True and "বাংলা" not in json.dumps(result, ensure_ascii=False)


def test_existing_public_probe_protocol_is_delegated_without_change(modules):
    _, probes = modules
    supplied = {"schema_version": 1, "run_id": RUN, "probe": "network"}
    response = {**supplied, "evidence": {"only_loopback": True, "unreachable_errno": 101}}
    probes.parse_request.return_value = supplied
    probes.dispatch.return_value = response
    raw = json.dumps(supplied).encode()
    assert worker.dispatch(raw) == response
    probes.parse_request.assert_called_once_with(raw)
    probes.dispatch.assert_called_once_with(supplied)


@pytest.mark.parametrize("raw", [b"", b"PRIVATE", b"\xff", b"[]", b"null", b"x" * 262145,
    b'{"schema_version":1,"schema_version":1}', b'{"x":NaN}',
    json.dumps({"schema_version": 1, "run_id": RUN, "probe": "network", "command": "PRIVATE"}).encode(),
    json.dumps({"schema_version": 1, "kind": "execute", "source": "PRIVATE"}).encode(),
], ids=["empty", "text", "invalid-utf8", "array", "null", "oversized", "duplicate", "nonfinite", "probe-command", "unknown-kind"])
def test_invalid_or_extended_input_cannot_invoke_a_fixed_probe(modules, monkeypatch, raw):
    _, probes = modules
    code, value, output = main_output(monkeypatch, raw)
    assert code == 2 and value["error_code"] == "source_audit_request_invalid"
    assert "PRIVATE" not in output
    probes.dispatch.assert_not_called()


def test_mixed_probe_and_source_envelope_cannot_switch_into_probe_dispatch(modules, monkeypatch):
    contracts, probes = modules
    supplied = request(contracts).to_dict()
    supplied["probe"] = "oom"
    code, _, _ = main_output(monkeypatch, contracts.canonical(supplied))
    assert code == 2
    probes.dispatch.assert_not_called()


def test_internal_exception_details_never_reach_stdout(modules, monkeypatch):
    contracts, _ = modules
    supplied = request(contracts)
    monkeypatch.setattr(contracts, "audit_snapshot", Mock(side_effect=RuntimeError("PRIVATE")))
    code, value, output = main_output(monkeypatch, supplied.to_bytes())
    assert code == 2 and value["error_code"] == "source_audit_failed"
    assert "PRIVATE" not in output


def test_main_caps_internal_output_even_if_dispatch_is_broken(modules, monkeypatch):
    monkeypatch.setattr(worker, "dispatch", Mock(return_value={"oversized": "x" * 65537}))
    code, value, output = main_output(monkeypatch, b"{}")
    assert code == 2 and value["error_code"] == "source_audit_failed"
    assert len(output.encode()) < 65536


def test_main_reads_only_the_bounded_request_and_returns_one_json_line(modules, monkeypatch):
    contracts, _ = modules
    supplied = request(contracts)
    read = Mock(return_value=supplied.to_bytes())
    output = StringIO()
    monkeypatch.setattr(worker.sys, "stdin", SimpleNamespace(buffer=SimpleNamespace(read=read)))
    monkeypatch.setattr(worker.sys, "stdout", output)
    assert worker.main() == 0
    read.assert_called_once_with(262145)
    assert output.getvalue().count("\n") == 1 and len(output.getvalue().encode()) <= 65536


def test_context_contains_only_fixed_code_and_preserves_nonroot_policy():
    source = (IMAGE / "Dockerfile").read_text(encoding="utf-8")
    assert source.startswith("ARG BASE_IMAGE\nFROM ${BASE_IMAGE}\n")
    assert "RUN " not in source and "ADD " not in source and "COPY ." not in source
    assert 'org.adix.worker.protocol="source-audit-v1"' in source
    assert "USER 65532:65532" in source and "WORKDIR /work" in source and "CMD []" in source
    assert 'ENTRYPOINT ["/usr/local/bin/adex-worker"]' in source
    # BuildKit also applies COPY mode to the created directory; UID65532 needs x
    # to traverse it. 0444 modules made the actual image fail every startup guard.
    assert "COPY --chmod=0555 source_contracts.py public_probes.py /usr/local/lib/adix-source-audit/" in source
    assert "COPY --chmod=0555 audit_worker.py /usr/local/bin/adex-worker" in source
    assert (IMAGE / ".dockerignore").read_text().splitlines() == ["**", "!Dockerfile", "!audit_worker.py", "!source_contracts.py", "!public_probes.py", "!.dockerignore"]
    assert (IMAGE / "audit_worker.py").read_bytes().startswith(b"#!/usr/local/bin/python3 -I\n")
