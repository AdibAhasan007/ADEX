"""Pure public snapshot contracts: never reads a file or invokes source as code."""

import base64
from dataclasses import FrozenInstanceError
import hashlib
import json
import uuid

import pytest

from adix.build_worker.source_contracts import (
    SourceContractError,
    audit_snapshot,
    canonical,
    create_snapshot,
    declared_paths,
    make_request,
    parse_request,
    valid_path,
    validate_result,
)


HTML = b'<!doctype html><html><head><title>Public fixture</title><link rel="stylesheet" href="styles.css"></head><body><script src="app.js"></script></body></html>'
FILES = {
    "index.html": HTML,
    "styles.css": b"body{color:navy}",
    "app.js": b"throw new Error('Never executed');",
}


def binding(**patch):
    return {
        "task_id": "task_fixture",
        "project_id": "project_fixture",
        "attempt_id": str(uuid.uuid4()),
        "source_request_id": str(uuid.uuid4()),
        "scope_id": str(uuid.uuid4()),
        "goal_sha256": "a" * 64,
        "spec_sha256": "b" * 64,
        "cancel_generation": 0,
        "task_generation": 0,
        **patch,
    }


def request():
    return make_request(str(uuid.uuid4()), binding(), "web", create_snapshot(FILES))


def result(value):
    checks = audit_snapshot(value.snapshot, value.target)
    return {
        "schema_version": 1,
        "kind": "source_audit_result",
        "run_id": value.run_id,
        "binding": value.to_dict()["binding"],
        "target": value.target,
        "snapshot_sha256": value.snapshot.sha256,
        "artifact_digests": {item.path: item.sha256 for item in value.snapshot.files},
        "checks": checks,
        "verified": checks["valid_document"]
        and checks["local_assets"]
        and (value.target == "web" or checks["has_canvas"] and checks["has_javascript"]),
        "verification_level": "structural",
        "runtime_exercised": False,
    }


@pytest.mark.parametrize(
    "path",
    [
        "",
        "/index.html",
        "../index.html",
        "a/../x.js",
        "./app.js",
        "a//x.css",
        r"a\x.js",
        "C:index.html",
        ".env",
        ".private/x.js",
        "a/.hidden.js",
        "app.js.",
        "app .js",
        "NUL.js",
        "con.html",
        "a/COM1.css",
        "LPT9/file.js",
        "app%2Ejs",
        "x.py",
        "é.js",
        "a/",
        "a" * 81 + ".js",
        "js",
        "html",
        "css",
        "secrets.js",
        "credentials.js",
        "private-key.css",
        "assets/tokens/app.js",
        "password.html",
        "config/apiKey.js",
        "app.secret.js",
    ],
)
def test_noncanonical_or_unsupported_paths_are_rejected(path):
    with pytest.raises(SourceContractError):
        valid_path(path)


@pytest.mark.parametrize(
    "path",
    ["index.html", "app.js", "styles.css", "assets/keyboard.js", "monkey.js", "secretary.js"],
)
def test_ordinary_source_names_are_not_private_name_false_positives(path):
    assert valid_path(path) == path


def test_snapshot_is_sorted_exact_bytes_bounded_and_immutable():
    source = dict(FILES)
    snapshot = create_snapshot(source)
    assert tuple(item.path for item in snapshot.files) == tuple(sorted(FILES))
    source["app.js"] = b"changed after capture"
    assert next(item.data() for item in snapshot.files if item.path == "app.js") == FILES["app.js"]
    manifest = {
        "schema_version": 1,
        "files": [
            {"path": item.path, "sha256": item.sha256, "size_bytes": item.size_bytes}
            for item in snapshot.files
        ],
    }
    assert snapshot.sha256 == hashlib.sha256(canonical(manifest)).hexdigest()
    with pytest.raises(FrozenInstanceError):
        snapshot.sha256 = "c" * 64
    with pytest.raises(FrozenInstanceError):
        snapshot.files[0].path = "changed.js"


@pytest.mark.parametrize(
    "files",
    [
        {},
        {"app.js": b"public"},
        {"index.html": b""},
        {"index.html": b"a" * 32769},
        {"index.html": b"bad\0data"},
        {"index.html": b"bad\x7fdata"},
        {"index.html": b"\xff"},
        {"index.html": b"public", "INDEX.HTML": b"collision"},
        {"index.html": b"a", **{f"a{i}.js": b"x" for i in range(16)}},
        {"index.html": b"a" * 32768, **{f"a{i}.js": b"x" * 32768 for i in range(4)}},
    ],
)
def test_snapshot_bounds_and_aliases_are_rejected(files):
    with pytest.raises(SourceContractError):
        create_snapshot(files)


def test_request_roundtrip_preserves_immutable_binding_and_utf8_source():
    fixed = binding()
    snapshot = create_snapshot(
        {
            "index.html": "<!doctype html><html><head><title>বাংলা</title></head><body>Public\n\ttext</body></html>".encode()
        }
    )
    value = make_request(str(uuid.uuid4()), fixed, "web", snapshot)
    fixed["task_id"] = "modified"
    assert dict(value.binding)["task_id"] == "task_fixture"
    assert parse_request(value.to_bytes()) == value
    decoded = value.to_dict()
    decoded["binding"]["task_id"] = "other"
    assert value.to_dict()["binding"]["task_id"] == "task_fixture"


@pytest.mark.parametrize(
    "patch",
    [
        {"task_id": "../private"},
        {"project_id": "bad project"},
        {"attempt_id": "not-uuid"},
        {"source_request_id": ""},
        {"scope_id": "private"},
        {"goal_sha256": "A" * 64},
        {"spec_sha256": "x"},
        {"task_generation": True},
        {"cancel_generation": -1},
        {"task_generation": 2**31},
        {"owner_verified": True},
    ],
)
def test_provenance_binding_is_exact_and_never_an_authority_grant(patch):
    with pytest.raises(SourceContractError):
        make_request(str(uuid.uuid4()), binding(**patch), "web", create_snapshot(FILES))


@pytest.mark.parametrize(
    "mutation",
    [
        "extra",
        "schema_bool",
        "bad_target",
        "hash",
        "size_bool",
        "base64",
        "noncanonical_base64",
        "path",
        "order",
    ],
)
def test_wire_request_rejects_schema_or_file_tampering(mutation):
    value = request().to_dict()
    if mutation == "extra":
        value["commands"] = ["PRIVATE"]
    if mutation == "schema_bool":
        value["schema_version"] = True
    if mutation == "bad_target":
        value["target"] = "python"
    item = value["snapshot"]["files"][0]
    if mutation == "hash":
        item["sha256"] = "c" * 64
    if mutation == "size_bool":
        item["size_bytes"] = True
    if mutation == "base64":
        item["content_base64"] = "!private"
    if mutation == "noncanonical_base64":
        item["content_base64"] += "\n"
    if mutation == "path":
        item["path"] = "../PRIVATE.js"
    if mutation == "order":
        value["snapshot"]["files"].reverse()
    with pytest.raises(SourceContractError) as error:
        parse_request(canonical(value))
    assert "PRIVATE" not in str(error.value)


@pytest.mark.parametrize(
    "raw",
    [
        b"{}",
        b'{"schema_version":1,"schema_version":1}',
        b'{"x":NaN}',
        b'{"x":Infinity}',
        b"x" * 262145,
    ],
    ids=["empty-contract", "duplicate-key", "nan", "infinity", "oversized"],
)
def test_duplicate_nonfinite_invalid_or_oversized_json_is_rejected(raw):
    with pytest.raises(SourceContractError):
        parse_request(raw)


def test_html_audit_is_source_only_with_exact_declared_local_assets():
    snapshot = create_snapshot(FILES)
    assert declared_paths(HTML) == ("app.js", "index.html", "styles.css")
    checks = audit_snapshot(snapshot, "web")
    assert checks == {
        "valid_document": True,
        "local_assets": True,
        "has_stylesheet": True,
        "has_javascript": True,
        "has_canvas": False,
    }
    assert audit_snapshot(snapshot, "game")["has_canvas"] is False
    game = create_snapshot(
        {**FILES, "index.html": HTML.replace(b"<body>", b"<body><canvas></canvas>")}
    )
    assert audit_snapshot(game, "game")["has_canvas"] is True


@pytest.mark.parametrize(
    "reference",
    [
        "https://untrusted.invalid/app.js",
        "//untrusted.invalid/app.js",
        "../app.js",
        "./app.js",
        "app%2Ejs",
        "app.js/",
        r"a\app.js",
    ],
)
def test_unsupported_asset_references_are_not_fetched_and_fail_static_checks(reference):
    html = HTML.replace(b"app.js", reference.encode())
    with pytest.raises(SourceContractError):
        declared_paths(html)
    checks = audit_snapshot(create_snapshot({**FILES, "index.html": html}), "web")
    assert checks["local_assets"] is False


def test_empty_or_missing_asset_and_title_are_not_success():
    no_asset = create_snapshot({"index.html": HTML, "styles.css": b"body{}"})
    assert audit_snapshot(no_asset, "web")["local_assets"] is False
    empty_asset = create_snapshot({**FILES, "app.js": b"  \n "})
    assert audit_snapshot(empty_asset, "web")["local_assets"] is False
    no_title = create_snapshot({**FILES, "index.html": HTML.replace(b"Public fixture", b" ")})
    assert audit_snapshot(no_title, "web")["valid_document"] is False


def test_exact_result_is_revalidated_against_the_snapshot():
    value = request()
    expected = result(value)
    assert validate_result(canonical(expected), value) == expected


@pytest.mark.parametrize(
    "mutation",
    [
        "run",
        "attempt",
        "source",
        "snapshot",
        "artifact",
        "extra",
        "runtime",
        "level",
        "bool",
        "checks",
        "verified",
    ],
)
def test_result_cannot_substitute_provenance_claim_runtime_or_forge_checks(mutation):
    value = request()
    body = result(value)
    if mutation == "run":
        body["run_id"] = str(uuid.uuid4())
    if mutation == "attempt":
        body["binding"]["attempt_id"] = str(uuid.uuid4())
    if mutation == "source":
        body["binding"]["source_request_id"] = str(uuid.uuid4())
    if mutation == "snapshot":
        body["snapshot_sha256"] = "d" * 64
    if mutation == "artifact":
        body["artifact_digests"]["index.html"] = "e" * 64
    if mutation == "extra":
        body["stdout"] = "PRIVATE"
    if mutation == "runtime":
        body["runtime_exercised"] = True
    if mutation == "level":
        body["verification_level"] = "runtime"
    if mutation == "bool":
        body["checks"]["valid_document"] = 1
    if mutation == "checks":
        body["checks"]["has_canvas"] = True
    if mutation == "verified":
        body["verified"] = False
    with pytest.raises(SourceContractError) as error:
        validate_result(canonical(body), value)
    assert "PRIVATE" not in str(error.value)


def test_file_wire_payload_is_base64_of_original_utf8_bytes():
    value = create_snapshot(FILES).to_dict()
    for item in value["files"]:
        assert base64.b64decode(item["content_base64"], validate=True) == FILES[item["path"]]
    assert isinstance(json.loads(canonical(value)), dict)
