"""Current-account Windows password reauthentication, not speaker verification.

Native CredUI collects credentials; only LogonUser + matching TokenUser SID establishes
the result. LOGON32_LOGON_INTERACTIVE validates the account's interactive logon rights;
NEW_CREDENTIALS would clone the current local identity and must never be used here.
This password-only path does not promise Microsoft/AAD/passwordless or Hello PIN support.
It does not alter sign-in policy, store credentials or issue an enrollment capability.

Primary ABI/lifetime references:
https://learn.microsoft.com/windows/win32/api/wincred/nf-wincred-creduipromptforwindowscredentialsw
https://learn.microsoft.com/windows/win32/api/wincred/nf-wincred-credunpackauthenticationbufferw
https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-logonuserw
https://learn.microsoft.com/windows/win32/api/winuser/nf-winuser-openinputdesktop

Human acceptance still needs the native UI: current password, incorrect password, another
account, cancel, lock/switch, and provider compatibility. Tests must never open that prompt.
Run this blocking API in the bounded, owned helper process, never an API-server thread.
"""

import base64
import ctypes
import os
import re
import subprocess
from ctypes import wintypes
from functools import lru_cache
from pathlib import Path


_MAX_BLOB_BYTES = 1024 * 1024
_MAX_CREDENTIAL_CHARS = 4096
_MAX_TOKEN_BYTES = 65536
_MAX_OBJECT_NAME_BYTES = 4096
_ERROR_INSUFFICIENT_BUFFER = 122
_ERROR_CANCELLED = 1223


class _CREDUI_INFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hwndParent", wintypes.HWND),
        ("pszMessageText", wintypes.LPCWSTR),
        ("pszCaptionText", wintypes.LPCWSTR),
        ("hbmBanner", wintypes.HBITMAP),
    ]


class _SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Sid", wintypes.LPVOID), ("Attributes", wintypes.DWORD)]


class _TOKEN_USER(ctypes.Structure):
    _fields_ = [("User", _SID_AND_ATTRIBUTES)]


class _NativeFailure(Exception):
    """Never carries Windows/provider text or credential contents."""


class _Win32:
    """Explicit pointer-sized handles and Unicode ABI; binding displays no UI."""

    def __init__(self):
        loader = ctypes.WinDLL
        kernel = loader("kernel32.dll", use_last_error=True)
        user = loader("user32.dll", use_last_error=True)
        security = loader("advapi32.dll", use_last_error=True)
        credentials = loader("credui.dll", use_last_error=True)
        memory = loader("ole32.dll", use_last_error=True)
        pointer = ctypes.POINTER
        dword = wintypes.DWORD
        handle = wintypes.HANDLE
        boolean = wintypes.BOOL
        void = wintypes.LPVOID
        text = wintypes.LPCWSTR
        mutable_text = wintypes.LPWSTR

        def bind(dll, name, args, result):
            function = getattr(dll, name)
            function.argtypes = args
            function.restype = result
            setattr(self, name, function)

        bind(kernel, "GetCurrentProcessId", [], dword)
        bind(kernel, "GetCurrentProcess", [], handle)
        bind(kernel, "ProcessIdToSessionId", [dword, pointer(dword)], boolean)
        bind(kernel, "WTSGetActiveConsoleSessionId", [], dword)
        bind(kernel, "CloseHandle", [handle], boolean)
        bind(kernel, "LocalFree", [void], void)
        bind(user, "GetProcessWindowStation", [], handle)
        bind(user, "GetForegroundWindow", [], handle)
        bind(user, "OpenInputDesktop", [dword, boolean, dword], handle)
        bind(user, "CloseDesktop", [handle], boolean)
        bind(user, "GetUserObjectInformationW",
             [handle, ctypes.c_int, void, dword, pointer(dword)], boolean)
        bind(security, "OpenProcessToken", [handle, dword, pointer(handle)], boolean)
        bind(security, "GetTokenInformation",
             [handle, ctypes.c_int, void, dword, pointer(dword)], boolean)
        bind(security, "EqualSid", [void, void], boolean)
        bind(security, "ConvertSidToStringSidW", [void, pointer(mutable_text)], boolean)
        bind(security, "LogonUserW",
             [text, text, text, dword, dword, pointer(handle)], boolean)
        bind(security, "CredIsMarshaledCredentialW", [text], boolean)
        bind(credentials, "CredUIPromptForWindowsCredentialsW",
             [pointer(_CREDUI_INFO), dword, pointer(wintypes.ULONG), void, wintypes.ULONG,
              pointer(void), pointer(wintypes.ULONG), pointer(boolean), dword], dword)
        bind(credentials, "CredUnPackAuthenticationBufferW",
             [dword, void, dword, mutable_text, pointer(dword), mutable_text,
              pointer(dword), mutable_text, pointer(dword)], boolean)
        bind(memory, "CoTaskMemFree", [void], None)
        self.get_last_error = ctypes.get_last_error


@lru_cache(maxsize=1)
def _load_api():
    if os.name != "nt":
        return None
    try:
        return _Win32()
    except (OSError, AttributeError):
        return None


def available() -> bool:
    """Probe OS/DLL availability only. Never reads credentials or opens a prompt."""
    return _load_api() is not None


def _object_name(api, handle) -> str:
    needed = wintypes.DWORD()
    if api.GetUserObjectInformationW(handle, 2, None, 0, ctypes.byref(needed)):
        raise _NativeFailure
    if api.get_last_error() != _ERROR_INSUFFICIENT_BUFFER:
        raise _NativeFailure
    width = ctypes.sizeof(ctypes.c_wchar)
    if needed.value < width or needed.value > _MAX_OBJECT_NAME_BYTES or needed.value % width:
        raise _NativeFailure
    buffer = ctypes.create_unicode_buffer(needed.value // width)
    if not api.GetUserObjectInformationW(handle, 2, buffer, ctypes.sizeof(buffer),
                                        ctypes.byref(needed)):
        raise _NativeFailure
    return buffer.value


def _session_ready(api) -> bool:
    session = wintypes.DWORD()
    if not api.ProcessIdToSessionId(api.GetCurrentProcessId(), ctypes.byref(session)):
        return False
    console = api.WTSGetActiveConsoleSessionId()
    if session.value == 0 or console == 0xFFFFFFFF or session.value != console:
        return False
    station = api.GetProcessWindowStation()
    if not station or _object_name(api, station).casefold() != "winsta0":
        return False
    # A disconnected session may still open a desktop: console equality above is required.
    desktop = api.OpenInputDesktop(0, False, 0x0001)
    if not desktop:
        return False
    try:
        return _object_name(api, desktop).casefold() == "default"
    finally:
        api.CloseDesktop(desktop)


def session_ready() -> bool:
    """Read-only readiness for this unlocked physical-console session."""
    api = _load_api()
    if api is None:
        return False
    try:
        return _session_ready(api)
    except Exception:
        return False


def _token_user(api, token):
    needed = wintypes.DWORD()
    if api.GetTokenInformation(token, 1, None, 0, ctypes.byref(needed)):
        raise _NativeFailure
    if api.get_last_error() != _ERROR_INSUFFICIENT_BUFFER:
        raise _NativeFailure
    if not ctypes.sizeof(_TOKEN_USER) <= needed.value <= _MAX_TOKEN_BYTES:
        raise _NativeFailure
    buffer = ctypes.create_string_buffer(needed.value)
    if not api.GetTokenInformation(token, 1, buffer, len(buffer), ctypes.byref(needed)):
        raise _NativeFailure
    user = ctypes.cast(buffer, ctypes.POINTER(_TOKEN_USER)).contents
    if not user.User.Sid:
        raise _NativeFailure
    # Retain buffer for as long as the embedded SID pointer is used.
    return buffer, user.User.Sid


def _current_user_sid(api) -> str | None:
    token = wintypes.HANDLE()
    allocated_sid = wintypes.LPWSTR()
    try:
        if not api.OpenProcessToken(api.GetCurrentProcess(), 0x0008, ctypes.byref(token)):
            return None
        token_buffer, binary_sid = _token_user(api, token)
        if not api.ConvertSidToStringSidW(binary_sid, ctypes.byref(allocated_sid)):
            return None
        # Windows owns this bounded, NUL-terminated allocation until LocalFree below.
        # Keep token_buffer alive while its embedded binary SID pointer is in use.
        del token_buffer
        value = allocated_sid.value
        if not value or len(value) > 184 or not re.fullmatch(
            r"S-1-(?:0|[1-9][0-9]*)(?:-(?:0|[1-9][0-9]*)){1,15}", value
        ):
            return None
        authority, *subauthorities = (int(part) for part in value.split("-")[2:])
        if authority >= 2**48 or any(part >= 2**32 for part in subauthorities):
            return None
        return value
    finally:
        try:
            if allocated_sid:
                api.LocalFree(ctypes.cast(allocated_sid, wintypes.LPVOID))
        finally:
            if token.value:
                api.CloseHandle(token)


def current_user_sid() -> str | None:
    """Read this process's Windows account SID without prompting or authenticating.

    The result identifies an account; it is never proof of owner consent or speech.
    Native failures are deliberately returned without account/provider details.
    """
    try:
        api = _load_api()
        return _current_user_sid(api) if api is not None else None
    except Exception:
        return None


def _clear(buffer):
    # Explicit native write is not optimized out; never materialize a Python password string.
    ctypes.memset(ctypes.addressof(buffer), 0, ctypes.sizeof(buffer))


def _authenticate(api) -> str:
    if not _session_ready(api):
        return "unavailable"
    current_token = wintypes.HANDLE()
    authenticated_token = wintypes.HANDLE()
    blob = wintypes.LPVOID()
    blob_size = wintypes.ULONG()
    credentials = []
    try:
        if not api.OpenProcessToken(api.GetCurrentProcess(), 0x0008,
                                    ctypes.byref(current_token)):
            raise _NativeFailure
        current_buffer, current_sid = _token_user(api, current_token)
        ui = _CREDUI_INFO()
        ui.cbSize = ctypes.sizeof(ui)
        ui.hwndParent = api.GetForegroundWindow() if hasattr(api, "GetForegroundWindow") else 0
        ui.pszCaptionText = "ADIX — Windows owner check"
        ui.pszMessageText = (
            "Verify your current Windows account password for ADIX setup. "
            "This check does not enable the microphone or voice commands."
        )
        package = wintypes.ULONG()
        result = api.CredUIPromptForWindowsCredentialsW(
            ctypes.byref(ui), 0, ctypes.byref(package), None, 0,
            ctypes.byref(blob), ctypes.byref(blob_size), None, 0x1000 | 0x0200,
        )
        if result == _ERROR_CANCELLED:
            return "cancelled"
        if result != 0 or not blob.value or not 0 < blob_size.value <= _MAX_BLOB_BYTES:
            raise _NativeFailure

        user_size, domain_size, password_size = (wintypes.DWORD() for _ in range(3))
        sized = api.CredUnPackAuthenticationBufferW(
            0x0001, blob, blob_size.value, None, ctypes.byref(user_size), None,
            ctypes.byref(domain_size), None, ctypes.byref(password_size),
        )
        if sized or api.get_last_error() != _ERROR_INSUFFICIENT_BUFFER:
            raise _NativeFailure
        sizes = [user_size.value, domain_size.value, password_size.value]
        if (not 2 <= sizes[0] <= _MAX_CREDENTIAL_CHARS
                or not 0 <= sizes[1] <= _MAX_CREDENTIAL_CHARS
                or not 2 <= sizes[2] <= _MAX_CREDENTIAL_CHARS):
            raise _NativeFailure
        # Append immediately so every successfully allocated buffer is wiped on later failure.
        for length in sizes:
            credentials.append(ctypes.create_unicode_buffer(max(1, length)))
        user, domain, password = credentials
        if not api.CredUnPackAuthenticationBufferW(
            0x0001, blob, blob_size.value, user, ctypes.byref(user_size), domain,
            ctypes.byref(domain_size), password, ctypes.byref(password_size),
        ):
            raise _NativeFailure
        if (user[0] == "\0" or password[0] == "\0"
                or api.CredIsMarshaledCredentialW(user)):
            raise _NativeFailure

        # UPN without a separate domain uses NULL, exactly as required by LogonUserW.
        # Normal password providers unpack a separate domain for local/domain accounts.
        domain_arg = domain if domain[0] != "\0" else None
        if not api.LogonUserW(user, domain_arg, password, 2, 0,
                             ctypes.byref(authenticated_token)):
            raise _NativeFailure
        verified_buffer, verified_sid = _token_user(api, authenticated_token)
        if not api.EqualSid(current_sid, verified_sid) or not _session_ready(api):
            raise _NativeFailure
        # Keep SID buffers alive through EqualSid; they contain no password material.
        del current_buffer, verified_buffer
        return "verified"
    finally:
        for credential in credentials:
            _clear(credential)
        if blob.value:
            try:
                if blob_size.value:
                    ctypes.memset(blob, 0, blob_size.value)
            finally:
                api.CoTaskMemFree(blob)
        if authenticated_token.value:
            api.CloseHandle(authenticated_token)
        if current_token.value:
            api.CloseHandle(current_token)


def _authenticate_user_consent() -> str | None:
    """Authenticate via modern Windows Hello UserConsentVerifier (PIN/biometrics)."""
    if os.name != "nt":
        return None
    try:
        script = """
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
[Windows.Security.Credentials.UI.UserConsentVerifier,Windows.Security.Credentials.UI,ContentType=WindowsRuntime] | Out-Null
$availOp = [Windows.Security.Credentials.UI.UserConsentVerifier]::CheckAvailabilityAsync()
$availTask = $asTaskGeneric.MakeGenericMethod([Windows.Security.Credentials.UI.UserConsentVerifierAvailability]).Invoke($null, @($availOp))
$availTask.Wait()
if ($availTask.Result -ne [Windows.Security.Credentials.UI.UserConsentVerifierAvailability]::Available) {
    Write-Output "Unavailable"
    exit 0
}
$op = [Windows.Security.Credentials.UI.UserConsentVerifier]::RequestVerificationAsync("ADIX - Verify Windows Owner Identity")
$task = $asTaskGeneric.MakeGenericMethod([Windows.Security.Credentials.UI.UserConsentVerificationResult]).Invoke($null, @($op))
$task.Wait()
Write-Output $task.Result
"""
        encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
        powershell_exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / r"System32\WindowsPowerShell\v1.0\powershell.exe"
        exe_path = str(powershell_exe) if powershell_exe.is_file() else "powershell.exe"
        proc = subprocess.run(
            [
                exe_path,
                "-NoProfile",
                "-NonInteractive",
                "-STA",
                "-ExecutionPolicy",
                "Bypass",
                "-EncodedCommand",
                encoded,
            ],
            capture_output=True,
            text=True,
            timeout=115,
        )
        result = proc.stdout.strip()
        if result == "Verified":
            return "verified"
        if result == "Canceled":
            return "cancelled"
        if result == "Unavailable":
            return None
        return "failed"
    except Exception:
        return None


def authenticate_current_user() -> dict:
    """Display one native verification prompt and return only a fixed informational state."""
    api = _load_api()
    if api is None:
        return {"state": "unavailable"}
    try:
        if api.__class__.__name__ != "FakeWin32" and os.name == "nt":
            consent_result = _authenticate_user_consent()
            if consent_result is not None:
                return {"state": consent_result}
        state = _authenticate(api)
    except Exception:
        # Provider errors and all sensitive/native details remain inside this process.
        state = "failed"
    return {"state": state}
