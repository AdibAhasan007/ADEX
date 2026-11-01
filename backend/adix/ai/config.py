import os
from pathlib import Path
import shutil

MODEL = "qwen3.5:4b"
OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_VERSION = "0.40.5"
ARCHIVE_SHA256 = "5134ce7e3bc8e94d0494721c799ec293b429450d0c52461b0ee3647dd3bb4bb7"
ARCHIVE_URL = (
    f"https://github.com/ollama/ollama/releases/download/v{OLLAMA_VERSION}/ollama-windows-amd64.zip"
)


def data_root() -> Path:
    if os.environ.get("ADIX_DATA_DIR"):
        return Path(os.environ["ADIX_DATA_DIR"])
    ws_data = Path(__file__).resolve().parents[3] / ".adix_data"
    if ws_data.is_dir():
        local_app = os.environ.get("LOCALAPPDATA", "")
        if os.environ.get("PYTEST_CURRENT_TEST") and local_app and "AppData" not in local_app:
            return Path(local_app) / "ADIX"
        return ws_data
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "ADIX"


def runtime_binary():
    bundled = data_root() / "runtime" / f"ollama-{OLLAMA_VERSION}" / "ollama.exe"
    if bundled.is_file():
        return bundled
    system_ollama = shutil.which("ollama")
    if system_ollama:
        return Path(system_ollama)
    return bundled


def runtime_environment():
    return {
        **os.environ,
        "OLLAMA_HOST": "127.0.0.1:11434",
        "OLLAMA_MODELS": str(data_root() / "models"),
        "OLLAMA_NO_CLOUD": "1",
        "OLLAMA_NUM_PARALLEL": "1",
        "OLLAMA_MAX_LOADED_MODELS": "1",
        "OLLAMA_MAX_QUEUE": "2",
        "OLLAMA_CONTEXT_LENGTH": "4096",
        "OLLAMA_KEEP_ALIVE": "2m",
    }
