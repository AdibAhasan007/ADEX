"""Check pinned owner assets; downloads/package installs require explicit flags."""

import argparse
import hashlib
import json
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlsplit

import _adix_source  # noqa: F401
from adix.owner import model_assets as assets


def download_model(target: Path) -> None:
    if assets.validate_model(target):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.part")
    try:
        request = urllib.request.Request(assets.MODEL_URL, headers={"User-Agent": "ADIX-explicit-owner-setup"})
        started = time.monotonic()
        with urllib.request.urlopen(request, timeout=30) as response, temporary.open("xb") as output:
            if urlsplit(response.geturl()).scheme != "https":
                raise ValueError("Owner model download must remain HTTPS.")
            digest, total = hashlib.sha256(), 0
            while True:
                if time.monotonic() - started > 300:
                    raise TimeoutError("Owner model download exceeded five minutes.")
                chunk = response.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > assets.MODEL_BYTES:
                    raise ValueError("Owner model download exceeded its pinned byte size.")
                output.write(chunk)
                digest.update(chunk)
            if total != assets.MODEL_BYTES or digest.hexdigest() != assets.MODEL_SHA256:
                raise ValueError("Owner model download does not match its pinned size/SHA-256.")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Explicitly download the pinned 26.5 MB speaker model; no microphone access.")
    parser.add_argument("--install-runtime", action="store_true", help="Explicitly install the two pinned Sherpa packages into this interpreter.")
    args = parser.parse_args()
    if args.install_runtime:
        lock = Path(__file__).resolve().parents[1] / "backend" / "requirements-owner-lock.txt"
        subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "-r", str(lock)], check=True)
    if args.download:
        download_model(assets.model_path())
    print(json.dumps(assets.inspect_model(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
