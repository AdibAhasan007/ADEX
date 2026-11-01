"""Synthetic scopes and browser auditor only; completion cannot be self-reported."""

import asyncio
import copy
from pathlib import Path
import uuid

import pytest

from adix.agent.contracts import AgentAuthority, AgentStep, ToolCall, ToolResult
from adix.agent.task_spec import parse_task_spec
from adix.agent.tools import TOOL_SCHEMAS, ToolGateway, gateway_attestation
from adix.agent.verification import CompletionVerifier
from adix.build_worker.browser_contracts import CHECK_FIELDS, catalog_snapshot, load_catalog
from adix.workspace.manager import WorkspaceManager
from authority_fixtures import scoped_authority
from test_task_spec_persistence import payload


CATALOG = Path(__file__).resolve().parents[1] / "adix/build_worker/browser_image/templates.json"


class FixtureBrowserAuditor:
    def __init__(self, snapshot):
        self.snapshot, self.calls = snapshot, []
        self.change = None
        self.patch = None

    async def verify(self, authority, profile):
        self.calls.append((authority, profile))
        await asyncio.sleep(0)
        if self.change:
            self.change()
        output = {
            "profile": profile,
            "verified": True,
            "verification_level": "browser_template_v1",
            "runtime_exercised": True,
            "checks": {name: True for name in CHECK_FIELDS},
            "artifact_digests": {item.path: item.sha256 for item in self.snapshot.files},
            "browser_audit": {
                "protocol": "browser-template-v1",
                "cleanup_verified": True,
                "run_id": str(uuid.uuid4()),
                "snapshot_sha256": self.snapshot.sha256,
            },
        }
        if self.patch:
            self.patch(output)
        return output


def environment(tmp_path, profile="showcase_v1"):
    workspace = WorkspaceManager(tmp_path / "workspace")
    snapshot = catalog_snapshot(load_catalog(CATALOG.read_bytes()), profile)
    value = payload()
    value["acceptance_criteria"] = [
        {
            "id": "browser_" + profile,
            "description": "Observe the fixed public template behavior only.",
        }
    ]
    spec = parse_task_spec(value)
    registry, authority = scoped_authority(
        workspace,
        task_spec=spec,
        allowed_tools={
            "write_file",
            "create_project",
            "verify_project",
            "verify_template_behavior",
        },
    )
    authority.claim()
    auditor = FixtureBrowserAuditor(snapshot)
    gateway = ToolGateway(workspace, browser_auditor=auditor)
    return workspace, registry, authority, spec, snapshot, auditor, gateway


async def dispatch(env, tool, args, history):
    authority, gateway = env[2], env[6]
    call = ToolCall(str(uuid.uuid4()), tool, args)
    result = await gateway.dispatch(call, authority)
    history.append(
        AgentStep(len(history), "Explicit synthetic fixture", tool_call=call, tool_result=result)
    )
    return result


async def owned_writes(env, history):
    for item in env[4].files:
        value = await dispatch(
            env, "write_file", {"rel_path": item.path, "content": item.data().decode()}, history
        )
        assert value.success


def verify(env, history, spec=None):
    workspace, _, authority, expected_spec = env[:4]
    return CompletionVerifier().verify(
        spec or expected_spec,
        history,
        [],
        task_id=authority.task_id,
        attempt_id=authority.source_request_id,
        project_id=authority.project_id,
        workspace=workspace,
    )[0]


def test_optional_browser_auditor_is_an_explicit_gateway_dependency(tmp_path):
    auditor = object()
    gateway = ToolGateway(WorkspaceManager(tmp_path), browser_auditor=auditor)
    assert gateway.browser_auditor is auditor
    schema = TOOL_SCHEMAS["verify_template_behavior"]["parameters"]
    assert schema["properties"]["profile"]["enum"] == ["showcase_v1", "snake_v1"]
    assert schema["required"] == ["profile"] and schema["additionalProperties"] is False


@pytest.mark.anyio
@pytest.mark.parametrize("profile", ["showcase_v1", "snake_v1"])
async def test_owned_template_browser_result_and_all_prior_writes_produce_distinct_record(
    tmp_path, profile
):
    env = environment(tmp_path, profile)
    history = []
    await owned_writes(env, history)
    result = await dispatch(env, "verify_template_behavior", {"profile": profile}, history)
    assert result.success and result.output["verified"]
    assert gateway_attestation(result, history[-1].tool_call).attempt_id == env[2].source_request_id
    record = verify(env, history)
    assert record.passed and len(record.artifact_digests) == 3
    assert (
        record.verifier_name == "adix-trusted-template-browser" and record.verifier_version == "1"
    )
    assert env[5].calls == [(env[2], profile)]


@pytest.mark.anyio
@pytest.mark.parametrize("profile", ["showcase_v1", "snake_v1"])
async def test_actual_owned_scaffold_covers_the_exact_three_browser_sources(tmp_path, profile):
    env = environment(tmp_path, profile)
    history = []
    title, prompt = (
        ("ADIX Public Showcase", "Public offline showcase verification.")
        if profile == "showcase_v1"
        else ("ADIX Public Snake", "Public offline snake verification.")
    )
    created = await dispatch(
        env,
        "create_project",
        {"target": "web" if profile == "showcase_v1" else "game", "title": title, "prompt": prompt},
        history,
    )
    assert created.success
    await dispatch(env, "verify_template_behavior", {"profile": profile}, history)
    assert verify(env, history).passed


@pytest.mark.anyio
async def test_unavailable_browser_auditor_never_falls_back_to_static_check(tmp_path, monkeypatch):
    env = environment(tmp_path)
    env[6].browser_auditor = None
    from adix.agent import tools

    monkeypatch.setattr(
        tools,
        "inspect_project_structure",
        lambda *_args, **_kwargs: pytest.fail("No static browser fallback"),
    )
    value = await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, [])
    assert not value.success and "unavailable" in value.error.lower()
    assert env[5].calls == []


@pytest.mark.anyio
@pytest.mark.parametrize("profile", [None, True, 1, [], "unknown", "../PRIVATE"])
async def test_invalid_profile_never_reaches_browser(tmp_path, profile):
    env = environment(tmp_path)
    value = await dispatch(env, "verify_template_behavior", {"profile": profile}, [])
    assert not value.success and env[5].calls == []
    assert "PRIVATE" not in value.error


@pytest.mark.anyio
async def test_forged_owner_and_revocation_after_browser_cannot_seal_success(tmp_path):
    env = environment(tmp_path)
    call = ToolCall("fixture", "verify_template_behavior", {"profile": "showcase_v1"})
    forged = AgentAuthority(
        env[2].task_id, env[2].project_id, frozenset({"verify_template_behavior"})
    )
    result = await env[6].dispatch(call, forged)
    assert not result.success and env[5].calls == []
    env[5].change = lambda: env[1].revoke(env[2])
    result = await env[6].dispatch(call, env[2])
    assert not result.success and gateway_attestation(result, call) is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    "patch",
    [
        "verified",
        "runtime",
        "level",
        "cleanup",
        "protocol",
        "check_false",
        "check_int",
        "missing_check",
        "extra_check",
        "profile",
        "snapshot",
        "run",
    ],
)
async def test_incomplete_or_claimed_browser_evidence_cannot_pass_completion(tmp_path, patch):
    env = environment(tmp_path)
    history = []
    await owned_writes(env, history)

    def alter(value):
        if patch == "verified":
            value["verified"] = False
        elif patch == "runtime":
            value["runtime_exercised"] = 1
        elif patch == "level":
            value["verification_level"] = "structural"
        elif patch == "cleanup":
            value["browser_audit"]["cleanup_verified"] = False
        elif patch == "protocol":
            value["browser_audit"]["protocol"] = "source-audit-v1"
        elif patch == "check_false":
            value["checks"]["sandbox"] = False
        elif patch == "check_int":
            value["checks"]["sandbox"] = 1
        elif patch == "missing_check":
            value["checks"].pop("sandbox")
        elif patch == "extra_check":
            value["checks"]["owner_verified"] = True
        elif patch == "profile":
            value["profile"] = "snake_v1"
        elif patch == "snapshot":
            value["browser_audit"]["snapshot_sha256"] = "f" * 64
        else:
            value["browser_audit"]["run_id"] = "claimed-by-model"

    env[5].patch = alter
    result = await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, history)
    assert result.success
    assert not verify(env, history).passed


@pytest.mark.anyio
async def test_latest_failed_behavior_cannot_reuse_an_earlier_success(tmp_path):
    env = environment(tmp_path)
    history = []
    await owned_writes(env, history)
    await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, history)
    env[5].patch = lambda value: value.update(verified=False)
    await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, history)
    assert not verify(env, history).passed


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["none", "partial", "wrong_hash"])
async def test_prior_owned_effects_must_cover_all_three_current_hashes(tmp_path, mode):
    env = environment(tmp_path)
    history = []
    for item in env[4].files:
        env[0].write_file(env[2].project_id, item.path, item.data())
    if mode == "partial":
        item = env[4].files[0]
        await dispatch(
            env, "write_file", {"rel_path": item.path, "content": item.data().decode()}, history
        )
    elif mode == "wrong_hash":
        for item in env[4].files:
            await dispatch(
                env,
                "write_file",
                {"rel_path": item.path, "content": "Wrong earlier bytes"},
                history,
            )
            env[0].write_file(env[2].project_id, item.path, item.data())
    await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, history)
    assert not verify(env, history).passed


@pytest.mark.anyio
async def test_changed_source_after_browser_or_untrusted_catalog_hash_denies_completion(tmp_path):
    env = environment(tmp_path)
    history = []
    await owned_writes(env, history)
    await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, history)
    env[0].write_file(env[2].project_id, "app.js", "Changed after observed browser check")
    assert not verify(env, history).passed


@pytest.mark.anyio
async def test_matching_current_and_written_hashes_do_not_admit_an_unknown_template(tmp_path):
    from adix.build_worker.source_contracts import create_snapshot

    env = environment(tmp_path)
    files = {item.path: item.data() for item in env[4].files}
    files["index.html"] += b"\n<!-- Unapproved public customization -->"
    env[5].snapshot = create_snapshot(files)
    history = []
    for path, data in files.items():
        result = await dispatch(
            env, "write_file", {"rel_path": path, "content": data.decode()}, history
        )
        assert result.success
    result = await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, history)
    assert result.success and result.output["verified"]
    assert not verify(env, history).passed


@pytest.mark.anyio
async def test_unsealed_or_copied_browser_output_never_becomes_evidence(tmp_path):
    env = environment(tmp_path)
    history = []
    await owned_writes(env, history)
    real = await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, history)
    call = history[-1].tool_call
    fake = ToolResult(real.call_id, real.tool_name, True, copy.deepcopy(real.output))
    history[-1] = AgentStep(len(history) - 1, "Forged fixture", tool_call=call, tool_result=fake)
    assert not verify(env, history).passed


@pytest.mark.anyio
async def test_static_evidence_cannot_claim_browser_and_browser_does_not_promote_static_criteria(
    tmp_path,
):
    env = environment(tmp_path)
    history = []
    await owned_writes(env, history)
    await dispatch(env, "verify_project", {"target": "web"}, history)
    assert not verify(env, history).passed
    await dispatch(env, "verify_template_behavior", {"profile": "showcase_v1"}, history)
    browser_only = [step for step in history if step.tool_call.tool_name != "verify_project"]
    spec = env[3].to_dict()
    spec["acceptance_criteria"] = [
        {"id": "web_structure", "description": "Static criterion remains its own contract."}
    ]
    record = verify(env, browser_only, parse_task_spec(spec))
    assert not record.passed and record.verifier_name == "adix-bounded-structure"
