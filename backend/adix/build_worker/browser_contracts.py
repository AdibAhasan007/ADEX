"""Pure exact-catalog browser protocol; no filesystem, process or environment I/O."""

from dataclasses import dataclass
import json
import re

if __package__:
    from .source_contracts import (
        AuditRequest,
        SourceContractError,
        SourceFile,
        SourceSnapshot,
        audit_snapshot,
        canonical,
        create_snapshot,
        declared_paths,
        parse_request,
    )
else:
    # The fixed image loads both modules from its protected, reviewed directory.
    from source_contracts import (
        AuditRequest,
        SourceContractError,
        SourceFile,
        SourceSnapshot,
        audit_snapshot,
        canonical,
        create_snapshot,
        declared_paths,
        parse_request,
    )


MAX_CATALOG_BYTES = MAX_REQUEST_BYTES = 262144
MAX_RESULT_BYTES = 65536
PROFILES = {"showcase_v1": "web", "snake_v1": "game"}
VARIANTS = frozenset({"normal", "missing_handler", "hang"})
CHECK_FIELDS = frozenset({"sandbox", "desktop_layout", "mobile_layout", "primary_action", "secondary_action", "no_page_errors", "no_unexpected_requests"})
_DIAGNOSTIC_SCRIPTS = {
    "missing_handler": b"// ADIX fixed public diagnostic: intentionally no event handlers.\n",
    "hang": b"// ADIX fixed public diagnostic: parent deadline must terminate this.\nwhile (true) {}\n",
}


class BrowserContractError(SourceContractError):
    """Safe fixed error codes only; never source, paths or raw exception text."""


def _require(condition, code):
    if not condition:
        raise BrowserContractError(code)


def _json(raw, maximum, code):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            _require(key not in value, code)
            value[key] = item
        return value

    def nonfinite(_value):
        raise BrowserContractError(code)

    try:
        _require(type(raw) is bytes and 0 < len(raw) <= maximum, code)
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=nonfinite)
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise BrowserContractError(code) from None


def _snapshot(value):
    code = "browser_catalog_invalid"
    try:
        _require(type(value) is dict and value.keys() == {"files", "sha256"}, code)
        _require(type(value["files"]) is list and len(value["files"]) == 3, code)
        files = []
        for item in value["files"]:
            _require(type(item) is dict and item.keys() == {"path", "content_base64", "sha256", "size_bytes"}, code)
            files.append(SourceFile(**item))
        return SourceSnapshot(tuple(files), value["sha256"])
    except (ValueError, TypeError, KeyError, RecursionError):
        raise BrowserContractError(code) from None


def _catalog(catalog):
    code = "browser_catalog_invalid"
    try:
        _require(type(catalog) is dict and catalog.keys() == PROFILES.keys(), code)
        for profile, target in PROFILES.items():
            value = catalog[profile]
            _require(type(value) is SourceSnapshot, code)
            checked = _snapshot(value.to_dict())
            expected = {"index.html", "styles.css", "app.js" if target == "web" else "game.js"}
            _require({item.path for item in checked.files} == expected, code)
            index = next(item.data() for item in checked.files if item.path == "index.html")
            _require(set(declared_paths(index)) == expected, code)
            checks = audit_snapshot(checked, target)
            _require(all(checks[key] for key in ("valid_document", "local_assets", "has_stylesheet", "has_javascript")), code)
            _require(target != "game" or checks["has_canvas"], code)
        return catalog
    except (ValueError, TypeError, KeyError, StopIteration, RecursionError):
        raise BrowserContractError(code) from None


def load_catalog(raw):
    """Load fixed public snapshot bytes; the caller owns its source/image pin."""
    code = "browser_catalog_invalid"
    value = _json(raw, MAX_CATALOG_BYTES, code)
    _require(type(value) is dict and value.keys() == {"schema_version", "profiles"}, code)
    _require(type(value["schema_version"]) is int and value["schema_version"] == 1, code)
    profiles = value["profiles"]
    _require(type(profiles) is dict and profiles.keys() == PROFILES.keys(), code)
    return _catalog({profile: _snapshot(snapshot) for profile, snapshot in profiles.items()})


def catalog_snapshot(catalog, profile, variant="normal"):
    """Only exact normal snapshots or fixed public diagnostic scripts are admitted."""
    code = "browser_template_untrusted"
    _require(type(profile) is str and profile in PROFILES, code)
    _require(type(variant) is str and variant in VARIANTS, code)
    snapshot = _catalog(catalog)[profile]
    if variant == "normal":
        return snapshot
    script = "app.js" if profile == "showcase_v1" else "game.js"
    return create_snapshot({item.path: _DIAGNOSTIC_SCRIPTS[variant] if item.path == script else item.data() for item in snapshot.files})


@dataclass(frozen=True, slots=True)
class BrowserRequest:
    audit: AuditRequest
    profile: str
    variant: str

    def __post_init__(self):
        code = "browser_request_invalid"
        try:
            _require(type(self.audit) is AuditRequest, code)
            parse_request(self.audit.to_bytes())
            _require(type(self.profile) is str and self.profile in PROFILES, code)
            _require(type(self.variant) is str and self.variant in VARIANTS, code)
            _require(self.audit.target == PROFILES[self.profile], code)
            _require(len(self.to_bytes()) <= MAX_REQUEST_BYTES, code)
        except (ValueError, TypeError, KeyError, RecursionError):
            raise BrowserContractError(code) from None

    @property
    def run_id(self):
        return self.audit.run_id

    @property
    def snapshot(self):
        return self.audit.snapshot

    @property
    def target(self):
        return self.audit.target

    def to_dict(self):
        return {"schema_version": 1, "kind": "template_browser_verify", "profile": self.profile,
                "variant": self.variant, "audit": self.audit.to_dict()}

    def to_bytes(self):
        return canonical(self.to_dict())


def make_browser_request(audit, profile, variant, catalog):
    value = BrowserRequest(audit, profile, variant)
    _require(value.snapshot == catalog_snapshot(catalog, profile, variant), "browser_template_untrusted")
    return value


def parse_browser_request(raw, catalog):
    code = "browser_request_invalid"
    value = _json(raw, MAX_REQUEST_BYTES, code)
    try:
        _require(type(value) is dict and value.keys() == {"schema_version", "kind", "profile", "variant", "audit"}, code)
        _require(type(value["schema_version"]) is int and value["schema_version"] == 1 and value["kind"] == "template_browser_verify", code)
        audit = parse_request(canonical(value["audit"]))
        return make_browser_request(audit, value["profile"], value["variant"], catalog)
    except (ValueError, TypeError, KeyError, RecursionError):
        raise BrowserContractError(code) from None


def validate_browser_result(raw, request):
    code = "browser_result_invalid"
    try:
        _require(type(request) is BrowserRequest, code)
        BrowserRequest(request.audit, request.profile, request.variant)
        value = _json(raw, MAX_RESULT_BYTES, code)
        _require(type(value) is dict and value.keys() == {
            "schema_version", "kind", "run_id", "binding", "profile", "variant", "snapshot_sha256",
            "artifact_digests", "checks", "browser_version", "verified", "verification_level", "runtime_exercised",
        }, code)
        _require(type(value["schema_version"]) is int and value["schema_version"] == 1, code)
        _require(value["kind"] == "template_browser_result" and value["run_id"] == request.run_id
                 and value["profile"] == request.profile and value["variant"] == request.variant
                 and value["snapshot_sha256"] == request.snapshot.sha256, code)
        binding = request.audit.to_dict()["binding"]
        _require(type(value["binding"]) is dict and value["binding"] == binding, code)
        _require(all(type(value["binding"][key]) is type(item) for key, item in binding.items()), code)
        expected = {item.path: item.sha256 for item in request.snapshot.files}
        _require(type(value["artifact_digests"]) is dict and value["artifact_digests"] == expected, code)
        checks = value["checks"]
        _require(type(checks) is dict and checks.keys() == CHECK_FIELDS and all(type(item) is bool for item in checks.values()), code)
        _require(type(value["verified"]) is bool and value["verified"] == all(checks.values()), code)
        version = value["browser_version"]
        _require(type(version) is str and re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,6}){1,3}", version) is not None, code)
        _require(value["verification_level"] == "browser_template_v1" and value["runtime_exercised"] is True, code)
        return value
    except (ValueError, TypeError, KeyError, RecursionError):
        raise BrowserContractError(code) from None
