"""Explicit download of pinned public model assets; never records or enrolls a speaker."""

import argparse
import hashlib
import time

import _adix_source  # noqa: F401
import httpx
from adix.speech.config import FILES, REPOSITORY, REVISION, model_path, validate_weights
from adix.speech.neural import (
    FILES as VOICE_FILES,
)
from adix.speech.neural import (
    RELEASE_URL,
    valid_voice_assets,
    voice_path,
)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    assets = [
        (
            model_path(),
            name,
            size,
            digest,
            f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/{name}",
        )
        for name, (size, digest) in FILES.items()
    ]
    assets.extend(
        (voice_path(), name, size, digest, f"{RELEASE_URL}/{name}")
        for name, (size, digest) in VOICE_FILES.items()
    )
    with httpx.Client(trust_env=False, follow_redirects=True, timeout=120) as client:
        for root, name, size, digest, url in assets:
            root.mkdir(parents=True, exist_ok=True)
            target = root / name
            if target.is_file():
                with target.open("rb") as source:
                    if (
                        target.stat().st_size == size
                        and hashlib.file_digest(source, "sha256").hexdigest() == digest
                    ):
                        print(f"{name}: already verified", flush=True)
                        continue
            temporary = target.with_suffix(".part")
            # A failed download is not an installed model. Restart only this fixed file.
            print(f"Downloading {name} ({size / 1e6:.1f} MB)", flush=True)
            count, shown = 0, time.monotonic()
            with client.stream(
                "GET",
                url,
            ) as response:
                response.raise_for_status()
                with temporary.open("wb") as output:
                    for block in response.iter_bytes(1024 * 1024):
                        count += len(block)
                        if count > size:
                            raise ValueError("Download exceeded pinned size.")
                        output.write(block)
                        if time.monotonic() - shown >= 10:
                            print(f"{name}: {100 * count / size:.0f}%", flush=True)
                            shown = time.monotonic()
            with temporary.open("rb") as source:
                if (
                    count != size
                    or hashlib.file_digest(source, "sha256").hexdigest() != digest
                ):
                    raise ValueError("Downloaded model failed SHA256 validation.")
            temporary.replace(target)
            print(f"{name}: SHA256 verified", flush=True)
    if not validate_weights(model_path()) or not valid_voice_assets():
        raise ValueError("Speech setup validation failed.")
    print(
        "Speech assets ready. Microphone and owner enrollment remain off.", flush=True
    )


if __name__ == "__main__":
    main()
