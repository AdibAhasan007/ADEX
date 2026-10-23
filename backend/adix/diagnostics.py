import os
from pathlib import Path
import platform
import shutil
import subprocess
from datetime import datetime, timezone

import httpx
import psutil
from typing import Any

from .ai.config import runtime_binary
from .speech.config import inspect_speech


def _tool_available(name: str) -> bool:
    if shutil.which(name):
        return True
    if name == "ollama" and runtime_binary().is_file():
        return True
    if name == "adb":
        candidate = Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe"
        if candidate.is_file():
            return True
    if name == "cargo":
        candidate = Path.home() / ".cargo" / "bin" / "cargo.exe"
        if candidate.is_file():
            return True
    if name == "ffmpeg":
        for candidate in (
            Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "ffmpeg" / "bin" / "ffmpeg.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages" / "Gyan.FFmpeg.Essentials_Microsoft.Winget.Source_8wekyb3d8bbwe" / "ffmpeg-9.0.1-essentials_build" / "bin" / "ffmpeg.exe",
        ):
            if candidate.is_file():
                return True
    return False


def inspect_system():
    gpu = None
    binary = shutil.which("nvidia-smi")
    if binary:
        try:
            result = subprocess.run(
                [binary, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=3,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode == 0 and result.stdout.strip():
                name, memory = result.stdout.strip().splitlines()[0].rsplit(",", 1)
                gpu = {"name": name.strip(), "vram_mb": int(memory.strip())}
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass
    models = []
    model_state = "unavailable"
    try:
        with httpx.Client(timeout=2, trust_env=False) as client:
            response = client.get("http://127.0.0.1:11434/api/tags")
            response.raise_for_status()
            payload = response.json()
            entries = payload.get("models") if isinstance(payload, dict) else None
            if not isinstance(entries, list):
                raise ValueError("Invalid Ollama model list")
            models = [{"name": m["name"], "size": m.get("size", 0) if isinstance(m.get("size"), int) and m["size"] >= 0 else 0} for m in entries if isinstance(m, dict) and isinstance(m.get("name"), str)]
            model_state = "available" if models else "no_models"
    except (httpx.HTTPError, ValueError, AttributeError):
        pass
    memory = psutil.virtual_memory()
    speech_ready = inspect_speech()['state'] == 'ready'
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "ram_gb": round(memory.total / 1024**3, 1),
        "ram_available_gb": round(memory.available / 1024**3, 1),
        "gpu": gpu,
        "tools": {name: _tool_available(name) for name in ("git", "node", "cargo", "ffmpeg", "adb", "flutter", "wsl", "ollama")},
        "ollama": {"state": model_state, "models": models},
        "voice": {"verifier": "not_configured", "stt": "diagnostic_only" if speech_ready else "not_configured", "tts": "diagnostic_only" if speech_ready else "not_configured", "enrollment": "not_implemented"},
    }


def get_realtime_metrics() -> dict[str, Any]:
    """Returns real-time workstation CPU, RAM, GPU, and battery metrics."""
    cpu_percent = psutil.cpu_percent(interval=None)
    cpu_count = psutil.cpu_count(logical=True) or 1

    mem = psutil.virtual_memory()
    ram_data = {
        "used_gb": round(mem.used / (1024**3), 2),
        "total_gb": round(mem.total / (1024**3), 1),
        "percent": mem.percent,
        "available_gb": round(mem.available / (1024**3), 2),
    }

    gpu_data = None
    binary = shutil.which("nvidia-smi")
    if binary:
        try:
            result = subprocess.run(
                [
                    binary,
                    "--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=2,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode == 0 and result.stdout.strip():
                parts = [p.strip() for p in result.stdout.strip().splitlines()[0].split(",")]
                if len(parts) >= 5:
                    gpu_data = {
                        "name": parts[0],
                        "vram_used_mb": int(parts[1]),
                        "vram_total_mb": int(parts[2]),
                        "utilization_percent": int(parts[3]),
                        "temperature_c": int(parts[4]),
                    }
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass

    battery_data = None
    try:
        battery = psutil.sensors_battery()
        if battery:
            battery_data = {
                "percent": round(battery.percent, 1),
                "power_plugged": battery.power_plugged,
                "secs_left": battery.secsleft if battery.secsleft != getattr(psutil, "POWER_TIME_UNLIMITED", -1) else None,
            }
    except Exception:
        pass

    disk_data = None
    try:
        drive = "C:\\" if os.name == "nt" else "/"
        total_b, used_b, free_b = shutil.disk_usage(drive)
        disk_data = {
            "total_gb": round(total_b / (1024**3), 1),
            "used_gb": round(used_b / (1024**3), 1),
            "free_gb": round(free_b / (1024**3), 1),
            "percent": round((used_b / total_b) * 100, 1) if total_b > 0 else 0.0,
        }
    except Exception:
        pass

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu": {
            "percent": cpu_percent,
            "cores": cpu_count,
        },
        "ram": ram_data,
        "gpu": gpu_data,
        "battery": battery_data,
        "disk": disk_data,
        "process_count": len(psutil.pids()),
    }

