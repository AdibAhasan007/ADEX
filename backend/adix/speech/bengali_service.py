"""Persistent warm IPC worker for high-speed local Bengali speech synthesis."""

import json
import logging
import subprocess
import threading
import time
from pathlib import Path
from typing import Optional

from .profiles import worker_runtime

logger = logging.getLogger("adix.speech.bengali_service")

WORKER_SCRIPT = """
import io
import json
import os
import sys
import wave

# Third-party stdout silencing
real_stdout = sys.stdout
real_stdin = sys.stdin
sys.stdout = sys.stderr

try:
    import torch
    from adix.speech.bengali import synthesize_bengali
except Exception as e:
    real_stdout.write(json.dumps({"status": "init_error", "error": str(e)}) + "\\n")
    real_stdout.flush()
    sys.exit(1)

real_stdout.write(json.dumps({"status": "ready"}) + "\\n")
real_stdout.flush()

for line in real_stdin:
    line = line.strip()
    if not line:
        continue
    try:
        req = json.loads(line)
        if req.get("action") == "ping":
            real_stdout.write(json.dumps({"status": "pong"}) + "\\n")
            real_stdout.flush()
            continue
        if req.get("action") == "quit":
            break
            
        text = req.get("text", "")
        speaker = req.get("speaker", "Tapan")
        out_path = req.get("out_path", "")
        
        start = __import__("time").perf_counter()
        audio_bytes = synthesize_bengali(text, speaker=speaker)
        dur = round(__import__("time").perf_counter() - start, 3)
        
        if out_path:
            with open(out_path, "wb") as f:
                f.write(audio_bytes)
            real_stdout.write(json.dumps({"status": "ok", "duration_s": dur, "bytes_written": len(audio_bytes)}) + "\\n")
        else:
            import base64
            b64 = base64.b64encode(audio_bytes).decode("ascii")
            real_stdout.write(json.dumps({"status": "ok", "duration_s": dur, "audio_base64": b64}) + "\\n")
        real_stdout.flush()
    except Exception as exc:
        real_stdout.write(json.dumps({"status": "error", "error": str(exc)}) + "\\n")
        real_stdout.flush()
"""


class BengaliSpeechService:
    _instance: Optional["BengaliSpeechService"] = None
    _lock = threading.Lock()

    def __init__(self):
        self._proc: Optional[subprocess.Popen] = None
        self._proc_lock = threading.Lock()
        self._booting = False

    @classmethod
    def get_instance(cls) -> "BengaliSpeechService":
        with cls._lock:
            if cls._instance is None:
                cls._instance = BengaliSpeechService()
            return cls._instance

    def _ensure_worker(self, timeout: float = 60.0) -> bool:
        with self._proc_lock:
            if self._proc is not None and self._proc.poll() is None:
                return True

            try:
                exe, env = worker_runtime()
                logger.info("Spawning persistent Bengali speech worker using %s", exe)
                self._proc = subprocess.Popen(
                    [exe, "-u", "-c", WORKER_SCRIPT],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    env=env,
                    text=True,
                    bufsize=1,
                )

                # Wait for ready signal
                start_time = time.time()
                while time.time() - start_time < timeout:
                    if self._proc.poll() is not None:
                        err = self._proc.stderr.read() if self._proc.stderr else ""
                        logger.error("Bengali worker exited prematurely: %s", err)
                        self._proc = None
                        return False

                    line = self._proc.stdout.readline()
                    if line:
                        try:
                            msg = json.loads(line.strip())
                            if msg.get("status") == "ready":
                                logger.info("Bengali speech worker ready in %.2fs", time.time() - start_time)
                                return True
                        except Exception:
                            pass
                    time.sleep(0.1)

                logger.warning("Bengali worker failed to signal ready within timeout")
                return False
            except Exception as exc:
                logger.error("Failed to start Bengali speech worker: %s", exc)
                self._proc = None
                return False

    def synthesize_to_file(self, text: str, speaker: str, output_path: Path, timeout: float = 40.0) -> bool:
        if not self._ensure_worker(timeout=50.0):
            return False

        with self._proc_lock:
            if self._proc is None or self._proc.poll() is not None:
                return False

            try:
                output_path.parent.mkdir(parents=True, exist_ok=True)
                payload = json.dumps({
                    "text": text,
                    "speaker": speaker,
                    "out_path": str(output_path.resolve()),
                })
                self._proc.stdin.write(payload + "\n")
                self._proc.stdin.flush()

                # Read response
                line = self._proc.stdout.readline()
                if line:
                    res = json.loads(line.strip())
                    if res.get("status") == "ok" and output_path.is_file() and output_path.stat().st_size > 1000:
                        logger.info("Bengali speech synthesized in %.2fs: %s", res.get("duration_s", 0), output_path)
                        return True
                    else:
                        logger.warning("Worker error: %s", res.get("error"))
            except Exception as exc:
                logger.error("IPC communication error with Bengali worker: %s", exc)
                try:
                    if self._proc:
                        self._proc.kill()
                except Exception:
                    pass
                self._proc = None

        return False

    def close(self):
        with self._proc_lock:
            if self._proc is not None:
                try:
                    self._proc.stdin.write(json.dumps({"action": "quit"}) + "\n")
                    self._proc.stdin.flush()
                    self._proc.wait(timeout=2.0)
                except Exception:
                    try:
                        self._proc.kill()
                    except Exception:
                        pass
                finally:
                    self._proc = None
