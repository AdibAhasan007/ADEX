"""Persistent warm IPC worker for high-speed local Bengali speech synthesis."""

import json
import logging
import os
import queue
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

import psutil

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
        self._request_lock = threading.RLock()
        self._responses = None
        self._generation = 0

    @classmethod
    def get_instance(cls) -> "BengaliSpeechService":
        with cls._lock:
            if cls._instance is None:
                cls._instance = BengaliSpeechService()
            return cls._instance

    def _ensure_worker(self, timeout: float = 60.0) -> bool:
        with self._request_lock:
            with self._proc_lock:
                if self._proc is not None and self._proc.poll() is None:
                    return True
                generation = self._generation
                old_process = self._proc
            if old_process is not None:
                self._discard(old_process)
            proc = None
            try:
                exe, env = worker_runtime()
                proc = subprocess.Popen(
                    [exe, "-S", "-u", "-c", WORKER_SCRIPT],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    env=env, text=True, encoding="utf-8", errors="replace", bufsize=1,
                )
                responses = queue.Queue(maxsize=8)
                threading.Thread(target=self._read_stdout, args=(proc, responses), daemon=True).start()
                threading.Thread(target=self._drain_stderr, args=(proc,), daemon=True).start()
                with self._proc_lock:
                    stale = generation != self._generation
                    if not stale:
                        self._proc, self._responses = proc, responses
                if stale:
                    self._discard(proc)
                    return False
                message = self._read_message(proc, responses, time.monotonic() + timeout)
                if message and message.get("status") == "ready":
                    return True
            except Exception as exc:
                logger.warning("Bengali worker startup failed (%s).", type(exc).__name__)
            if proc is not None:
                self._discard(proc)
            return False

    @staticmethod
    def _read_stdout(proc, responses):
        try:
            while True:
                line = proc.stdout.readline(65537)
                if not line:
                    break
                if len(line) > 65536 or not line.endswith("\n"):
                    responses.put_nowait('{"status":"protocol_error"}')
                    break
                responses.put_nowait(line)
        except (OSError, ValueError, queue.Full):
            pass
        finally:
            try:
                responses.put_nowait(None)
            except queue.Full:
                pass

    @staticmethod
    def _drain_stderr(proc):
        # Libraries can emit enough diagnostics to fill a pipe. Drain without
        # retaining speech, output paths or unbounded logs in memory.
        try:
            while proc.stderr.read(4096):
                pass
        except (OSError, ValueError):
            pass

    def _read_message(self, proc, responses, deadline):
        while time.monotonic() < deadline:
            with self._proc_lock:
                if self._proc is not proc:
                    return None
            try:
                line = responses.get(timeout=min(0.05, max(0.001, deadline - time.monotonic())))
            except queue.Empty:
                continue
            if line is None:
                return None
            try:
                value = json.loads(line)
                return value if isinstance(value, dict) else None
            except ValueError:
                return None
        return None

    def _discard(self, proc):
        with self._proc_lock:
            if self._proc is proc:
                self._proc, self._responses = None, None
        try:
            helpers = psutil.Process(proc.pid).children(recursive=True)
        except psutil.NoSuchProcess:
            helpers = []
        for helper in helpers:
            try:
                helper.kill()
            except psutil.NoSuchProcess:
                pass
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=0.5)
        if helpers:
            psutil.wait_procs(helpers, timeout=0.5)
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream:
                stream.close()

    def synthesize_to_file(self, text: str, speaker: str, output_path: Path, timeout: float = 40.0) -> bool:
        if timeout <= 0 or not self._request_lock.acquire(timeout=timeout):
            return False
        temporary = output_path.with_name(f".{output_path.name}.{uuid.uuid4().hex}.tmp")
        proc = None
        succeeded = False
        try:
            deadline = time.monotonic() + timeout
            if not self._ensure_worker(timeout=timeout):
                return False
            with self._proc_lock:
                proc, responses = self._proc, self._responses
            if proc is None or proc.poll() is not None:
                return False
            output_path.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps({"text": text, "speaker": speaker, "out_path": str(temporary.resolve())})
            proc.stdin.write(payload + "\n")
            proc.stdin.flush()
            result = self._read_message(proc, responses, deadline)
            if result and result.get("status") == "ok" and temporary.is_file() and temporary.stat().st_size > 1000:
                with self._proc_lock:
                    if self._proc is proc:
                        os.replace(temporary, output_path)
                        succeeded = True
                        return True
        except Exception as exc:
            logger.warning("Bengali worker request failed (%s).", type(exc).__name__)
        finally:
            try:
                if proc is not None and not succeeded:
                    self._discard(proc)
                temporary.unlink(missing_ok=True)
            finally:
                self._request_lock.release()
        return False

    def close(self):
        with self._proc_lock:
            self._generation += 1
            proc = self._proc
            self._proc, self._responses = None, None
        if proc is not None:
            self._discard(proc)
