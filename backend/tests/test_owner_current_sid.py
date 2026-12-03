"""Read-only SID lookup uses a simulated ABI; no identity prompt is displayed."""

import ctypes

import pytest

from adix.owner import native


class TokenAPI:
    def __init__(self, sid="S-1-5-21-123-456-789-1001"):
        self.sid = ctypes.create_unicode_buffer(sid)
        self.binary_sid = ctypes.create_string_buffer(64)
        self.closed = []
        self.freed = []
        self.error = 122
        self.open_ok = True
        self.read_ok = True
        self.convert_ok = True

    def get_last_error(self):
        return self.error

    def GetCurrentProcess(self):
        return -1

    def OpenProcessToken(self, process, access, output):
        assert (process, access) == (-1, 8)
        if self.open_ok:
            output._obj.value = 0x1_0000_0011
        return self.open_ok

    def GetTokenInformation(self, token, kind, buffer, size, required):
        assert token.value == 0x1_0000_0011 and kind == 1
        required._obj.value = ctypes.sizeof(native._TOKEN_USER)
        if buffer is None:
            return False
        if not self.read_ok:
            return False
        target = ctypes.cast(buffer, ctypes.POINTER(native._TOKEN_USER))
        target.contents.User.Sid = ctypes.addressof(self.binary_sid)
        return True

    def ConvertSidToStringSidW(self, sid, output):
        assert sid == ctypes.addressof(self.binary_sid)
        ctypes.cast(output, ctypes.POINTER(ctypes.c_void_p)).contents.value = (
            ctypes.addressof(self.sid)
        )
        return self.convert_ok

    def LocalFree(self, pointer):
        self.freed.append(pointer.value)
        return None

    def CloseHandle(self, handle):
        self.closed.append(handle.value)
        return True


def install_api(monkeypatch, **kwargs):
    api = TokenAPI(**kwargs)
    monkeypatch.setattr(native, "_load_api", lambda: api)
    return api


def test_current_sid_is_read_only_and_cleans_allocations(monkeypatch):
    api = install_api(monkeypatch)
    assert native.current_user_sid() == api.sid.value
    assert api.closed == [0x1_0000_0011]
    assert api.freed == [ctypes.addressof(api.sid)]


def test_unavailable_sid_lookup_fails_closed(monkeypatch):
    monkeypatch.setattr(native, "_load_api", lambda: None)
    assert native.current_user_sid() is None


@pytest.mark.parametrize("change", ["open_ok", "read_ok", "convert_ok"])
def test_native_sid_failure_returns_none_and_cleans_allocations(monkeypatch, change):
    api = install_api(monkeypatch)
    setattr(api, change, False)
    assert native.current_user_sid() is None
    assert api.closed == ([] if change == "open_ok" else [0x1_0000_0011])
    assert api.freed == ([ctypes.addressof(api.sid)] if change == "convert_ok" else [])


@pytest.mark.parametrize("sid", [
    "", "owner", "S-2-5-21-1", "S-1-5", "S-1-5-4294967296",
    "S-1-281474976710656-1", "S-1-5--1", "S-1-5-01",
    "S-1-5-1\n", "S-1-5" + "-1" * 16,
])
def test_invalid_or_unbounded_sid_strings_are_rejected(monkeypatch, sid):
    api = install_api(monkeypatch, sid=sid)
    assert native.current_user_sid() is None
    assert api.closed and api.freed


def test_sid_lookup_exception_is_sanitized_and_token_closed(monkeypatch):
    api = install_api(monkeypatch)

    def fail(*args):
        raise OSError("private native details")

    api.ConvertSidToStringSidW = fail
    assert native.current_user_sid() is None
    assert api.closed == [0x1_0000_0011]
    assert not api.freed
