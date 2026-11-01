"""Resolve this checkout before any stale editable install after moving the source."""

import sys
from pathlib import Path

backend = str(Path(__file__).resolve().parents[1] / "backend")
if backend in sys.path:
    sys.path.remove(backend)
sys.path.insert(0, backend)
