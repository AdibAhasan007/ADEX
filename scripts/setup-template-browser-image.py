"""Prepare/build only the fixed public browser image; no project source arguments."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "backend/adix/build_worker"
IMAGE = MODULE / "browser_image"
OUTPUT = ROOT / ".superpowers/browser-worker"
BASE = "mcr.microsoft.com/playwright/python@sha256:07c5362a4512ffca347cc5d1a888ff5e6375ff6b9314e97813effcc0fc7d5593"
sys.path.insert(0, str(ROOT / "backend"))

from adix.build_worker.readiness import _default_runtime
from adix.processes import stop_owned_process


def read_runtime():
    path = IMAGE / "runtime.lock.json"
    if path.is_symlink() or path.stat().st_size > 16384:
        raise ValueError("Public runtime lock is unavailable.")
    value = json.loads(path.read_bytes())
    expected = {"playwright": "1.64.0", "pyee": "14.0.0", "greenlet": "3.5.6", "typing_extensions": "4.16.0"}
    if value.get("base_image") != BASE or value.get("python_abi") != "cp312" or len(value.get("wheels", [])) != 4:
        raise ValueError("Unexpected public runtime profile.")
    seen = set()
    for wheel in value["wheels"]:
        name = wheel.get("package")
        file = wheel.get("filename", "")
        url = wheel.get("url", "")
        if (name not in expected or name in seen or wheel.get("version") != expected[name]
                or not re.fullmatch(r"[A-Za-z0-9_.-]+\.whl", file)
                or not url.startswith("https://files.pythonhosted.org/packages/") or not url.endswith("/" + file)
                or not re.fullmatch(r"[a-f0-9]{64}", wheel.get("sha256", ""))
                or type(wheel.get("size_bytes")) is not int or not 1 <= wheel["size_bytes"] <= 64 * 1024 * 1024):
            raise ValueError("Unexpected public wheel metadata.")
        seen.add(name)
    return value


def valid_wheel(path, expected):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        return False
    try:
        if path.stat().st_nlink != 1 or path.stat().st_size != expected["size_bytes"]:
            return False
        return hashlib.sha256(path.read_bytes()).hexdigest() == expected["sha256"]
    except OSError:
        return False


def fetch_wheels(runtime, stop=None):
    directory = OUTPUT / "wheels"
    directory.mkdir(parents=True, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for wheel in runtime["wheels"]:
        if stop is not None and stop.is_set():
            raise TimeoutError("Public wheel setup stopped.")
        path = directory / wheel["filename"]
        if not valid_wheel(path, wheel):
            if path.exists() or path.is_symlink():
                raise ValueError("Unverified public wheel cache entry; inspect it before retrying.")
            deadline = time.monotonic() + 60
            chunks = bytearray()
            if stop is not None and stop.is_set():
                raise TimeoutError("Public wheel setup stopped.")
            with opener.open(wheel["url"], timeout=10) as response:
                while len(chunks) <= wheel["size_bytes"]:
                    if time.monotonic() >= deadline or stop is not None and stop.is_set():
                        raise TimeoutError("Public wheel download deadline reached.")
                    # One socket read, rather than read(n)'s potentially unlimited
                    # internal loop on a peer that keeps dripping bytes.
                    chunk = response.read1(min(65536, wheel["size_bytes"] + 1 - len(chunks)))
                    if not chunk:
                        break
                    chunks.extend(chunk)
            data = bytes(chunks)
            if time.monotonic() >= deadline or stop is not None and stop.is_set():
                raise TimeoutError("Public wheel download stopped before publication.")
            if len(data) != wheel["size_bytes"] or hashlib.sha256(data).hexdigest() != wheel["sha256"]:
                raise ValueError("Public wheel download digest mismatch.")
            with path.open("xb") as stream:
                stream.write(data)
        print(json.dumps({"wheel_verified": wheel["filename"], "bytes": wheel["size_bytes"]}), flush=True)


async def command(arguments, log_name, *, seconds=300, plugin=False):
    cli = _default_runtime()
    if cli is None or not cli.is_file():
        raise ValueError("Approved installed Docker CLI unavailable.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="adex-public-browser-cli-") as config:
        if plugin:
            Path(config, "config.json").write_text(json.dumps({"cliPluginsExtraDirs": [str(cli.parent.parent / "cli-plugins")]}), encoding="utf-8")
        environment = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        environment["BUILDX_GIT_INFO"] = "false"
        with (OUTPUT / log_name).open("wb") as log:
            spawning = asyncio.create_task(asyncio.create_subprocess_exec(
                str(cli), "--host", "npipe:////./pipe/dockerDesktopLinuxEngine", "--config", config, *arguments,
                cwd=config, env=environment, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            ))
            process = None
            try:
                process = await asyncio.shield(spawning)
                code = await asyncio.wait_for(process.wait(), seconds)
            except BaseException:
                if process is None:
                    process = await spawning
                if process.returncode is None:
                    await stop_owned_process(process)
                raise
        if code != 0:
            raise ValueError("Fixed public image setup failed; inspect its ignored log.")


async def prepare():
    runtime = read_runtime()
    stop = threading.Event()
    transfer = asyncio.create_task(asyncio.to_thread(fetch_wheels, runtime, stop))
    try:
        await asyncio.shield(transfer)
    except BaseException:
        stop.set()
        await asyncio.wait({transfer}, timeout=15)
        raise
    await command(("pull", "--platform", "linux/amd64", runtime["base_image"]), "pull.log", seconds=600)
    print(json.dumps({"public_base_prepared": True, "base_image": BASE, "client_source_used": False}), flush=True)


async def build():
    from adix.build_worker.browser_pin import BrowserPin, load_browser_pin

    runtime = read_runtime()
    selected = {name: IMAGE / name for name in ("Dockerfile", "browser_worker.py", "browser_probes.py", ".dockerignore", "templates.json", "seccomp.json", "requirements.txt", "runtime.lock.json")}
    selected.update({"browser_contracts.py": MODULE / "browser_contracts.py", "source_contracts.py": MODULE / "source_contracts.py"})
    captured = {}
    for name, path in selected.items():
        maximum = 262144 if name == "templates.json" else 65536
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)() or path.stat().st_nlink != 1 or path.stat().st_size > maximum:
            raise ValueError("Fixed public browser source unavailable.")
        captured[name] = path.read_bytes()
    if any(b"\r\n" in captured[name] for name in ("browser_worker.py", "browser_probes.py")):
        raise ValueError("Browser entrypoint requires LF bytes.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="adex-public-browser-context-") as context:
        for name, raw in captured.items():
            Path(context, name).write_bytes(raw)
        Path(context, "wheels").mkdir()
        for wheel in runtime["wheels"]:
            path = OUTPUT / "wheels" / wheel["filename"]
            if not valid_wheel(path, wheel):
                raise ValueError("Required hash-pinned public wheel unavailable.")
            Path(context, "wheels", wheel["filename"]).write_bytes(path.read_bytes())
        await command(("build", "--platform", "linux/amd64", "--network", "none", "--pull=false", "--provenance=false",
                       "--iidfile", str(OUTPUT / "image-id.txt"), "--tag", "adix-browser-template:protocol-v1",
                       "--build-arg", "BASE_IMAGE=" + BASE, context), "build.log", plugin=True)
    iid = (OUTPUT / "image-id.txt").read_text(encoding="ascii").strip()
    if any(path.read_bytes() != captured[name] for name, path in selected.items()):
        raise ValueError("Public browser sources changed during build; pin not published.")
    pin = BrowserPin(iid, BASE, tuple((name, hashlib.sha256(raw).hexdigest()) for name, raw in captured.items()))
    (MODULE / "browser-image.lock.json").write_text(json.dumps(pin.as_dict(), indent=2) + "\n", encoding="utf-8")
    if load_browser_pin() != pin:
        raise ValueError("Published browser image pin could not be validated.")
    print(json.dumps({"built": True, "image_id": iid, "context_files": len(captured), "project_code_executed": False}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--prepare", action="store_true", help="Download only pinned public wheels/base; no browser launch.")
    action.add_argument("--build", action="store_true", help="Build only staged reviewed sources and offline pinned wheels.")
    arguments = parser.parse_args()
    asyncio.run(prepare() if arguments.prepare else build())
