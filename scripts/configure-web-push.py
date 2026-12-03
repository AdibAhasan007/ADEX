"""Generate local Web Push VAPID configuration without writing secrets to source control."""

from __future__ import annotations

import argparse
import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)
from py_vapid import Vapid

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Create private ADEX Web Push VAPID settings.")
    parser.add_argument("--subject", required=True, help="A valid VAPID subject, for example mailto:you@example.com")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output env file (default: ADIX_DATA_DIR/web-push.env or .adix_data/web-push.env).",
    )
    parser.add_argument("--force", action="store_true", help="Replace an existing VAPID key file.")
    args = parser.parse_args()

    output = args.output or Path(os.environ.get("ADIX_DATA_DIR", ROOT / ".adix_data")) / "web-push.env"
    output = output.expanduser().resolve()
    if output.exists() and not args.force:
        parser.error(f"{output} already exists; use --force only if rotation is intended.")

    vapid = Vapid()
    vapid.generate_keys()
    public_key = base64.urlsafe_b64encode(
        vapid.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    ).rstrip(b"=").decode("ascii")
    private_key = vapid.private_key.private_bytes(
        Encoding.PEM,
        PrivateFormat.PKCS8,
        NoEncryption(),
    ).decode("ascii").replace("\n", "\\n")

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        "\n".join(
            [
                f"ADIX_WEB_PUSH_VAPID_PUBLIC_KEY={public_key}",
                f"ADIX_WEB_PUSH_VAPID_PRIVATE_KEY={private_key}",
                f"ADIX_WEB_PUSH_VAPID_SUBJECT={args.subject.strip()}",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(f"Web Push VAPID configuration written to {output}")
    print("Keep this file private. Restart ADEX after changing it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
