"""Native calls are replaced: tests must never display a credential prompt."""

import ctypes
import importlib
import json

import pytest


def boundary():
    try:
        return importlib.import_module("adix.owner.native")
    except ModuleNotFoundError:
        pytest.fail("The native current-account reauthentication boundary is missing.")


class FakeWin32:
    """Only the OS ABI is simulated; production buffer/decision/cleanup code runs."""

    def __init__(self):
        self.error = 0
        self.prompt_result = 0
        self.logon_ok = True
        self.same_sid = True
        self.marshaled = False
        self.unpacked = True
        self.oversized = False
        self.ready = True
        self.input_desktop_name = "Default"
        self.station_name = "WinSta0"
        self.after_prompt_ready = True
        self.prompt_calls = 0
        self.logon_calls = 0
        self.closed = []
        self.desktops_closed = []
        self.buffers = []
        self.blob = ctypes.create_string_buffer(b"credential serialization")
        self.freed = False
        self.sid_buffers = [ctypes.create_string_buffer(b"current"),
                            ctypes.create_string_buffer(b"other")]

    @staticmethod
    def set_value(pointer, value):
        pointer._obj.value = value

    def get_last_error(self):
        return self.error

    def GetCurrentProcessId(self):
        return 123

    def ProcessIdToSessionId(self, pid, session):
        self.set_value(session, 7)
        return True

    def WTSGetActiveConsoleSessionId(self):
        return 7 if self.ready else 8

    def GetProcessWindowStation(self):
        return 11

    def OpenInputDesktop(self, flags, inherit, access):
        assert (flags, inherit, access) == (0, False, 1)
        return 12

    def GetUserObjectInformationW(self, handle, index, buffer, length, required):
        assert index == 2
        name = self.station_name if handle == 11 else self.input_desktop_name
        needed = (len(name) + 1) * ctypes.sizeof(ctypes.c_wchar)
        self.set_value(required, needed)
        if buffer is None or length < needed:
            self.error = 122
            return False
        buffer.value = name
        return True

    def CloseDesktop(self, handle):
        self.desktops_closed.append(handle)
        return True

    def GetCurrentProcess(self):
        return -1

    def OpenProcessToken(self, process, access, output):
        assert process == -1 and access == 8
        self.set_value(output, 21)
        return True

    def GetTokenInformation(self, token, info, buffer, size, required):
        native = boundary()
        assert info == 1
        needed = ctypes.sizeof(native._TOKEN_USER)
        self.set_value(required, needed)
        if buffer is None:
            self.error = 122
            return False
        token_value = token.value if hasattr(token, "value") else token
        sid_index = 1 if token_value == 22 and not self.same_sid else 0
        target = ctypes.cast(buffer, ctypes.POINTER(native._TOKEN_USER))
        target.contents.User.Sid = ctypes.addressof(self.sid_buffers[sid_index])
        return True

    def CredUIPromptForWindowsCredentialsW(self, info, error, package, incoming,
                                         incoming_size, output, output_size, save, flags):
        self.prompt_calls += 1
        assert flags == 0x1200 and save is None
        assert incoming is None and incoming_size == 0
        assert error == 0
        self.set_value(output, ctypes.addressof(self.blob))
        self.set_value(output_size, ctypes.sizeof(self.blob))
        self.ready = self.after_prompt_ready
        return self.prompt_result

    def CredUnPackAuthenticationBufferW(self, flags, blob, size, user, user_size,
                                      domain, domain_size, password, password_size):
        assert flags == 1
        if user is None:
            for pointer, value in ((user_size, 9), (domain_size, 8), (password_size, 12)):
                self.set_value(pointer, 100000 if self.oversized else value)
            self.error = 122
            return False
        self.buffers.extend([user, domain, password])
        user.value = "fakeuser"
        domain.value = "FAKEPC"
        password.value = "test-secret"
        return self.unpacked

    def CredIsMarshaledCredentialW(self, user):
        return self.marshaled

    def LogonUserW(self, user, domain, password, logon_type, provider, output):
        self.logon_calls += 1
        assert logon_type == 2 and provider == 0
        # Access the array directly: no immutable password value is created here.
        assert password[0] == "t"
        if self.logon_ok:
            self.set_value(output, 22)
        return self.logon_ok

    def EqualSid(self, first, second):
        return first == second

    def CloseHandle(self, handle):
        self.closed.append(handle.value if hasattr(handle, "value") else handle)
        return True

    def CoTaskMemFree(self, pointer):
        assert bytes(self.blob) == bytes(ctypes.sizeof(self.blob))
        self.freed = True


def setup_boundary(monkeypatch):
    native = boundary()
    api = FakeWin32()
    monkeypatch.setattr(native, "_load_api", lambda: api)
    return native, api


def assert_cleared(api):
    assert api.freed
    assert all(bytes(buffer) == bytes(ctypes.sizeof(buffer)) for buffer in api.buffers)
    assert 21 in api.closed


def test_available_and_session_probe_never_prompt(monkeypatch):
    native, api = setup_boundary(monkeypatch)
    assert native.available() is True
    assert native.session_ready() is True
    assert api.prompt_calls == 0
    assert api.desktops_closed == [12]


def test_success_requires_logon_and_matching_current_account(monkeypatch):
    native, api = setup_boundary(monkeypatch)
    assert native.authenticate_current_user() == {"state": "verified"}
    assert api.prompt_calls == 1 and api.logon_calls == 1
    assert 22 in api.closed
    assert_cleared(api)


@pytest.mark.parametrize("prompt_result,state", [(1223, "cancelled"), (5, "failed")])
def test_cancelled_and_failed_prompt_never_log_on_and_clear_blob(monkeypatch,
                                                               prompt_result, state):
    native, api = setup_boundary(monkeypatch)
    api.prompt_result = prompt_result
    assert native.authenticate_current_user() == {"state": state}
    assert api.logon_calls == 0
    assert_cleared(api)


@pytest.mark.parametrize("change", ["logon_ok", "same_sid", "unpacked"])
def test_invalid_credentials_other_account_or_bad_unpack_fail_closed(monkeypatch, change):
    native, api = setup_boundary(monkeypatch)
    setattr(api, change, False)
    assert native.authenticate_current_user() == {"state": "failed"}
    assert_cleared(api)


def test_lock_or_user_switch_during_prompt_invalidates_success(monkeypatch):
    native, api = setup_boundary(monkeypatch)
    api.after_prompt_ready = False
    assert native.authenticate_current_user() == {"state": "failed"}
    assert_cleared(api)


def test_unavailable_or_noninteractive_session_does_not_prompt(monkeypatch):
    native, api = setup_boundary(monkeypatch)
    api.ready = False
    assert native.session_ready() is False
    assert native.authenticate_current_user() == {"state": "unavailable"}
    assert api.prompt_calls == 0
    monkeypatch.setattr(native, "_load_api", lambda: None)
    assert native.available() is False
    assert native.session_ready() is False
    assert native.authenticate_current_user() == {"state": "unavailable"}


@pytest.mark.parametrize("change", ["marshaled", "oversized"])
def test_nonpassword_and_oversized_provider_data_are_rejected(monkeypatch, change):
    native, api = setup_boundary(monkeypatch)
    setattr(api, change, True)
    assert native.authenticate_current_user() == {"state": "failed"}
    assert api.logon_calls == 0
    assert_cleared(api)


def test_native_exception_clears_all_sensitive_buffers(monkeypatch):
    native, api = setup_boundary(monkeypatch)

    def fail(*args):
        raise OSError("details must never escape")

    api.LogonUserW = fail
    assert native.authenticate_current_user() == {"state": "failed"}
    assert_cleared(api)


def test_worker_probe_and_fixed_output_do_not_leak_native_details(monkeypatch, capsys):
    native, api = setup_boundary(monkeypatch)
    worker = importlib.import_module("adix.owner.worker")
    assert worker.main(["--probe"]) == 0
    assert json.loads(capsys.readouterr().out) == {"available": True, "session_ready": True}
    assert api.prompt_calls == 0
    monkeypatch.setattr(native, "authenticate_current_user", lambda: {"state": "cancelled"})
    assert worker.main([]) == 0
    assert json.loads(capsys.readouterr().out) == {"state": "cancelled"}


@pytest.mark.parametrize("station,desktop", [("Other", "Default"), ("WinSta0", "Winlogon")])
def test_noninteractive_station_or_locked_desktop_refuses_prompt(monkeypatch, station, desktop):
    native, api = setup_boundary(monkeypatch)
    api.station_name, api.input_desktop_name = station, desktop
    assert native.session_ready() is False
    assert native.authenticate_current_user() == {"state": "unavailable"}
    assert api.prompt_calls == 0
    assert len(api.desktops_closed) == (2 if station == "WinSta0" else 0)


def test_worker_sanitizes_unexpected_native_results_and_exceptions(monkeypatch, capsys):
    native, api = setup_boundary(monkeypatch)
    worker = importlib.import_module("adix.owner.worker")
    monkeypatch.setattr(native, "authenticate_current_user",
                        lambda: {"state": "unexpected", "private": "never emit"})
    assert worker.main([]) == 0
    assert json.loads(capsys.readouterr().out) == {"state": "failed"}

    def fail():
        raise OSError("never emit")

    monkeypatch.setattr(native, "authenticate_current_user", fail)
    assert worker.main([]) == 0
    captured = capsys.readouterr()
    assert json.loads(captured.out) == {"state": "failed"}
    assert captured.err == ""

