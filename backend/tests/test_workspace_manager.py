from pathlib import Path
import sys
import pytest

from adix.workspace.manager import WorkspaceManager


def test_workspace_creates_project_dir(tmp_path: Path):
    manager = WorkspaceManager(base_dir=tmp_path)
    proj_dir = manager.get_project_dir("demo_project_1")
    assert proj_dir.exists()
    assert proj_dir.is_dir()
    assert proj_dir.name == "demo_project_1"


def test_invalid_project_id_rejected(tmp_path: Path):
    manager = WorkspaceManager(base_dir=tmp_path)
    for invalid in ["../escape", "a/b", "c\\d", "proj:1", "proj space", ""]:
        with pytest.raises(ValueError):
            manager.get_project_dir(invalid)


def test_write_read_list_file_in_workspace(tmp_path: Path):
    manager = WorkspaceManager(base_dir=tmp_path)
    project_id = "test_project"

    manager.write_file(project_id, "src/main.py", "print('hello world')\n")
    manager.write_file(project_id, "data/config.json", '{"version": 1}\n')

    # Read back
    content = manager.read_file(project_id, "src/main.py")
    assert content == "print('hello world')\n"

    # List files
    files = manager.list_files(project_id)
    paths = [f.path for f in files]
    assert paths == ["data/config.json", "src/main.py"]
    assert all(f.size_bytes > 0 for f in files)
    assert all(f.modified_at for f in files)


def test_path_traversal_strictly_rejected(tmp_path: Path):
    manager = WorkspaceManager(base_dir=tmp_path)
    project_id = "secure_project"

    traversal_paths = [
        "../escaped.txt",
        "../../system.ini",
        "nested/../../outside.txt",
        "/etc/passwd",
        "C:\\Windows\\System32\\cmd.exe",
    ]

    for bad_path in traversal_paths:
        with pytest.raises(PermissionError):
            manager.write_file(project_id, bad_path, "malicious payload")

        with pytest.raises(PermissionError):
            manager.read_file(project_id, bad_path)

        with pytest.raises(PermissionError):
            manager.delete_file(project_id, bad_path)


def test_delete_file(tmp_path: Path):
    manager = WorkspaceManager(base_dir=tmp_path)
    project_id = "delete_project"

    manager.write_file(project_id, "temp.txt", "temp content")
    assert manager.read_file(project_id, "temp.txt") == "temp content"

    assert manager.delete_file(project_id, "temp.txt") is True
    assert manager.delete_file(project_id, "temp.txt") is False

    with pytest.raises(FileNotFoundError):
        manager.read_file(project_id, "temp.txt")


def test_execute_command_success(tmp_path: Path):
    manager = WorkspaceManager(base_dir=tmp_path)
    project_id = "exec_project"

    res = manager.execute_command(
        project_id,
        [sys.executable, "-c", "import os; print('CWD:', os.path.basename(os.getcwd()))"],
    )
    assert res.exit_code == 0
    assert not res.timed_out
    assert "CWD: exec_project" in res.stdout


def test_execute_command_timeout(tmp_path: Path):
    manager = WorkspaceManager(base_dir=tmp_path)
    project_id = "timeout_project"

    res = manager.execute_command(
        project_id,
        [sys.executable, "-c", "import time; time.sleep(3)"],
        timeout_s=0.3,
    )
    assert res.timed_out is True
    assert res.exit_code == -1
