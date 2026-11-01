"""Run only the fixed public image trials; never accepts project/source/commands."""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from adix.build_worker.audit_pin import AuditPinError, load_audit_pin
from adix.build_worker.browser_pin import BrowserPinError, load_browser_pin
from adix.build_worker.browser_qualification import BrowserQualificationRunner
from adix.build_worker.browser_transport import BrowserDockerTransport
from adix.build_worker.qualification import (
    PROBES,
    QualificationError,
    QualificationRunner,
)
from adix.build_worker.source_pin import SourcePinError, load_source_pin
from adix.build_worker.transport import DockerTransport, WorkerTransportError


async def qualify(output, pin=None, runner_class=QualificationRunner):
    pin = pin or load_source_pin()
    if pin is None:
        raise QualificationError("worker_image_not_configured")
    output.mkdir(parents=True, exist_ok=True)
    transport_type = BrowserDockerTransport if pin.protocol == "browser-template-v1" else DockerTransport
    transport = transport_type()
    runner = runner_class(transport, pin, output / "journal")
    results = []
    # This synthetic process-only sentinel is never a real credential. Transport
    # must filter it, and the container must not inherit it.
    existing = "ADIX_PUBLIC_HOST_CANARY" in os.environ
    if not existing:
        os.environ["ADIX_PUBLIC_HOST_CANARY"] = "public-qualification-sentinel"
    try:
        for probe in PROBES:
            result = await runner.run_probe(probe)
            results.append(result)
            print(json.dumps({"probe": probe, "passed": result["passed"], "cleanup_verified": result["cleanup_verified"], "error_code": result["error_code"]}), flush=True)
            # Preserve the exact unresolved journal; never proceed with new work.
            if not result["cleanup_verified"]:
                break
        report = runner.report(results)
        remaining = await transport.command(("container", "ls", "--all", "--no-trunc", "--filter", "label=org.adix.qualification=" + pin.protocol, "--format", "{{.ID}}"))
        report["owned_containers_remaining"] = 0 if remaining.returncode == 0 and remaining.stdout.strip() == b"" else None
        report["passed"] = report["passed"] and report["owned_containers_remaining"] == 0
        report_path = output / "qualification.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"all_six_checks_passed": report["passed"], "production_execution_allowed": False}), flush=True)
        return 0 if report["passed"] else 1
    finally:
        if not existing:
            os.environ.pop("ADIX_PUBLIC_HOST_CANARY", None)
        await transport.close()


async def qualify_cancellation(output, pin=None, runner_class=QualificationRunner):
    pin = pin or load_source_pin()
    if pin is None:
        raise QualificationError("worker_image_not_configured")
    journal = output / "journal"
    previous = set(journal.glob("*.json"))
    transport_type = BrowserDockerTransport if pin.protocol == "browser-template-v1" else DockerTransport
    owner, observer = transport_type(), transport_type()
    runner = runner_class(owner, pin, journal)
    task = asyncio.create_task(runner.run_probe("timeout"))
    record = None
    observed = False
    try:
        async with asyncio.timeout(12):
            while not observed and not task.done():
                paths = set(journal.glob("*.json")) - previous
                if paths:
                    record = json.loads(next(iter(paths)).read_text(encoding="utf-8"))
                    cid = record.get("container_id")
                    if cid and record.get("stage") == "starting":
                        result = await observer.command(("inspect", "--format", "{{json .State}}", cid))
                        observed = result.returncode == 0 and json.loads(result.stdout).get("Running") is True
                if not observed:
                    await asyncio.sleep(.03)
        if not observed:
            raise QualificationError("worker_running_cancel_unproven")
        task.cancel()
        await asyncio.sleep(.01)
        task.cancel()
        cancelled = False
        try:
            await task
        except asyncio.CancelledError:
            cancelled = True
        saved = json.loads((journal / (record["run_id"] + ".json")).read_text(encoding="utf-8"))
        result = await observer.command(("container", "ls", "--all", "--no-trunc", "--filter", "name=^/" + record["name"] + "$", "--format", "{{.ID}}"))
        absent = result.returncode == 0 and result.stdout.strip() == b""
        evidence = {"schema_version": 1, "scope": "fixed_public_probe_cancellation", "image_id": pin.image_id,
                    "cancelled_when_running": observed, "cancelled_error_observed": cancelled,
                    "cleanup_verified": saved["stage"] == "cleaned", "container_absent": absent,
                    "production_execution_allowed": False}
        (output / "cancellation.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(evidence), flush=True)
        return 0 if cancelled and absent and saved["stage"] == "cleaned" else 1
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await owner.close()
        await observer.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--source-audit-profile", action="store_true", help="Use only the separately source-pinned static audit image.")
    profile.add_argument("--browser-template-profile", action="store_true", help="Use only the separately pinned constrained template browser image.")
    parser.add_argument("--cancellation-check", action="store_true", help="Cancel one running fixed sleep probe and verify its removal.")
    args = parser.parse_args()
    try:
        action = qualify_cancellation if args.cancellation_check else qualify
        pin = load_browser_pin() if args.browser_template_profile else load_audit_pin() if args.source_audit_profile else load_source_pin()
        if pin is None:
            raise QualificationError("worker_image_not_configured")
        directory = "browser-worker" if args.browser_template_profile else "source-audit-worker" if args.source_audit_profile else "public-worker-qualification"
        output = args.output or Path(__file__).resolve().parents[1] / ".superpowers" / directory
        runner_class = BrowserQualificationRunner if args.browser_template_profile else QualificationRunner
        return asyncio.run(action(output, pin, runner_class))
    except (QualificationError, SourcePinError, AuditPinError, BrowserPinError, WorkerTransportError) as error:
        print(json.dumps({"error_code": error.code, "production_execution_allowed": False}), flush=True)
        return 2
    except KeyboardInterrupt:
        print(json.dumps({"error_code": "worker_cancelled", "production_execution_allowed": False}), flush=True)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
