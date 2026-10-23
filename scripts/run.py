import argparse
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

root = Path(__file__).resolve().parent.parent
for p in (root, root / "backend"):
    p_str = str(p)
    if p_str not in sys.path:
        sys.path.insert(0, p_str)

URL = "http://127.0.0.1:8765"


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
    args = parser.parse_args()
    # Bind once and pass that socket into Uvicorn, preventing a port-check race.
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind(("127.0.0.1", 8765))
    except OSError:
        listener.close()
        print("Port 8765 is already occupied. If ADIX is running, open " + URL + ". No existing process was stopped.")
        return 1
    if not args.no_browser:
        threading.Thread(target=open_when_ready, daemon=True).start()
    print("ADIX source mode: " + URL + " | Ctrl+C stops the service. Microphone off.")
    try:
        uvicorn.Server(uvicorn.Config("adix.app:create_app", factory=True, host="127.0.0.1", port=8765)).run(sockets=[listener])
    finally:
        listener.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
