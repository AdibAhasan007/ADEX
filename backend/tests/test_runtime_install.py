import zipfile
import pytest
from adix.ai.install import safe_extract_zip


@pytest.mark.parametrize(
    "name",
    ["../escape.exe", "folder/../../escape.exe", "C:/escape.exe", "..\\escape.exe"],
)
def test_archive_escape_is_rejected_before_writing_any_file(tmp_path, name):
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("safe.txt", "ok")
        z.writestr(name, "bad")
    target = tmp_path / "target"
    target.mkdir()
    with pytest.raises(ValueError):
        safe_extract_zip(archive, target)
    assert list(target.iterdir()) == []
    assert not (tmp_path / "escape.exe").exists()


def test_regular_relative_files_extract_inside_runtime(tmp_path):
    archive = tmp_path / "runtime.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("lib/file.txt", "runtime")
    target = tmp_path / "target"
    target.mkdir()
    safe_extract_zip(archive, target)
    assert (target / "lib/file.txt").read_text() == "runtime"
