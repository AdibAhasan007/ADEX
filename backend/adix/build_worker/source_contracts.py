"""Pure bounded source-as-data contracts; no filesystem, process or environment I/O."""

import base64
from dataclasses import dataclass, field
import hashlib
from html.parser import HTMLParser
import json
import re
import unicodedata
from urllib.parse import urlsplit
import uuid


MAX_FILE_BYTES = 32768
MAX_TOTAL_BYTES = 131072
MAX_REQUEST_BYTES = 262144
MAX_RESULT_BYTES = 65536
BINDING_FIELDS = frozenset(
    {
        "task_id",
        "project_id",
        "attempt_id",
        "source_request_id",
        "scope_id",
        "goal_sha256",
        "spec_sha256",
        "cancel_generation",
        "task_generation",
    }
)
CHECK_FIELDS = frozenset(
    {"valid_document", "local_assets", "has_stylesheet", "has_javascript", "has_canvas"}
)
_DEVICES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *[f"COM{n}" for n in range(1, 10)],
    *[f"LPT{n}" for n in range(1, 10)],
}
_PRIVATE_WORDS = {
    "credential",
    "credentials",
    "secret",
    "secrets",
    "token",
    "tokens",
    "password",
    "passwords",
    "key",
    "keys",
    "private",
}


class SourceContractError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Bounded source contract unavailable ({code}).")


def _require(condition, code):
    if not condition:
        raise SourceContractError(code)


def canonical(value):
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
        ).encode("utf-8")
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise SourceContractError("source_json_invalid") from None


def _sha(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def valid_path(value):
    code = "source_path_invalid"
    _require(isinstance(value, str) and 1 <= len(value) <= 200 and value.isascii(), code)
    parts = value.split("/")
    _require(
        all(
            re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,79}", part)
            and not part.endswith(".")
            and part.split(".", 1)[0].upper() not in _DEVICES
            for part in parts
        ),
        code,
    )
    for part in parts:
        stem = part.rsplit(".", 1)[0] if "." in part else part
        words = re.findall(r"[a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", stem).lower())
        _require(not _PRIVATE_WORDS.intersection(words), code)
    _require("." in parts[-1] and value.rsplit(".", 1)[-1].lower() in {"html", "js", "css"}, code)
    return value


def _text(raw):
    try:
        _require(type(raw) is bytes and 1 <= len(raw) <= MAX_FILE_BYTES, "source_snapshot_invalid")
        value = raw.decode("utf-8")
        _require(
            not any(
                unicodedata.category(char) in {"Cc", "Cs"} and char not in "\r\n\t"
                for char in value
            ),
            "source_snapshot_invalid",
        )
        return value
    except UnicodeError:
        raise SourceContractError("source_snapshot_invalid") from None


@dataclass(frozen=True, slots=True)
class SourceFile:
    path: str
    content_base64: str = field(repr=False)
    sha256: str
    size_bytes: int

    def __post_init__(self):
        valid_path(self.path)
        self.data()

    def data(self):
        code = "source_snapshot_invalid"
        try:
            _require(
                isinstance(self.content_base64, str)
                and len(self.content_base64) <= 43692
                and _sha(self.sha256)
                and type(self.size_bytes) is int
                and 1 <= self.size_bytes <= MAX_FILE_BYTES,
                code,
            )
            raw = base64.b64decode(self.content_base64, validate=True)
            _require(
                base64.b64encode(raw).decode("ascii") == self.content_base64
                and len(raw) == self.size_bytes
                and hashlib.sha256(raw).hexdigest() == self.sha256,
                code,
            )
            _text(raw)
            return raw
        except (ValueError, TypeError, UnicodeError):
            raise SourceContractError(code) from None

    def to_dict(self):
        return {
            "path": self.path,
            "content_base64": self.content_base64,
            "sha256": self.sha256,
            "size_bytes": self.size_bytes,
        }


def _manifest(files):
    return {
        "schema_version": 1,
        "files": [
            {"path": item.path, "sha256": item.sha256, "size_bytes": item.size_bytes}
            for item in files
        ],
    }


@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    files: tuple[SourceFile, ...]
    sha256: str

    def __post_init__(self):
        code = "source_snapshot_invalid"
        _require(
            type(self.files) is tuple
            and 1 <= len(self.files) <= 16
            and all(type(item) is SourceFile for item in self.files)
            and _sha(self.sha256),
            code,
        )
        paths = tuple(item.path for item in self.files)
        _require(
            paths == tuple(sorted(paths))
            and len({path.casefold() for path in paths}) == len(paths)
            and "index.html" in paths
            and sum(len(item.data()) for item in self.files) <= MAX_TOTAL_BYTES,
            code,
        )
        _require(hashlib.sha256(canonical(_manifest(self.files))).hexdigest() == self.sha256, code)

    def to_dict(self):
        return {"files": [item.to_dict() for item in self.files], "sha256": self.sha256}


def create_snapshot(files):
    _require(isinstance(files, dict) and 1 <= len(files) <= 16, "source_snapshot_invalid")
    for path, raw in files.items():
        valid_path(path)
        _text(raw)
    checked = tuple(
        SourceFile(
            path, base64.b64encode(raw).decode("ascii"), hashlib.sha256(raw).hexdigest(), len(raw)
        )
        for path, raw in sorted(files.items())
    )
    return SourceSnapshot(checked, hashlib.sha256(canonical(_manifest(checked))).hexdigest())


def _snapshot(value):
    code = "source_snapshot_invalid"
    try:
        _require(
            isinstance(value, dict)
            and value.keys() == {"files", "sha256"}
            and isinstance(value["files"], list)
            and 1 <= len(value["files"]) <= 16,
            code,
        )
        records = []
        for item in value["files"]:
            _require(
                isinstance(item, dict)
                and item.keys() == {"path", "content_base64", "sha256", "size_bytes"},
                code,
            )
            records.append(SourceFile(**item))
        return SourceSnapshot(tuple(records), value["sha256"])
    except (ValueError, TypeError, KeyError):
        raise SourceContractError(code) from None


def _uuid(value):
    try:
        return isinstance(value, str) and len(value) == 36 and str(uuid.UUID(value)) == value
    except (ValueError, TypeError, AttributeError):
        return False


def _binding(value):
    code = "source_request_invalid"
    _require(isinstance(value, dict) and value.keys() == BINDING_FIELDS, code)
    _require(
        all(
            isinstance(value[key], str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", value[key])
            for key in ("task_id", "project_id")
        ),
        code,
    )
    _require(
        all(_uuid(value[key]) for key in ("attempt_id", "source_request_id", "scope_id")), code
    )
    _require(all(_sha(value[key]) for key in ("goal_sha256", "spec_sha256")), code)
    _require(
        all(
            type(value[key]) is int and 0 <= value[key] <= 2**31 - 1
            for key in ("cancel_generation", "task_generation")
        ),
        code,
    )
    return tuple(sorted(value.items()))


@dataclass(frozen=True, slots=True)
class AuditRequest:
    run_id: str
    binding: tuple[tuple[str, str | int], ...]
    target: str
    snapshot: SourceSnapshot

    def __post_init__(self):
        code = "source_request_invalid"
        try:
            _require(
                _uuid(self.run_id)
                and self.target in {"web", "game"}
                and type(self.binding) is tuple
                and all(type(pair) is tuple and len(pair) == 2 for pair in self.binding),
                code,
            )
            _require(
                self.binding == _binding(dict(self.binding))
                and len(self.binding) == len(BINDING_FIELDS),
                code,
            )
            _require(type(self.snapshot) is SourceSnapshot, code)
            _snapshot(self.snapshot.to_dict())
            _require(len(self.to_bytes()) <= MAX_REQUEST_BYTES, code)
        except (ValueError, TypeError, KeyError):
            raise SourceContractError(code) from None

    def to_dict(self):
        return {
            "schema_version": 1,
            "kind": "source_audit",
            "run_id": self.run_id,
            "binding": dict(self.binding),
            "target": self.target,
            "snapshot": self.snapshot.to_dict(),
        }

    def to_bytes(self):
        return canonical(self.to_dict())


def make_request(run_id, binding, target, snapshot):
    _require(type(snapshot) is SourceSnapshot, "source_request_invalid")
    return AuditRequest(run_id, _binding(binding), target, _snapshot(snapshot.to_dict()))


def _json(raw, maximum):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            _require(key not in value, "source_json_invalid")
            value[key] = item
        return value

    def no_constant(_value):
        raise SourceContractError("source_json_invalid")

    try:
        _require(type(raw) is bytes and 1 <= len(raw) <= maximum, "source_json_invalid")
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=no_constant)
    except (ValueError, TypeError, UnicodeError, RecursionError):
        raise SourceContractError("source_json_invalid") from None


def parse_request(raw):
    value = _json(raw, MAX_REQUEST_BYTES)
    code = "source_request_invalid"
    _require(
        isinstance(value, dict)
        and value.keys() == {"schema_version", "kind", "run_id", "binding", "target", "snapshot"},
        code,
    )
    _require(
        type(value["schema_version"]) is int
        and value["schema_version"] == 1
        and value["kind"] == "source_audit",
        code,
    )
    return make_request(
        value["run_id"], value["binding"], value["target"], _snapshot(value["snapshot"])
    )


class _HTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.closed, self.assets = set(), set(), []
        self.doctype, self.title = False, ""
        self.in_title = self.in_script = self.in_style = False
        self.inline_script = self.inline_style = False

    def handle_decl(self, value):
        if value.strip().lower() == "doctype html":
            self.doctype = True

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        values = dict(attrs)
        if tag == "title":
            self.in_title = True
        if tag == "script":
            self.in_script = True
            if values.get("src"):
                self.assets.append(("script", values["src"]))
        if tag == "style":
            self.in_style = True
        if tag == "link" and "stylesheet" in (values.get("rel") or "").lower().split():
            self.assets.append(("style", values.get("href") or ""))

    def handle_endtag(self, tag):
        self.closed.add(tag)
        if tag == "title":
            self.in_title = False
        if tag == "script":
            self.in_script = False
        if tag == "style":
            self.in_style = False

    def handle_data(self, value):
        if self.in_title:
            self.title += value
        if self.in_script and value.strip():
            self.inline_script = True
        if self.in_style and value.strip():
            self.inline_style = True


def _html(index):
    parser = _HTML()
    try:
        parser.feed(_text(index))
        parser.close()
        return parser
    except (ValueError, UnicodeError, RecursionError):
        raise SourceContractError("source_html_invalid") from None


def _asset_paths(parser):
    paths = {"index.html"}
    aliases = {"index.html": "index.html"}
    for kind, reference in parser.assets:
        try:
            url = urlsplit(reference)
            _require(not url.scheme and not url.netloc and bool(url.path), "source_html_invalid")
            path = valid_path(url.path)
            _require(
                path.lower().endswith(".js" if kind == "script" else ".css"), "source_html_invalid"
            )
            _require(
                path.casefold() not in aliases or aliases[path.casefold()] == path,
                "source_html_invalid",
            )
            aliases[path.casefold()] = path
            paths.add(path)
            _require(len(paths) <= 16, "source_html_invalid")
        except (ValueError, TypeError):
            raise SourceContractError("source_html_invalid") from None
    return tuple(sorted(paths))


def declared_paths(index):
    return _asset_paths(_html(index))


def audit_snapshot(snapshot, target):
    _require(
        type(snapshot) is SourceSnapshot and target in {"web", "game"}, "source_request_invalid"
    )
    checked = _snapshot(snapshot.to_dict())
    files = {item.path: item.data() for item in checked.files}
    parser = _html(files["index.html"])
    tags = {"html", "head", "title", "body"}
    local_assets = True
    try:
        paths = _asset_paths(parser)
        local_assets = all(
            path in files and bool(files[path].strip()) for path in paths if path != "index.html"
        )
    except SourceContractError:
        local_assets = False
    return {
        "valid_document": bool(
            parser.doctype
            and tags <= parser.tags
            and tags <= parser.closed
            and parser.title.strip()
        ),
        "local_assets": local_assets,
        "has_stylesheet": bool(
            parser.inline_style or any(kind == "style" for kind, _path in parser.assets)
        ),
        "has_javascript": bool(
            parser.inline_script or any(kind == "script" for kind, _path in parser.assets)
        ),
        "has_canvas": "canvas" in parser.tags,
    }


def validate_result(raw, request):
    code = "source_result_invalid"
    _require(type(request) is AuditRequest, code)
    checked = parse_request(request.to_bytes())
    value = _json(raw, MAX_RESULT_BYTES)
    _require(
        isinstance(value, dict)
        and value.keys()
        == {
            "schema_version",
            "kind",
            "run_id",
            "binding",
            "target",
            "snapshot_sha256",
            "artifact_digests",
            "checks",
            "verified",
            "verification_level",
            "runtime_exercised",
        },
        code,
    )
    _require(
        type(value["schema_version"]) is int
        and value["schema_version"] == 1
        and value["kind"] == "source_audit_result"
        and value["run_id"] == checked.run_id
        and _binding(value["binding"]) == checked.binding
        and value["target"] == checked.target
        and value["snapshot_sha256"] == checked.snapshot.sha256,
        code,
    )
    digests = {item.path: item.sha256 for item in checked.snapshot.files}
    _require(
        isinstance(value["artifact_digests"], dict) and value["artifact_digests"] == digests, code
    )
    checks = value["checks"]
    _require(
        isinstance(checks, dict)
        and checks.keys() == CHECK_FIELDS
        and all(type(item) is bool for item in checks.values()),
        code,
    )
    _require(checks == audit_snapshot(checked.snapshot, checked.target), code)
    verified = (
        checks["valid_document"]
        and checks["local_assets"]
        and (checked.target == "web" or checks["has_canvas"] and checks["has_javascript"])
    )
    _require(
        type(value["verified"]) is bool
        and value["verified"] == verified
        and value["verification_level"] == "structural"
        and value["runtime_exercised"] is False,
        code,
    )
    return value
