"""Private direct builder worker. All native descendants belong to its job/session."""

from contextlib import redirect_stdout
import json
from pathlib import Path
import sys


def execute(root: Path, request: dict):
    from adix.builders import AndroidBuilder, FullStackBuilder, GameBuilder, IOSBuilder, WebBuilder
    from adix.builders.operations import validate_request
    from adix.workspace.manager import WorkspaceManager

    validate_request(root, request)
    manager = WorkspaceManager(root)
    target, project_id = request["target"], request["project_id"]
    builder = {
        "web": WebBuilder,
        "fullstack": FullStackBuilder,
        "game": GameBuilder,
        "android": AndroidBuilder,
        "ios": IOSBuilder,
    }[target]
    if request["operation"] == "scaffold":
        kwargs = {"game_type": request["game_type"]} if target == "game" else {}
        return builder.scaffold(manager, project_id, request["title"], request["prompt"], **kwargs)
    if target == "android":
        return builder.build_apk(manager, project_id)
    return builder.build_package(manager, project_id)


def main():
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from adix.owned_process_job import join_owned_windows_job
        from adix.builders.operations import MAX_REQUEST_BYTES

        _owned_job = join_owned_windows_job()
        raw = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
        if len(raw) > MAX_REQUEST_BYTES:
            raise ValueError("Builder request exceeds its size limit.")
        request = json.loads(raw)
        with redirect_stdout(sys.stderr):
            result = execute(Path(sys.argv[1]), request)
        print(json.dumps({"result": result}, ensure_ascii=True, allow_nan=False), flush=True)
        return 0
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
