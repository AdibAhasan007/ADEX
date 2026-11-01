"""Setup helpers validate fixed public assets without downloading or native work."""

import hashlib
import importlib.util
from pathlib import Path

import pytest


def module():
    path = Path(__file__).parents[2] / "scripts/setup-template-browser-image.py"
    if not path.is_file():
        pytest.fail("Fixed public browser setup helper is missing")
    spec = importlib.util.spec_from_file_location("browser_image_setup", path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


def test_runtime_lock_requires_exact_reviewed_base_and_four_fixed_wheels():
    helper = module()
    value = helper.read_runtime()
    assert value["base_image"].endswith("07c5362a4512ffca347cc5d1a888ff5e6375ff6b9314e97813effcc0fc7d5593")
    assert len(value["wheels"]) == 4
    assert {x["package"] for x in value["wheels"]} == {"playwright", "pyee", "greenlet", "typing_extensions"}


def test_cached_wheel_is_verified_by_exact_size_and_hash(tmp_path):
    helper = module()
    raw = b"Public synthetic wheel bytes, never installed."
    path = tmp_path / "public.whl"
    expected = {"filename": path.name, "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    path.write_bytes(raw)
    assert helper.valid_wheel(path, expected)
    path.write_bytes(raw + b"changed")
    assert not helper.valid_wheel(path, expected)


def test_wheel_cache_does_not_follow_symlink(tmp_path):
    helper = module()
    path = tmp_path / "public.whl"
    target = tmp_path / "public-target"
    target.write_bytes(b"public")
    try:
        path.symlink_to(target)
    except OSError:
        pytest.skip("Symlink privilege unavailable")
    expected = {"filename": path.name, "size_bytes": 6, "sha256": hashlib.sha256(b"public").hexdigest()}
    assert not helper.valid_wheel(path, expected)


def test_public_wheel_download_has_a_total_deadline(tmp_path, monkeypatch):
    helper = module()
    raw = b"public"
    expected = {"filename": "public.whl", "size_bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "url": "https://files.pythonhosted.org/packages/public.whl"}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def read(self, _count):
            return raw

        def read1(self, _count):
            return raw

    class Opener:
        def open(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(helper, "OUTPUT", tmp_path)
    monkeypatch.setattr(helper.urllib.request, "build_opener", lambda *_args: Opener())
    values = iter([0, 61, 61])
    monkeypatch.setattr(__import__("time"), "monotonic", lambda: next(values))
    with pytest.raises(TimeoutError):
        helper.fetch_wheels({"wheels": [expected]})
    assert not (tmp_path / "wheels/public.whl").exists()


@pytest.mark.parametrize("cancel_before", [True, False])
def test_setup_stop_prevents_next_request_or_post_cancel_cache_write(tmp_path, monkeypatch, cancel_before):
    import threading

    helper = module()
    stop = threading.Event()
    if cancel_before:
        stop.set()
    calls = []
    chunks = [b"public", b""]

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def read1(self, _count):
            value = chunks.pop(0)
            if not value:
                stop.set()
            return value

    class Opener:
        def open(self, *_args, **_kwargs):
            calls.append(True)
            return Response()

    monkeypatch.setattr(helper, "OUTPUT", tmp_path)
    monkeypatch.setattr(helper.urllib.request, "build_opener", lambda *_args: Opener())
    wheel = {"filename": "public.whl", "size_bytes": 6, "sha256": hashlib.sha256(b"public").hexdigest(), "url": "https://files.pythonhosted.org/packages/public.whl"}
    with pytest.raises(TimeoutError):
        helper.fetch_wheels({"wheels": [wheel]}, stop)
    assert calls == ([] if cancel_before else [True])
    assert not (tmp_path / "wheels/public.whl").exists()
