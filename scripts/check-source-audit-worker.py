"""Exercise fixed public source-as-data fixtures only; never accepts user sources."""

import argparse
import asyncio
import hashlib
import json
import sys
import tempfile
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from adix.agent.authority import GoalAuthorityRegistry, goal_action
from adix.agent.contracts import ToolCall
from adix.agent.task_spec import parse_task_spec
from adix.agent.tools import ToolGateway, gateway_attestation
from adix.build_worker.audit_pin import load_audit_pin, qualification_ready
from adix.build_worker.source_contracts import (
    SourceContractError,
    canonical,
    create_snapshot,
    make_request,
    parse_request,
)
from adix.build_worker.source_session import SourceAuditSession
from adix.build_worker.task_adapter import SourceAuditAdapter
from adix.build_worker.transport import DockerTransport
from adix.workspace.manager import WorkspaceManager

HTML = b'<!doctype html><html><head><title>Public fixture</title><link rel="stylesheet" href="styles.css"></head><body><canvas id="game"></canvas><script src="app.js"></script></body></html>'
FILES = {"index.html": HTML, "styles.css": b"body { color: blue; }", "app.js": b"// Public data only. No execution.\n"}


def request(target="web", *, broken=False):
    files = dict(FILES)
    if broken:
        files["index.html"] = HTML.replace(b"<title>Public fixture</title>", b"")
    binding = {"task_id": "public_task", "project_id": "public_project", "attempt_id": str(uuid.uuid4()),
               "source_request_id": str(uuid.uuid4()), "scope_id": str(uuid.uuid4()), "goal_sha256": "a" * 64,
               "spec_sha256": "b" * 64, "cancel_generation": 0, "task_generation": 0}
    return make_request(str(uuid.uuid4()), binding, target, create_snapshot(files))


def cleaned(journal, run_id):
    value = json.loads((journal / (run_id + ".json")).read_text(encoding="utf-8"))
    return value["stage"] == "cleaned"


class PublicFixtureReviews:
    """Synthetic issuer for this disposable test only. Never wired to the app."""

    def __init__(self, review):
        self.review = review

    def consume_authorized_review(self, review, action):
        if review is not self.review or review.action != action:
            raise PermissionError("Synthetic public fixture mismatch.")
        self.review = None
        return review


async def gateway_fixture(output):
    # No profile, database, app service or real owner pipeline is opened here.
    with tempfile.TemporaryDirectory(prefix="adex-public-static-scope-") as temporary:
        workspace = WorkspaceManager(Path(temporary) / "workspace")
        task_id, project_id, goal = "public_task", "public_project", "Audit the fixed public fixture structure."
        spec = parse_task_spec({
            "schema_version": 1, "execution_mode": "legacy", "workflow_kind": "web_draft",
            "source_request_id": str(uuid.uuid4()), "scope_id": str(uuid.uuid4()),
            "acceptance_criteria": [{"id": "legacy_template_structure", "description": "Observe static fixture structure only."}],
            "provider_policy": {"policy_version": 1, "mode": "local_only", "provider_id": "ollama",
                                "model_id": "unused-public-fixture", "cloud_enabled": False},
        })
        review = SimpleNamespace(request_id=str(uuid.uuid4()), text=goal, profile_revision="synthetic-public-only",
                                 issued_monotonic=time.monotonic(), authorization_ready=True,
                                 action=goal_action(task_id, project_id, goal, spec))
        registry = GoalAuthorityRegistry(workspace, PublicFixtureReviews(review), current_profile=lambda: review.profile_revision,
                                         cancel_generation=lambda: 0)
        authority = registry.issue(review, task_id=task_id, project_id=project_id, goal=goal, task_spec=spec,
                                   allowed_tools=frozenset({"verify_project"}))
        authority.claim()
        for name, raw in FILES.items():
            workspace.write_file(project_id, name, raw)
        journal = output / "gateway-journal"
        adapter = SourceAuditAdapter(workspace, journal)
        try:
            call = ToolCall(str(uuid.uuid4()), "verify_project", {"target": "web"})
            result = await ToolGateway(workspace, source_auditor=adapter).dispatch(call, authority)
            assert result.success and result.output["verified"]
            assert gateway_attestation(result, call) is not None
            report = workspace.read_file(project_id, result.output["report_path"]).encode("utf-8")
            assert hashlib.sha256(report).hexdigest() == result.output["report_sha256"]
            assert json.loads(report)["result"]["runtime_exercised"] is False
            run_id = result.output["source_audit"]["run_id"]
            assert cleaned(journal, run_id)
            registry.revoke(authority)
            denied = await ToolGateway(workspace, source_auditor=adapter).dispatch(call, authority)
            assert not denied.success
            return {"case": "gateway_temporary_scope", "passed": True, "run_id": run_id,
                    "report_sha256": result.output["report_sha256"], "cleanup_verified": True,
                    "revoked_scope_denied": True, "authority": "synthetic_fixture_only"}
        finally:
            registry.revoke(authority)
            await adapter.close()


async def check():
    pin = load_audit_pin()
    if pin is None or not qualification_ready(pin):
        raise ValueError("Current static image qualification is unavailable.")
    output = ROOT / ".superpowers" / "source-audit-worker"
    output.mkdir(parents=True, exist_ok=True)
    journal = output / "source-journal"
    results = []
    for target, broken in (("web", False), ("game", False), ("web", True)):
        value = request(target, broken=broken)
        session = SourceAuditSession(DockerTransport(input_limit=262144), pin, journal)
        try:
            result = await session.audit(value, validate_context=lambda: None)
            assert result["verified"] is (not broken)
            assert result["runtime_exercised"] is False and cleaned(journal, value.run_id)
            results.append({"case": "broken_web" if broken else target, "passed": True, "run_id": value.run_id,
                            "verified": result["verified"], "snapshot_sha256": value.snapshot.sha256, "cleanup_verified": True})
        finally:
            await session.close()
    malformed = request().to_dict()
    malformed["command"] = "Not admitted by this protocol."
    try:
        parse_request(canonical(malformed))
    except SourceContractError:
        results.append({"case": "extended_request", "passed": True, "rejected_before_runtime": True})
    else:
        raise AssertionError("Extended request was admitted.")
    value = request()
    session = SourceAuditSession(DockerTransport(input_limit=262144), pin, journal)
    validations = 0

    def cancel_before_transfer():
        nonlocal validations
        validations += 1
        if validations == 3:
            raise asyncio.CancelledError()

    try:
        await session.audit(value, validate_context=cancel_before_transfer)
    except asyncio.CancelledError:
        assert validations == 3 and cleaned(journal, value.run_id)
        results.append({"case": "cancel_created_before_source_transfer", "passed": True,
                        "run_id": value.run_id, "cleanup_verified": True})
    else:
        raise AssertionError("Cancellation was not observed.")
    finally:
        await session.close()
    results.append(await gateway_fixture(output))
    observer = DockerTransport()
    try:
        remaining = await observer.command(("container", "ls", "--all", "--no-trunc", "--filter",
                                            "label=org.adix.qualification=" + pin.protocol, "--format", "{{.ID}}"))
        absent = remaining.returncode == 0 and remaining.stdout.strip() == b""
        assert absent
    finally:
        await observer.close()
    report = {"schema_version": 1, "scope": "fixed_public_source_as_data_fixtures_only", "image_id": pin.image_id,
              "passed": True, "cases": results, "owned_containers_remaining": 0, "project_code_executed": False,
              "runtime_exercised": False, "production_owner_acceptance": False, "production_execution_allowed": False}
    (output / "source-fixtures.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-fixtures", required=True, action="store_true")
    parser.parse_args()
    asyncio.run(check())
