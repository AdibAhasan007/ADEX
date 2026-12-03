"""Owned speaker worker: bounded WAV stdin, normalized embedding JSON stdout."""

from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import sys


def main():
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from adix.owned_process_job import join_owned_windows_job
        _job = join_owned_windows_job()
        os.environ.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"})
        from adix.owner.pinned_engine import extract_embedding
        path, = sys.argv[1:]
        data = sys.stdin.buffer.read(2_000_001)
        with redirect_stdout(sys.stderr):
            result = extract_embedding(data, Path(path))
        print(json.dumps(result, ensure_ascii=True, allow_nan=False), flush=True)
        return 0
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
