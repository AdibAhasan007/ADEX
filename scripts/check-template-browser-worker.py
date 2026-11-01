"""Run only exact public template fixtures; never admits client source or owner data."""

import argparse
import asyncio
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
from adix.agent.contracts import AgentStep, ToolCall
from adix.agent.task_spec import parse_task_spec
from adix.agent.tools import ToolGateway, gateway_attestation
from adix.agent.verification import CompletionVerifier
from adix.build_worker.browser_adapter import BrowserAuditAdapter
from adix.build_worker.browser_contracts import (
    catalog_snapshot,
    load_catalog,
    make_browser_request,
)
from adix.build_worker.browser_pin import load_browser_pin, qualification_ready
from adix.build_worker.browser_session import BrowserSession
from adix.build_worker.browser_transport import BrowserDockerTransport
from adix.build_worker.source_contracts import (
    SourceContractError,
    create_snapshot,
    make_request,
)
from adix.workspace.manager import WorkspaceManager

OUTPUT = ROOT / ".superpowers/browser-worker"
CATALOG_PATH = ROOT / "backend/adix/build_worker/browser_image/templates.json"


def request(catalog, profile, variant="normal"):
    binding = {"task_id": "public_task", "project_id": "public_project", "attempt_id": str(uuid.uuid4()),
               "source_request_id": str(uuid.uuid4()), "scope_id": str(uuid.uuid4()), "goal_sha256": "a" * 64,
               "spec_sha256": "b" * 64, "cancel_generation": 0, "task_generation": 0}
    snapshot = catalog_snapshot(catalog, profile, variant)
    audit = make_request(str(uuid.uuid4()), binding, "web" if profile == "showcase_v1" else "game", snapshot)
    return make_browser_request(audit, profile, variant, catalog)


def is_clean(journal, run_id):
    path = journal / (run_id + ".json")
    return path.is_file() and json.loads(path.read_text())["stage"] == "cleaned"


class PublicFixtureReviews:
    """One synthetic disposable test issuer. Never installed on the real app."""

    def __init__(self, review):
        self.review = review

    def consume_authorized_review(self, review, action):
        if review is not self.review or action != review.action:
            raise PermissionError("Synthetic public fixture mismatch")
        self.review = None
        return review


async def gateway_case():
    with tempfile.TemporaryDirectory(prefix="adex-public-browser-scope-") as temporary:
        workspace = WorkspaceManager(Path(temporary) / "workspace")
        task_id, project_id, goal = "public_task", "public_project", "Verify the exact public showcase behavior."
        spec = parse_task_spec({"schema_version": 1, "execution_mode": "agentic", "workflow_kind": "web_draft",
                                "source_request_id": str(uuid.uuid4()), "scope_id": str(uuid.uuid4()),
                                "acceptance_criteria": [{"id": "browser_showcase_v1", "description": "Observe the fixed public template tab and mobile menu."}],
                                "provider_policy": {"policy_version": 1, "mode": "local_only", "provider_id": "ollama", "model_id": "unused-public-fixture", "cloud_enabled": False}})
        review = SimpleNamespace(request_id=str(uuid.uuid4()), text=goal, profile_revision="synthetic-public-only",
                                 issued_monotonic=time.monotonic(), authorization_ready=True,
                                 action=goal_action(task_id, project_id, goal, spec))
        registry = GoalAuthorityRegistry(workspace, PublicFixtureReviews(review), current_profile=lambda: review.profile_revision, cancel_generation=lambda: 0)
        authority = registry.issue(review, task_id=task_id, project_id=project_id, goal=goal, task_spec=spec,
                                   allowed_tools=frozenset({"create_project", "verify_template_behavior"}))
        authority.claim()
        adapter = BrowserAuditAdapter(workspace, OUTPUT / "gateway-journal")
        gateway = ToolGateway(workspace, browser_auditor=adapter)
        try:
            scaffold = ToolCall(str(uuid.uuid4()), "create_project", {"target": "web", "title": "ADIX Public Showcase", "prompt": "Public offline showcase verification."})
            written = await gateway.dispatch(scaffold, authority)
            assert written.success
            check = ToolCall(str(uuid.uuid4()), "verify_template_behavior", {"profile": "showcase_v1"})
            result = await gateway.dispatch(check, authority)
            assert result.success and result.output["verified"] and gateway_attestation(result, check)
            history = [AgentStep(0, "Synthetic public scaffold", scaffold, written), AgentStep(1, "Observed public browser", check, result)]
            records = CompletionVerifier().verify(spec, history, [], task_id=task_id, attempt_id=authority.source_request_id,
                                                   project_id=project_id, workspace=workspace)
            assert len(records) == 1 and records[0].passed
            registry.revoke(authority)
            denied = await gateway.dispatch(check, authority)
            assert not denied.success
            return {"case": "scoped_gateway_and_completion", "passed": True, "authority": "synthetic_fixture_only",
                    "run_id": result.output["browser_audit"]["run_id"], "report_sha256": result.output["report_sha256"],
                    "criterion": records[0].criterion_id, "verifier": records[0].verifier_name, "revoked_scope_denied": True}
        finally:
            registry.revoke(authority)
            await adapter.close()


async def cancelled_case(pin, catalog):
    journal = OUTPUT / "source-journal"
    value = request(catalog, "showcase_v1")
    session = BrowserSession(BrowserDockerTransport(input_limit=262144), pin, journal)
    observer = BrowserDockerTransport()
    task = asyncio.create_task(session.audit(value, validate_context=lambda: None))
    observed = False
    try:
        async with asyncio.timeout(12):
            while not task.done() and not observed:
                path = journal / (value.run_id + ".json")
                if path.exists():
                    saved = json.loads(path.read_text())
                    if saved.get("container_id") and saved["stage"] == "starting":
                        info = await observer.command(("inspect", "--format", "{{json .State}}", saved["container_id"]))
                        observed = info.returncode == 0 and json.loads(info.stdout).get("Running") is True
                if not observed:
                    await asyncio.sleep(.04)
        assert observed
        task.cancel()
        await asyncio.sleep(.01)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        else:
            raise AssertionError("Browser cancellation was not observed")
        assert is_clean(journal, value.run_id)
        return {"case": "running_container_double_cancel", "passed": True, "run_id": value.run_id,
                "container_running_observed": True, "cleanup_verified": True, "page_action_running_unproven": True}
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await session.close()
        await observer.close()


async def check():
    pin = load_browser_pin()
    if pin is None or not qualification_ready(pin):
        raise ValueError("Current browser qualification unavailable")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog(CATALOG_PATH.read_bytes())
    journal = OUTPUT / "source-journal"
    rows = []
    report = {"schema_version": 1, "scope": "exact_public_template_browser_fixtures", "image_id": pin.image_id,
              "passed": False, "cases": rows, "production_owner_acceptance": False, "arbitrary_source_allowed": False}
    try:
        for profile, variant in (("showcase_v1", "normal"), ("snake_v1", "normal"), ("showcase_v1", "missing_handler"), ("showcase_v1", "normal")):
            value = request(catalog, profile, variant)
            session = BrowserSession(BrowserDockerTransport(input_limit=262144), pin, journal)
            try:
                result = await session.audit(value, validate_context=lambda: None)
                expected = variant == "normal"
                row = {"case": profile + ":" + variant, "passed": result["verified"] is expected,
                       "run_id": value.run_id, "snapshot_sha256": value.snapshot.sha256, "checks": result["checks"],
                       "browser_version": result["browser_version"], "verified": result["verified"],
                       "runtime_exercised": result["runtime_exercised"], "cleanup_verified": is_clean(journal, value.run_id)}
                rows.append(row)
                print(json.dumps(row), flush=True)
                assert row["passed"] and row["cleanup_verified"]
            finally:
                await session.close()
        rows[-1]["case"] = "one_predefined_public_restoration_rerun"
        rows[-1]["repair_budget"] = 1
        value = request(catalog, "showcase_v1")
        files = {x.path: x.data() for x in value.snapshot.files}
        files["app.js"] += b"// Unknown modification."
        audit = make_request(value.run_id, value.audit.to_dict()["binding"], "web", create_snapshot(files))
        try:
            make_browser_request(audit, "showcase_v1", "normal", catalog)
        except SourceContractError:
            rows.append({"case": "unknown_source_rejected_before_runtime", "passed": True})
        else:
            raise AssertionError("Unknown source admitted")
        value = request(catalog, "showcase_v1", "hang")
        session = BrowserSession(BrowserDockerTransport(input_limit=262144), pin, journal)
        try:
            await session.audit(value, validate_context=lambda: None)
        except ValueError as error:
            code = getattr(error, "code", "unknown")
            assert code in {"worker_cli_timeout", "source_worker_failed"} and is_clean(journal, value.run_id)
            rows.append({"case": "known_browser_hang_denied", "passed": True, "run_id": value.run_id,
                         "error_code": code, "parent_deadline_observed": code == "worker_cli_timeout", "cleanup_verified": True})
        else:
            raise AssertionError("Hang fixture unexpectedly succeeded")
        finally:
            await session.close()
        rows.append(await cancelled_case(pin, catalog))
        rows.append(await gateway_case())
        observer = BrowserDockerTransport()
        try:
            remaining = await observer.command(("container", "ls", "--all", "--no-trunc", "--filter", "label=org.adix.qualification=" + pin.protocol, "--format", "{{.ID}}"))
            assert remaining.returncode == 0 and not remaining.stdout.strip()
            report["owned_containers_remaining"] = 0
        finally:
            await observer.close()
        report["passed"] = True
    except Exception as error:
        report["error_code"] = getattr(error, "code", type(error).__name__)
        raise
    finally:
        (OUTPUT / "browser-fixtures.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"browser_fixtures_passed": report["passed"], "cases": len(rows)}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public-fixtures", required=True, action="store_true")
    parser.parse_args()
    asyncio.run(check())
