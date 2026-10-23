"""Explicit, resumable official-runtime setup and one-model download."""

import argparse
import asyncio
import json
import time

import httpx

from adix.ai.config import ARCHIVE_URL, MODEL, OLLAMA_URL, OLLAMA_VERSION, data_root
from adix.ai.install import install_runtime
from adix.ai.runtime import ManagedRuntime
from adix.ai.adapter import LocalModel


def download_archive():
    target = data_root() / "downloads" / f"ollama-windows-amd64-v{OLLAMA_VERSION}.zip"
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    offset = partial.stat().st_size if partial.exists() else 0
    headers = {"Range": f"bytes={offset}-"} if offset else {}
    with httpx.stream(
        "GET", ARCHIVE_URL, headers=headers, follow_redirects=True, timeout=120
    ) as response:
        response.raise_for_status()
        if response.status_code != 206:
            offset = 0
        last = 0
        with partial.open("ab" if offset else "wb") as out:
            for block in response.iter_bytes(1024 * 1024):
                out.write(block)
                offset += len(block)
                if time.monotonic() - last > 15:
                    print(
                        f"Official runtime: {offset / 1024**2:.0f} MB downloaded",
                        flush=True,
                    )
                    last = time.monotonic()
    partial.replace(target)
    return target


async def pull_model():
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(180, connect=3), trust_env=False
    ) as client:
        async with client.stream(
            "POST", OLLAMA_URL + "/api/pull", json={"model": MODEL, "stream": True}
        ) as response:
            response.raise_for_status()
            last = 0
            last_status = ""
            success = False
            async for line in response.aiter_lines():
                if not line:
                    continue
                event = json.loads(line)
                if event.get("error"):
                    raise RuntimeError(event["error"])
                status = event.get("status", "")
                if status == "success":
                    success = True
                if time.monotonic() - last > 15 or status != last_status:
                    completed, total = event.get("completed"), event.get("total")
                    detail = (
                        f" {completed / 1024**3:.2f}/{total / 1024**3:.2f} GB"
                        if isinstance(completed, int) and total
                        else ""
                    )
                    print(f"{status}{detail}", flush=True)
                    last = time.monotonic()
                    last_status = status
            if not success:
                raise RuntimeError("Model download ended without success.")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--download-model", action="store_true")
    args = parser.parse_args()
    archive = download_archive()
    print("Verifying official SHA-256 and extracting portable runtime...", flush=True)
    binary = install_runtime(archive)
    print(f"Runtime installed: {binary}", flush=True)
    runtime = ManagedRuntime()
    try:
        print("Runtime mode:", await runtime.start(), flush=True)
        if args.download_model:
            await pull_model()
        status = await LocalModel().inspect()
        print(json.dumps(status, ensure_ascii=False, indent=2), flush=True)
        if args.download_model and status["state"] != "ready":
            raise RuntimeError(status["message"])
    finally:
        await runtime.close()


if __name__ == "__main__":
    asyncio.run(main())
