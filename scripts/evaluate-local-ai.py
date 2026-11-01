"""Run fixed public model diagnostics; save measured results, never execute output."""

import argparse
import asyncio
import json
import time
from pathlib import Path

import httpx
import psutil


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=Path("docs/local-ai-evaluation.json")
    )
    args = parser.parse_args()
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8765", timeout=10, trust_env=False
    ) as client:
        response = await client.get("/api/ai/status")
        response.raise_for_status()
        if response.json()["availability"]["state"] != "ready":
            raise RuntimeError(response.json()["availability"]["message"])
        token = (await client.get("/api/session")).json()["token"]
        before = round(psutil.virtual_memory().available / 1024**3, 2)
        response = await client.post(
            "/api/ai/checks", json={}, headers={"X-Adix-Token": token}
        )
        response.raise_for_status()
        last = ""
        deadline = time.monotonic() + 600
        while time.monotonic() < deadline:
            response = await client.get("/api/snapshot")
            response.raise_for_status()
            status = response.json()["ai"]
            stage = status["check"]["stage"]
            if stage != last:
                print(stage, flush=True)
                last = stage
            if status["check"]["state"] != "running":
                break
            await asyncio.sleep(1)
        else:
            raise TimeoutError("Evaluation did not finish. Use Stop before retrying.")
    async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
        response = await client.get("http://127.0.0.1:11434/api/ps")
        response.raise_for_status()
        loaded = response.json()
    result = {
        **status,
        "ram_available_gb_before": before,
        "ram_available_gb_after": round(psutil.virtual_memory().available / 1024**3, 2),
        "loaded_models": loaded,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Evidence saved:", args.output, flush=True)
    print(json.dumps(status, ensure_ascii=False, indent=2), flush=True)
    if status["check"]["state"] != "completed":
        raise RuntimeError(status["check"]["stage"])


if __name__ == "__main__":
    asyncio.run(main())
