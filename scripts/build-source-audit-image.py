"""Build only the reviewed five-file static image; no project source or image pull."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from adix.build_worker.audit_pin import AuditImagePin, load_audit_pin
from adix.build_worker.readiness import WorkerReadiness, _default_runtime
from adix.build_worker.source_pin import load_source_pin
from adix.processes import stop_owned_process


async def build():
    module = ROOT / "backend" / "adix" / "build_worker"
    selected = {"Dockerfile": module / "audit_image/Dockerfile", "audit_worker.py": module / "audit_image/audit_worker.py",
                ".dockerignore": module / "audit_image/.dockerignore", "source_contracts.py": module / "source_contracts.py",
                "public_probes.py": module / "image/probe_worker.py"}
    source = {}
    for name, path in selected.items():
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)() or path.stat().st_size > 65536:
            raise ValueError("Fixed image source unavailable.")
        source[name] = path.read_bytes()
    if b"\r\n" in source["audit_worker.py"]:
        raise ValueError("Image entrypoint requires LF line endings.")
    for line in source["Dockerfile"].decode("utf-8").splitlines():
        if line.lstrip().upper().startswith(("RUN ", "ADD ")) or "COPY ." in line or "--from=" in line:
            raise ValueError("Image context must not execute build steps or import other sources.")
    base = load_source_pin()
    if base is None:
        raise ValueError("Reviewed base digest is unavailable.")
    cli = _default_runtime()
    if cli is None or not cli.is_file():
        raise ValueError("Installed local Docker CLI unavailable.")
    output = ROOT / ".superpowers" / "source-audit-worker"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="adex-fixed-source-context-") as context, tempfile.TemporaryDirectory(prefix="adex-fixed-source-cli-") as config:
        for name, data in source.items():
            Path(context, name).write_bytes(data)
        Path(config, "config.json").write_text(json.dumps({"cliPluginsExtraDirs": [str(cli.parent.parent / "cli-plugins")]}), encoding="utf-8")
        environment = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        environment["BUILDX_GIT_INFO"] = "false"
        with (output / "build.log").open("wb") as log:
            spawning = asyncio.create_task(asyncio.create_subprocess_exec(*[str(cli), "--host", "npipe:////./pipe/dockerDesktopLinuxEngine", "--config", config,
                "build", "--platform", "linux/amd64", "--network", "none", "--pull=false", "--provenance=false",
                "--iidfile", str(output / "image-id.txt"), "--tag", "adix-source-audit:protocol-v1",
                "--build-arg", "BASE_IMAGE=" + base.base_image, context], cwd=config, env=environment,
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0))
            process = None
            try:
                process = await asyncio.shield(spawning)
                code = await asyncio.wait_for(process.wait(), 180)
            except BaseException:
                if process is None:
                    process = await spawning
                if process.returncode is None:
                    await stop_owned_process(process)
                raise
        if code != 0:
            raise ValueError("Fixed source image build failed; inspect the ignored build log.")
    iid = (output / "image-id.txt").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", iid):
        raise ValueError("Build did not return an immutable image ID.")
    inspector = WorkerReadiness()
    try:
        image = json.loads(await inspector._command(("image", "inspect", "--format", "{{json .}}", iid)))
    finally:
        await inspector.close()
    hashes = tuple((name, hashlib.sha256(data).hexdigest()) for name, data in source.items())
    if any(selected[name].read_bytes() != data for name, data in source.items()):
        raise ValueError("Source changed during build; do not publish a stale pin.")
    pin = AuditImagePin(image["Id"], base.base_image, hashes)
    if image.get("Os") != "linux" or image.get("Architecture") != "amd64" or image["Config"].get("Labels", {}).get("org.adix.worker.protocol") != pin.protocol:
        raise ValueError("Built image does not match the reviewed static profile.")
    (module / "audit-image.lock.json").write_text(json.dumps(pin.as_dict(), indent=2) + "\n", encoding="utf-8")
    if load_audit_pin() != pin:
        raise ValueError("Published source pin could not be validated.")
    print(json.dumps({"built": True, "protocol": pin.protocol, "image_id": pin.image_id, "context_files": 5, "project_code_executed": False}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", required=True)
    parser.parse_args()
    asyncio.run(build())
