"""Interrupted local writes preserve old bytes; reads obey the requested bound."""

from pathlib import Path

import pytest

from adix.workspace.manager import WorkspaceManager


@pytest.mark.parametrize("content", ["new content", b"new content"])
def test_interrupted_write_preserves_existing_file_and_removes_staging(tmp_path, monkeypatch, content):
    workspace = WorkspaceManager(tmp_path / "work")
    target = workspace.write_file("project", "kept.txt", b"original")
    original_open = Path.open
    class BrokenWriter:
        def __init__(self, handle):
            self.handle = handle
        def __enter__(self):
            self.handle.__enter__()
            return self
        def __exit__(self, *args):
            return self.handle.__exit__(*args)
        def write(self, value):
            self.handle.write(value[:2])
            raise OSError("Controlled interruption")
    def interrupted(path, mode="r", *args, **kwargs):
        handle = original_open(path, mode, *args, **kwargs)
        return BrokenWriter(handle) if mode in {"w", "wb", "x", "xb"} else handle
    monkeypatch.setattr(Path, "open", interrupted)
    with pytest.raises(OSError, match="Controlled interruption"):
        workspace.write_file("project", "kept.txt", content)
    assert target.read_bytes() == b"original"
    assert not list(target.parent.glob("*.pending"))


def test_bounded_read_never_loads_entire_large_artifact(tmp_path, monkeypatch):
    workspace = WorkspaceManager(tmp_path / "work")
    target = workspace.write_file("project", "source.txt", "abcdefghij")
    original_open = Path.open
    class BoundedReader:
        def __init__(self, handle):
            self.handle = handle
        def __enter__(self):
            self.handle.__enter__()
            return self
        def __exit__(self, *args):
            return self.handle.__exit__(*args)
        def read(self, size=-1):
            assert size == 4, "Artifact read exceeded its declared byte allowance"
            return self.handle.read(size)
    def bounded(path, mode="r", *args, **kwargs):
        handle = original_open(path, mode, *args, **kwargs)
        return BoundedReader(handle) if path == target and mode == "rb" else handle
    monkeypatch.setattr(Path, "open", bounded)
    assert workspace.read_file("project", "source.txt", max_bytes=4) == "abcd"


@pytest.mark.anyio
async def test_revocation_during_fsync_cannot_replace_an_existing_artifact(tmp_path, monkeypatch):
    import os
    from adix.agent.contracts import ToolCall
    from adix.agent.tools import ToolGateway
    from authority_fixtures import scoped_authority

    workspace = WorkspaceManager(tmp_path / "work")
    target = workspace.write_file("project_fixture", "kept.txt", "original")
    _registry, authority = scoped_authority(workspace)
    authority.claim()
    original_fsync = os.fsync
    def revoke_before_publish(fd):
        original_fsync(fd)
        authority.revoke()
    monkeypatch.setattr(os, "fsync", revoke_before_publish)
    result = await ToolGateway(workspace).dispatch(
        ToolCall("write", "write_file", {"rel_path": "kept.txt", "content": "new content"}), authority)
    assert not result.success
    assert target.read_text(encoding="utf-8") == "original"
    assert not list(target.parent.glob("*.pending"))
