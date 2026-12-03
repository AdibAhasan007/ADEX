"""Only current owned gateway effects and observed artifact checks can pass."""

import hashlib
import json

import pytest

from adix.agent.contracts import AgentStep, ToolCall, ToolResult
from adix.agent.tools import ToolGateway
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import scoped_authority
from test_task_spec_persistence import payload, spec


@pytest.fixture
def verification_env(tmp_path):
    workspace = WorkspaceManager(tmp_path / "work")
    _, authority = scoped_authority(workspace)
    authority.claim()
    return workspace, ToolGateway(workspace), authority


def task_spec(criterion):
    value = payload()
    value["acceptance_criteria"] = [{"id": criterion, "description": "Only the named bounded check."}]
    return spec(value)


def verify(env, history, criterion, artifacts=None, attempt_id=None):
    from adix.agent.verification import CompletionVerifier
    workspace, _, authority = env
    return CompletionVerifier().verify(task_spec(criterion), history, artifacts or [], task_id=authority.task_id,
                                       attempt_id=attempt_id or authority.source_request_id,
                                       project_id=authority.project_id, workspace=workspace)


async def dispatch(env, name, arguments, history):
    _, gateway, authority = env
    call = ToolCall(f"call_{len(history)}", name, arguments)
    result = await gateway.dispatch(call, authority)
    history.append(AgentStep(len(history) + 1, "Fixture action", call, result))
    return result


@pytest.mark.anyio
async def test_filenames_and_preexisting_html_cannot_pass_web_verification(verification_env):
    workspace, _, authority = verification_env
    workspace.write_file(authority.project_id, "index.html", "not an HTML document")
    history = []
    checked = await dispatch(verification_env, "verify_project", {"target": "web"}, history)
    assert checked.success
    assert checked.output["verified"] is False
    records = verify(verification_env, history, "web_structure", ["index.html", "invented evidence"])
    assert len(records) == 1 and not records[0].passed


@pytest.mark.anyio
@pytest.mark.parametrize("target,criterion", [("web", "web_structure"), ("game", "game_structure")])
async def test_real_scaffold_and_structural_check_produce_current_digest_records(verification_env, target, criterion):
    history = []
    made = await dispatch(verification_env, "create_project", {"target": target, "title": "Fixture", "prompt": "Public fixture"}, history)
    checked = await dispatch(verification_env, "verify_project", {"target": target}, history)
    assert made.success and checked.success and checked.output["verified"]
    assert checked.output["verification_level"] == "structural"
    assert "runtime" in checked.output["verdict"].lower()
    records = verify(verification_env, history, criterion, made.output["files_created"])
    assert len(records) == 1 and records[0].passed
    record = records[0].to_dict()
    assert record["attempt_id"] == verification_env[2].source_request_id
    assert record["artifact_digests"]["index.html"] == hashlib.sha256(
        (verification_env[0].base_dir / verification_env[2].project_id / "index.html").read_bytes()).hexdigest()


@pytest.mark.anyio
@pytest.mark.parametrize("tamper", ["content", "asset_missing", "fake_result", "wrong_attempt"])
async def test_old_or_tampered_evidence_cannot_pass_current_completion(verification_env, tamper):
    workspace, _, authority = verification_env
    history = []
    made = await dispatch(verification_env, "create_project", {"target": "web", "title": "Fixture", "prompt": "Public fixture"}, history)
    await dispatch(verification_env, "verify_project", {"target": "web"}, history)
    if tamper == "content":
        workspace.write_file(authority.project_id, "index.html", "Edited after verification")
    elif tamper == "asset_missing":
        (workspace.base_dir / authority.project_id / "app.js").unlink()
    elif tamper == "fake_result":
        result = history[-1].tool_result
        history[-1].tool_result = ToolResult(result.call_id, result.tool_name, True, dict(result.output))
    records = verify(verification_env, history, "web_structure", made.output["files_created"],
                     attempt_id="different-attempt" if tamper == "wrong_attempt" else None)
    assert not records[0].passed


@pytest.mark.anyio
async def test_a_structural_check_does_not_establish_browser_behavior(verification_env):
    history = []
    await dispatch(verification_env, "create_project", {"target": "web", "title": "Fixture", "prompt": "Public fixture"}, history)
    await dispatch(verification_env, "verify_project", {"target": "web"}, history)
    record = verify(verification_env, history, "browser_behavior")[0]
    assert record.passed is False and "unavailable" in record.summary.lower()


@pytest.mark.anyio
async def test_verify_only_cannot_claim_a_preexisting_scaffold_as_new_work(verification_env):
    from adix.builders import WebBuilder
    workspace, _, authority = verification_env
    WebBuilder.scaffold(workspace, authority.project_id, "Fixture", "Public fixture")
    history = []
    await dispatch(verification_env, "verify_project", {"target": "web"}, history)
    assert not verify(verification_env, history, "web_structure")[0].passed


@pytest.mark.anyio
async def test_written_artifact_requires_actual_gateway_effect_and_current_bytes(verification_env):
    workspace, _, authority = verification_env
    history = []
    result = await dispatch(verification_env, "write_file", {"rel_path": "answer.txt", "content": "Observed output"}, history)
    assert result.success
    record = verify(verification_env, history, "artifact_write")[0]
    assert record.passed and record.to_dict()["artifact_digests"]["answer.txt"] == hashlib.sha256(b"Observed output").hexdigest()
    workspace.write_file(authority.project_id, "answer.txt", "Changed")
    assert not verify(verification_env, history, "artifact_write")[0].passed


@pytest.mark.anyio
async def test_organization_manifest_checks_original_and_copied_content(verification_env):
    workspace, _, authority = verification_env
    workspace.write_file(authority.project_id, "notes.md", "Public source notes")
    history = []
    result = await dispatch(verification_env, "organize_workspace", {}, history)
    assert result.success and verify(verification_env, history, "organization_manifest")[0].passed
    manifest_path = workspace.base_dir / authority.project_id / result.output["manifest_path"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    workspace.write_file(authority.project_id, manifest["files"][0]["organized"], "Tampered copy")
    assert not verify(verification_env, history, "organization_manifest")[0].passed


@pytest.mark.anyio
async def test_summary_binds_observed_source_and_report(verification_env):
    workspace, _, authority = verification_env
    workspace.write_file(authority.project_id, "notes.md", "# Public notes\nThe team needs a draft. Review the draft tomorrow.")
    history = []
    result = await dispatch(verification_env, "summarize_document", {"rel_path": "notes.md"}, history)
    assert result.success and verify(verification_env, history, "document_summary")[0].passed
    workspace.write_file(authority.project_id, "notes.md", "Changed source")
    assert not verify(verification_env, history, "document_summary")[0].passed


@pytest.mark.anyio
@pytest.mark.parametrize("capacity", ["files", "total", "single"])
async def test_organization_capacity_is_checked_before_any_copy(verification_env, capacity):
    workspace, _, authority = verification_env
    if capacity == "files":
        sources = [(f"note_{i:02}.txt", "A") for i in range(49)]
    elif capacity == "total":
        sources = [(f"note_{i}.txt", "A" * 800_000) for i in range(4)]
    else:
        sources = [("a_safe.txt", "A"), ("z_large.txt", "B" * 1_000_001)]
    for path, content in sources:
        workspace.write_file(authority.project_id, path, content)
    result = await dispatch(verification_env, "organize_workspace", {}, [])
    assert not result.success
    assert not (workspace.base_dir / authority.project_id / "organized").exists()


@pytest.mark.anyio
async def test_all_organization_targets_are_preflighted_before_first_copy(verification_env, monkeypatch):
    workspace, _, authority = verification_env
    workspace.write_file(authority.project_id, "a_safe.txt", "A")
    workspace.write_file(authority.project_id, "z_blocked.txt", "B")
    original = workspace.resolve_safe_path
    def target_scope_trap(project_id, rel_path):
        if rel_path == "organized/documents/z_blocked.txt":
            raise PermissionError("Synthetic destination escape")
        return original(project_id, rel_path)
    monkeypatch.setattr(workspace, "resolve_safe_path", target_scope_trap)
    result = await dispatch(verification_env, "organize_workspace", {}, [])
    assert not result.success
    assert not (workspace.base_dir / authority.project_id / "organized").exists()


@pytest.mark.anyio
async def test_revoked_organization_cannot_copy_more_files_or_publish_manifest(verification_env, monkeypatch):
    workspace, _, authority = verification_env
    workspace.write_file(authority.project_id, "a.txt", "A")
    workspace.write_file(authority.project_id, "b.txt", "B")
    original, writes = workspace.write_file, []
    def revoke_after_one_copy(project, path, content):
        writes.append(path)
        result = original(project, path, content)
        authority.revoke()
        return result
    monkeypatch.setattr(workspace, "write_file", revoke_after_one_copy)
    result = await dispatch(verification_env, "organize_workspace", {}, [])
    assert not result.success and len(writes) == 1
    assert not (workspace.base_dir / authority.project_id / "organized" / "organization_manifest.json").exists()


@pytest.mark.anyio
@pytest.mark.parametrize("link_kind", ["source", "destination"])
async def test_organization_rejects_temporary_link_escape(verification_env, tmp_path, link_kind):
    workspace, _, authority = verification_env
    workspace.write_file(authority.project_id, "a_safe.txt", "A")
    root = workspace.base_dir / authority.project_id
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "fixture.txt").write_text("Outside fixture", encoding="utf-8")
    try:
        if link_kind == "source":
            (root / "z_source.txt").symlink_to(outside / "fixture.txt")
        else:
            (root / "organized").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Temporary symlink creation is unavailable for this Windows account.")
    result = await dispatch(verification_env, "organize_workspace", {}, [])
    assert not result.success
    assert (outside / "fixture.txt").read_text(encoding="utf-8") == "Outside fixture"
    assert not (outside / "documents").exists()
    assert not (root / "organized" / "documents" / "a_safe.txt").exists()


@pytest.mark.anyio
async def test_oversized_artifact_write_is_rejected_before_creating_file(verification_env):
    workspace, _, authority = verification_env
    result = await dispatch(verification_env, "write_file", {"rel_path": "large.txt", "content": "A" * 1_000_001}, [])
    assert not result.success
    assert not (workspace.base_dir / authority.project_id / "large.txt").exists()


@pytest.mark.anyio
async def test_summary_output_cannot_overwrite_its_source(verification_env):
    workspace, _, authority = verification_env
    original = "Public source must survive a mistaken output path."
    workspace.write_file(authority.project_id, "notes.md", original)
    result = await dispatch(verification_env, "summarize_document", {"rel_path": "notes.md", "output_rel_path": "notes.md"}, [])
    assert not result.success
    assert workspace.read_file(authority.project_id, "notes.md") == original
