"""Exercise ADIX's public-only offline speech check, with observed worker resources."""

import json
import time
from pathlib import Path

import httpx
import psutil


def main():
    peak_rss = 0
    before = psutil.virtual_memory().available
    with httpx.Client(
        base_url="http://127.0.0.1:8765", trust_env=False, timeout=15
    ) as client:
        availability = (
            client.get("/api/speech/status").raise_for_status().json()["availability"]
        )
        if availability["state"] != "ready":
            raise ValueError(availability["message"])
        token = {"x-adix-token": client.get("/api/session").json()["token"]}
        state = (
            client.post("/api/speech/checks", headers=token, json={})
            .raise_for_status()
            .json()
        )
        deadline = time.monotonic() + 210
        while state["check"]["state"] == "running":
            if time.monotonic() > deadline:
                client.post("/api/control", headers=token, json={"action": "stop"})
                raise TimeoutError("Speech evaluation exceeded its deadline.")
            for process in psutil.process_iter(["cmdline", "memory_info"]):
                if "adix.speech.worker" in (process.info["cmdline"] or []):
                    peak_rss = max(peak_rss, process.info["memory_info"].rss)
            time.sleep(0.5)
            state = client.get("/api/speech/status").raise_for_status().json()
    report = {
        "speech": state,
        "resources": {
            "worker_peak_rss_bytes_sampled": peak_rss,
            "sampling_seconds": 0.5,
            "ram_available_before_bytes": before,
            "ram_available_after_bytes": psutil.virtual_memory().available,
            "transcription_model": state["check"].get(
                "recognition_model", "previous revision"
            ),
            "transcription_device": "cpu",
            "transcription_compute_type": "int8",
            "transcription_cpu_threads": 4,
            "bengali_synthesis_device": "cuda",
        },
    }
    Path("docs/speech-evaluation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=True), flush=True)
    return 0 if state["check"]["state"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
