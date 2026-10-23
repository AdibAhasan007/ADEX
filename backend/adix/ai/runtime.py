"""Own only the portable process started by ADIX; never terminate other services."""

import asyncio
import subprocess

import httpx
import psutil

from .config import OLLAMA_URL, data_root, runtime_binary, runtime_environment


class ManagedRuntime:
    def __init__(self):
        self.process = None
        self.log = None

    async def reachable(self):
        try:
            async with httpx.AsyncClient(timeout=1, trust_env=False) as client:
                response = await client.get(OLLAMA_URL + "/api/version")
                return response.status_code == 200 and isinstance(
                    response.json().get("version"), str
                )
        except (httpx.HTTPError, ValueError, AttributeError):
            return False

    async def start(self):
        if await self.reachable():
            return "external"
        binary = runtime_binary()
        if not binary.is_file():
            return "not_installed"
        logs = data_root() / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        self.log = (logs / "ollama.log").open("ab")
        try:
            self.process = subprocess.Popen(
                [str(binary), "serve"],
                env=runtime_environment(),
                stdout=self.log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            for _ in range(40):
                if self.process.poll() is not None:
                    return "failed"
                if await self.reachable():
                    return "managed"
                await asyncio.sleep(0.2)
            return "starting"
        except OSError:
            return "failed"

    async def close(self):
        if self.process is not None and self.process.poll() is None:
            # Windows TerminateProcess does not terminate model-runner children.
            # Capture identities before the owned parent exits; psutil protects
            # against killing an unrelated process if a child PID is reused.
            try:
                children = psutil.Process(self.process.pid).children(recursive=True)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                children = []
            self.process.terminate()
            for child in reversed(children):
                try:
                    child.terminate()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            try:
                await asyncio.to_thread(self.process.wait, timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
                await asyncio.to_thread(self.process.wait, timeout=3)
            _, alive = await asyncio.to_thread(psutil.wait_procs, children, timeout=3)
            for child in alive:
                try:
                    child.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            if alive:
                await asyncio.to_thread(psutil.wait_procs, alive, timeout=3)
        if self.log is not None:
            self.log.close()
