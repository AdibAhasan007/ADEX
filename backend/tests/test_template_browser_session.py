"""Browser source lifecycle uses a fake daemon; no host browser is launched."""

import asyncio
import hashlib
import json
from pathlib import Path
import uuid

import pytest

from adix.build_worker.browser_contracts import catalog_snapshot, load_catalog, make_browser_request
from adix.build_worker.browser_pin import BASE_IMAGE, BrowserPin, CONTEXT
from adix.build_worker.browser_session import BrowserSession
from adix.build_worker.source_contracts import make_request
from adix.build_worker.transport import CommandResult
from test_browser_qualification import FakeBrowserDocker


ROOT = Path(__file__).parents[1] / "adix/build_worker"


def current_pin():
    return BrowserPin("sha256:" + "a" * 64, BASE_IMAGE,
                      tuple((name, hashlib.sha256((ROOT / path).read_bytes()).hexdigest()) for name, path in CONTEXT.items()))


def request():
    catalog = load_catalog((ROOT / "browser_image/templates.json").read_bytes())
    binding = {"task_id": "public_task", "project_id": "public_project", "attempt_id": str(uuid.uuid4()),
               "source_request_id": str(uuid.uuid4()), "scope_id": str(uuid.uuid4()), "goal_sha256": "a" * 64,
               "spec_sha256": "b" * 64, "cancel_generation": 0, "task_generation": 0}
    audit = make_request(str(uuid.uuid4()), binding, "web", catalog_snapshot(catalog, "showcase_v1"))
    return make_browser_request(audit, "showcase_v1", "normal", catalog)


class Docker(FakeBrowserDocker):
    async def command(self, args, *, input_data=None, timeout=8):
        if args[0] == "start":
            self.calls.append(args)
            value = json.loads(input_data)
            audit = value["audit"]
            result = {"schema_version": 1, "kind": "template_browser_result", "run_id": audit["run_id"],
                      "binding": audit["binding"], "profile": value["profile"], "variant": value["variant"],
                      "snapshot_sha256": audit["snapshot"]["sha256"],
                      "artifact_digests": {x["path"]: x["sha256"] for x in audit["snapshot"]["files"]},
                      "checks": {key: True for key in ("sandbox", "desktop_layout", "mobile_layout", "primary_action", "secondary_action", "no_page_errors", "no_unexpected_requests")},
                      "browser_version": "146.0.0.0", "verified": True,
                      "verification_level": "browser_template_v1", "runtime_exercised": True}
            return CommandResult(0, json.dumps(result).encode(), b"")
        return await super().command(args, input_data=input_data, timeout=timeout)

    async def close(self):
        return None


@pytest.mark.anyio
async def test_separate_browser_profile_and_result_survive_only_verified_cleanup(tmp_path):
    docker = Docker()
    session = BrowserSession(docker, current_pin(), tmp_path)
    value = await session.audit(request(), validate_context=lambda: None)
    assert value["verified"] and value["runtime_exercised"] and docker.removed
    assert session.policy.create_args(value["run_id"])[0] == "create"


@pytest.mark.anyio
async def test_scope_revoked_before_transfer_removes_created_browser_without_start(tmp_path):
    docker = Docker()
    calls = 0

    def validate():
        nonlocal calls
        calls += 1
        if calls == 3:
            raise PermissionError("Synthetic revoked scope")

    with pytest.raises(PermissionError):
        await BrowserSession(docker, current_pin(), tmp_path).audit(request(), validate_context=validate)
    assert docker.removed and not any(x[0] == "start" for x in docker.calls)


@pytest.mark.anyio
async def test_cancelled_browser_cleanup_failure_is_not_hidden(tmp_path):
    docker = Docker(cleanup_failed=True)
    started = asyncio.Event()
    original = docker.command

    async def command(args, **kwargs):
        if args[0] == "start":
            started.set()
            await asyncio.Event().wait()
        return await original(args, **kwargs)

    docker.command = command
    session = BrowserSession(docker, current_pin(), tmp_path)
    task = asyncio.create_task(session.audit(request(), validate_context=lambda: None))
    await asyncio.wait_for(started.wait(), 1)
    task.cancel()
    with pytest.raises(ValueError) as error:
        await task
    assert error.value.code == "source_cleanup_required" and session._uncertain
