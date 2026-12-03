"""Pure fixed public browser protocol; no browser, native worker or private files."""

import ast
from dataclasses import FrozenInstanceError
import importlib.util
import json
from pathlib import Path
import sys
import uuid

import pytest

from adix.build_worker.browser_contracts import (
    BrowserContractError,
    catalog_snapshot,
    load_catalog,
    make_browser_request,
    parse_browser_request,
    validate_browser_result,
)
from adix.build_worker.source_contracts import canonical, create_snapshot, make_request
from adix.builders.game import GameBuilder
from adix.builders.web import WebBuilder


MODULE = Path(__file__).parents[1] / "adix/build_worker"
CHECKS = {"sandbox", "desktop_layout", "mobile_layout", "primary_action", "secondary_action", "no_page_errors", "no_unexpected_requests"}


@pytest.fixture
def catalog():
    return load_catalog((MODULE / "browser_image/templates.json").read_bytes())


def binding():
    return {"task_id": "public_task", "project_id": "public_project", "attempt_id": str(uuid.uuid4()),
            "source_request_id": str(uuid.uuid4()), "scope_id": str(uuid.uuid4()), "goal_sha256": "a" * 64,
            "spec_sha256": "b" * 64, "cancel_generation": 0, "task_generation": 0}


def request(catalog, profile="showcase_v1", variant="normal"):
    audit = make_request(str(uuid.uuid4()), binding(), "web" if profile == "showcase_v1" else "game",
                         catalog_snapshot(catalog, profile, variant))
    return make_browser_request(audit, profile, variant, catalog)


def result(value):
    return {"schema_version": 1, "kind": "template_browser_result", "run_id": value.run_id,
            "binding": value.audit.to_dict()["binding"], "profile": value.profile, "variant": value.variant,
            "snapshot_sha256": value.audit.snapshot.sha256,
            "artifact_digests": {item.path: item.sha256 for item in value.snapshot.files},
            "checks": {name: True for name in CHECKS}, "browser_version": "145.0.7632.6", "verified": True,
            "verification_level": "browser_template_v1", "runtime_exercised": True}


@pytest.mark.parametrize("profile,title,prompt,builder", [
    ("showcase_v1", "ADIX Public Showcase", "Public offline showcase verification.", WebBuilder),
    ("snake_v1", "ADIX Public Snake", "Public offline snake verification.", GameBuilder),
])
def test_catalog_is_the_exact_actual_builder_three_file_output(catalog, profile, title, prompt, builder):
    class RecordingManager:
        def __init__(self):
            self.files = {}

        def write_file(self, _project_id, name, value):
            if name != "manifest.json":
                self.files[name] = value.encode("utf-8") if isinstance(value, str) else value

    manager = RecordingManager()
    builder.scaffold(manager, "public_fixture", title, prompt)
    assert catalog_snapshot(catalog, profile) == create_snapshot(manager.files)
    assert len(catalog[profile].files) == 3


@pytest.mark.parametrize("profile", ["showcase_v1", "snake_v1"])
@pytest.mark.parametrize("variant", ["normal", "missing_handler", "hang"])
def test_each_known_profile_variant_roundtrips_and_is_immutable(catalog, profile, variant):
    value = request(catalog, profile, variant)
    checked = parse_browser_request(value.to_bytes(), catalog)
    assert checked == value and value.run_id == value.audit.run_id
    assert value.target == value.audit.target and value.snapshot == value.audit.snapshot
    with pytest.raises(FrozenInstanceError):
        value.profile = "other"


@pytest.mark.parametrize("profile", ["showcase_v1", "snake_v1"])
def test_diagnostics_change_only_the_known_script_and_do_not_mutate_catalog(catalog, profile):
    normal = {item.path: item.data() for item in catalog_snapshot(catalog, profile).files}
    for variant in ("missing_handler", "hang"):
        diagnostic = {item.path: item.data() for item in catalog_snapshot(catalog, profile, variant).files}
        changed = {path for path in normal if normal[path] != diagnostic[path]}
        assert changed == {"app.js" if profile == "showcase_v1" else "game.js"}
    assert {item.path: item.data() for item in catalog_snapshot(catalog, profile).files} == normal


@pytest.mark.parametrize("profile,variant", [("unknown", "normal"), ("showcase_v1", "custom"), (None, "normal"), ("snake_v1", {})])
def test_unknown_profile_or_variant_rejects(catalog, profile, variant):
    with pytest.raises(BrowserContractError):
        catalog_snapshot(catalog, profile, variant)


@pytest.mark.parametrize("path", ["index.html", "styles.css", "app.js"])
def test_any_snapshot_change_rejects_before_browser_even_with_matching_new_hashes(catalog, path):
    files = {item.path: item.data() for item in catalog["showcase_v1"].files}
    files[path] += b"\n<!-- Public mutation -->" if path.endswith("html") else b"\n/* Public mutation */"
    audit = make_request(str(uuid.uuid4()), binding(), "web", create_snapshot(files))
    with pytest.raises(BrowserContractError):
        make_browser_request(audit, "showcase_v1", "normal", catalog)


def test_profile_cannot_relabel_target_or_diagnostic_variant(catalog):
    normal = request(catalog)
    wrong = make_request(normal.run_id, binding(), "game", normal.snapshot)
    with pytest.raises(BrowserContractError):
        make_browser_request(wrong, "showcase_v1", "normal", catalog)
    with pytest.raises(BrowserContractError):
        make_browser_request(normal.audit, "showcase_v1", "missing_handler", catalog)


@pytest.mark.parametrize("patch", [{"command": "do not execute"}, {"schema_version": True}, {"kind": "source_audit"}, {"profile": "snake_v1"}, {"variant": "hang"}, {"audit": {}}])
def test_request_unknown_fields_wrong_schema_or_tampering_reject(catalog, patch):
    value = request(catalog).to_dict()
    value.update(patch)
    with pytest.raises(BrowserContractError):
        parse_browser_request(canonical(value), catalog)


@pytest.mark.parametrize("raw", [b"{}", b"null", b"[]", b"{", b'{}\x00', b'{"x":NaN}', b"x" * 262145],
                         ids=["empty", "null", "array", "truncated", "control", "nonfinite", "oversized"])
def test_request_malformed_or_oversized_input_rejects(catalog, raw):
    with pytest.raises(BrowserContractError):
        parse_browser_request(raw, catalog)


def test_duplicate_json_keys_reject_at_any_depth(catalog):
    raw = request(catalog).to_bytes().replace(b'"schema_version":1', b'"schema_version":1,"schema_version":1', 1)
    with pytest.raises(BrowserContractError):
        parse_browser_request(raw, catalog)
    raw = request(catalog).to_bytes().replace(b'"cancel_generation":0', b'"cancel_generation":0,"cancel_generation":0')
    with pytest.raises(BrowserContractError):
        parse_browser_request(raw, catalog)


@pytest.mark.parametrize("patch", [{"schema_version": True}, {"unexpected": True}, {"profiles": {}}, {"profiles": []}])
def test_catalog_schema_and_known_profile_set_are_exact(patch):
    value = json.loads((MODULE / "browser_image/templates.json").read_bytes())
    value.update(patch)
    with pytest.raises(BrowserContractError):
        load_catalog(canonical(value))


@pytest.mark.parametrize("patch", [{"sha256": "a" * 64}, {"extra": True}, {"files": []}])
def test_catalog_snapshot_hash_and_fields_are_validated(patch):
    value = json.loads((MODULE / "browser_image/templates.json").read_bytes())
    value["profiles"]["showcase_v1"].update(patch)
    with pytest.raises(BrowserContractError):
        load_catalog(canonical(value))


def test_result_preserves_exact_bindings_and_true_runtime_level(catalog):
    value = request(catalog)
    expected = result(value)
    assert validate_browser_result(canonical(expected), value) == expected
    expected["checks"]["primary_action"] = False
    expected["verified"] = False
    assert validate_browser_result(canonical(expected), value)["verified"] is False


@pytest.mark.parametrize("field,new", [
    ("schema_version", True), ("kind", "source_audit_result"), ("run_id", "00000000-0000-0000-0000-000000000000"),
    ("profile", "snake_v1"), ("variant", "hang"), ("snapshot_sha256", "0" * 64), ("artifact_digests", {}),
    ("checks", {"sandbox": True}), ("verified", False), ("runtime_exercised", False), ("runtime_exercised", 1),
    ("verification_level", "structural"), ("browser_version", "Chrome/145.0.0.1"), ("browser_version", "145"),
    ("browser_version", "145.0; print"), ("browser_version", None),
])
def test_result_tampering_and_false_semantics_reject(catalog, field, new):
    value = request(catalog)
    supplied = result(value)
    supplied[field] = new
    with pytest.raises(BrowserContractError):
        validate_browser_result(canonical(supplied), value)


def test_result_rejects_changed_attempt_numeric_checks_unknown_fields_and_duplicates(catalog):
    value = request(catalog)
    for mode in ("attempt", "check_type", "extra", "duplicate"):
        supplied = result(value)
        if mode == "attempt":
            supplied["binding"]["attempt_id"] = str(uuid.uuid4())
        if mode == "check_type":
            supplied["checks"]["sandbox"] = 1
        if mode == "extra":
            supplied["log"] = "No arbitrary output admitted."
        raw = canonical(supplied)
        if mode == "duplicate":
            raw = raw.replace(b'"verified":true', b'"verified":true,"verified":true')
        with pytest.raises(BrowserContractError):
            validate_browser_result(raw, value)
    with pytest.raises(BrowserContractError):
        validate_browser_result(b" " * 65537, value)


def test_contract_imports_no_filesystem_process_network_or_environment_modules():
    tree = ast.parse((MODULE / "browser_contracts.py").read_text(encoding="utf-8"))
    modules = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    modules.update(alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names)
    assert modules <= {"dataclasses", "json", "re", "source_contracts"}


def test_protected_image_can_load_the_same_contract_as_a_top_level_module(monkeypatch):
    from adix.build_worker import source_contracts

    name = "adix_browser_contract_standalone_fixture"
    spec = importlib.util.spec_from_file_location(name, MODULE / "browser_contracts.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "source_contracts", source_contracts)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    supplied = module.load_catalog((MODULE / "browser_image/templates.json").read_bytes())
    assert supplied["snake_v1"].sha256 == load_catalog((MODULE / "browser_image/templates.json").read_bytes())["snake_v1"].sha256
