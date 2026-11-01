import argparse
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

root = Path(__file__).resolve().parent.parent
for p in (root, root / "backend"):
    p_str = str(p)
    if p_str not in sys.path:
        sys.path.insert(0, p_str)

URL = "http://127.0.0.1:8765"
PRIVATE_ENV_KEYS = {
    "ADIX_WEB_PUSH_VAPID_PUBLIC_KEY",
    "ADIX_WEB_PUSH_VAPID_PRIVATE_KEY",
    "ADIX_WEB_PUSH_VAPID_SUBJECT",
}


def load_private_env(path: Path):
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key in PRIVATE_ENV_KEYS and key not in os.environ:
            parsed = value.strip()
            os.environ[key] = parsed.replace("\\n", "\n") if key.endswith("PRIVATE_KEY") else parsed


def open_when_ready():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(30):
        try:
            with opener.open(URL + "/api/snapshot", timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(URL)
                    return
        except OSError:
            time.sleep(0.2)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--lan",
        action="store_true",
        help="Expose the companion page on the local network for one-time phone pairing.",
    )
    args = parser.parse_args()
    if not (root / "frontend" / "dist" / "index.html").is_file():
        print("UI build is missing. Run scripts/setup.ps1 first.", file=sys.stderr)
        return 1
    try:
        import adix.app  # noqa: F401
        import uvicorn
    except ImportError as error:
        print(f"ADIX dependencies are unavailable ({error}). Run scripts/setup.ps1.", file=sys.stderr)
        return 1
    # Bind once and pass that socket into Uvicorn, preventing a port-check race.
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    bind_host = "0.0.0.0" if args.lan else "127.0.0.1"
    try:
        listener.bind((bind_host, 8765))
    except OSError:
        listener.close()
        print("Port 8765 is already occupied. If ADIX is running, open " + URL + ". No existing process was stopped.")
        return 1
    if not args.no_browser:
        threading.Thread(target=open_when_ready, daemon=True).start()
    os.environ.pop("ADIX_ALLOW_TEST_BYPASS", None)
    if args.lan:
        os.environ["ADIX_LAN_MODE"] = "1"
        addresses = socket.gethostbyname_ex(socket.gethostname())[2]
        local_ip = next((address for address in addresses if not address.startswith("127.")), "127.0.0.1")
        print(
            f"ADIX LAN mode: http://{local_ip}:8765/remote | "
            "Pair from Settings, then stop LAN mode when finished. Ctrl+C stops the service."
        )
    else:
        os.environ.pop("ADIX_LAN_MODE", None)
        print("ADIX source mode: " + URL + " | Ctrl+C stops the service. Microphone off.")
    source_data = root / ".adix_data"
    if source_data.is_dir():
        os.environ.setdefault("ADIX_DATA_DIR", str(source_data.resolve()))
        os.environ.setdefault("OLLAMA_MODELS", str((source_data / "models").resolve()))
    load_private_env(Path(os.environ.get("ADIX_DATA_DIR", source_data)) / "web-push.env")
    try:
        # ADEX owns its bounded speech/runtime process model. Do not let a
        # hosting environment's WEB_CONCURRENCY create workers with a
        # different interpreter or data/runtime state.
        config = uvicorn.Config(
            "adix.app:create_app",
            factory=True,
            host=bind_host,
            port=8765,
            workers=1,
            reload=False,
        )
        uvicorn.Server(config).run(sockets=[listener])
    finally:
        listener.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
