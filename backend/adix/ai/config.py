import os
from pathlib import Path

MODEL = "qwen3.5:4b"
OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_VERSION = "0.40.5"
ARCHIVE_SHA256 = "5134ce7e3bc8e94d0494721c799ec293b429450d0c52461b0ee3647dd3bb4bb7"
ARCHIVE_URL = (
    f"https://github.com/ollama/ollama/releases/download/v{OLLAMA_VERSION}/ollama-windows-amd64.zip"
)


def data_root():
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share")) / "ADIX"


def runtime_binary():
    return data_root() / "runtime" / f"ollama-{OLLAMA_VERSION}" / "ollama.exe"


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
