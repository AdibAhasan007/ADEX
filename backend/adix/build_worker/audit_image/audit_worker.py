#!/usr/local/bin/python3 -I
"""Fixed static source data audit and unchanged public qualification probes only."""

import importlib
import json
import os
import sys


MAX_REQUEST_BYTES = 262144
MAX_OUTPUT_BYTES = 65536
IMAGE_MODULE_PATH = "/usr/local/lib/adix-source-audit"


class AuditWorkerError(ValueError):
    def __init__(self, code="source_audit_request_invalid"):
        self.code = code
        super().__init__(f"Static source audit unavailable ({code}).")


def _dependencies():
    # Both files are copied into the immutable image. Project source is never
    # written to this directory or added to Python's module search path.
    if IMAGE_MODULE_PATH not in sys.path:
        sys.path.insert(0, IMAGE_MODULE_PATH)
    return importlib.import_module("source_contracts"), importlib.import_module("public_probes")


def _boundary():
    # Refuse host invocation before loading image files or reading supplied data.
    if (sys.platform != "linux" or getattr(os, "geteuid", lambda: None)() != 65532
            or os.environ.get("ADIX_PUBLIC_PROBE_IMAGE") != "1"):
        raise AuditWorkerError("source_audit_boundary_required")
    try:
        contracts, probes = _dependencies()
        probes._require_image()
        return contracts, probes
    except Exception:
        raise AuditWorkerError("source_audit_boundary_required") from None


def _unique_fields(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise AuditWorkerError()
        value[key] = item
    return value


def _no_constants(_value):
    raise AuditWorkerError()


def _selector(raw):
    try:
        if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_REQUEST_BYTES:
            raise AuditWorkerError()
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields, parse_constant=_no_constants)
        if not isinstance(value, dict):
            raise AuditWorkerError()
        return value
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise AuditWorkerError() from None


def dispatch(raw):
    contracts, probes = _boundary()
    selector = _selector(raw)
    if selector.keys() == {"schema_version", "run_id", "probe"}:
        try:
            checked = probes.parse_request(raw)
        except Exception:
            raise AuditWorkerError() from None
        return probes.dispatch(checked)
    try:
        request = contracts.parse_request(raw)
    except Exception:
        raise AuditWorkerError() from None
    checks = contracts.audit_snapshot(request.snapshot, request.target)
    verified = (checks["valid_document"] is True and checks["local_assets"] is True
                and (request.target == "web" or checks["has_canvas"] is True and checks["has_javascript"] is True))
    result = {
        "schema_version": 1,
        "kind": "source_audit_result",
        "run_id": request.run_id,
        "binding": request.to_dict()["binding"],
        "target": request.target,
        "snapshot_sha256": request.snapshot.sha256,
        "artifact_digests": {file.path: file.sha256 for file in request.snapshot.files},
        "checks": checks,
        "verified": verified,
        "verification_level": "structural",
        "runtime_exercised": False,
    }
    # Validate the complete envelope before allowing even trusted internal output
    # onto stdout. This never executes or imports the supplied project data.
    try:
        return contracts.validate_result(contracts.canonical(result), request)
    except Exception:
        raise AuditWorkerError("source_audit_failed") from None


def main():
    try:
        _boundary()
        result = dispatch(sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1))
        output = json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
        if len(output.encode("utf-8")) > MAX_OUTPUT_BYTES:
            raise AuditWorkerError("source_audit_failed")
        sys.stdout.write(output)
        sys.stdout.flush()
        return 0
    except Exception as error:
        code = error.code if isinstance(error, AuditWorkerError) else "source_audit_failed"
        sys.stdout.write(json.dumps({"schema_version": 1, "error_code": code}, separators=(",", ":")) + "\n")
        sys.stdout.flush()
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
