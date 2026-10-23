"""Owned, bounded native-check subprocess. The --probe path never opens a prompt."""

import json
import sys

from . import native


def main(argv=None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments == ["--probe"]:
        try:
            is_available = bool(native.available())
            result = {"available": is_available,
                      "session_ready": bool(native.session_ready()) if is_available else False}
        except Exception:
            result = {"available": False, "session_ready": False}
    elif not arguments:
        try:
            state = native.authenticate_current_user()["state"]
            if state not in ("verified", "cancelled", "failed", "unavailable"):
                state = "failed"
        except Exception:
            state = "failed"
        result = {"state": state}
    else:
        result = {"state": "failed"}
    print(json.dumps(result, separators=(",", ":")), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
