"""Private source worker. Never invoke a native build in the API event loop."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys


def _join_owned_windows_job():
    """Compatibility alias for the shared worker containment primitive."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from adix.owned_process_job import join_owned_windows_job

    return join_owned_windows_job()


def execute(workspace_root: Path, project_id: str, target: str, phase: str, title: str):
    from adix.builders import AndroidBuilder, IOSBuilder
    from adix.workspace.manager import WorkspaceManager

    manager = WorkspaceManager(workspace_root)
    builder = {"android": AndroidBuilder, "ios": IOSBuilder}[target]
    if phase == "scaffold":
        return builder.scaffold(manager, project_id, title, prompt=title)
    if phase != "verify":
        raise ValueError("Unsupported mobile worker phase.")
    if target == "android":
        analysis = builder.analyze_project(manager, project_id)
        record = builder.build_apk(manager, project_id)
        return [
            bool(analysis["syntax_valid"] and record.get("status") == "completed"),
            f"Android analysis: {analysis['analysis_verdict']}. Runtime: {record['runtime_verification']}.",
        ]
    analysis = builder.analyze_package(manager, project_id)
    # WSL-hosted Linux descendants are outside a Windows job. Until that route
    # has its own cancellation protocol, do not launch a build Stop cannot own.
    if os.name == "nt" and builder.preflight()["ready"]:
        return [False, "iOS build is unavailable: the WSL build route does not yet support bounded cancellation. Physical device verification remains pending."]
    record = builder.build_package(manager, project_id)
    return [
        bool(analysis["status"] == "compatible" and record.get("status") == "completed"),
        f"iOS analysis: {analysis['plugin_compatibility']}. Runtime: {record['runtime_verification']}.",
    ]


def main() -> int:
    try:
        _owned_job = _join_owned_windows_job()
        # -I ignores editable-install relocation and inherited Python paths.
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        workspace_root, project_id, target, phase, title = sys.argv[1:]
        result = execute(Path(workspace_root), project_id, target, phase, title)
        print(json.dumps({"result": result}, ensure_ascii=True), flush=True)
        return 0
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
