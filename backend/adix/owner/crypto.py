"""OS-protected data encryption using Windows DPAPI (Data Protection API)."""

import ctypes
import os
from ctypes import wintypes

MAX_DATA_SIZE = 10 * 1024 * 1024  # 10 MB limit for profile payloads
CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


def _blob(data: bytes | None) -> _DATA_BLOB | None:
    if data is None:
        return None
    buffer = ctypes.create_string_buffer(data)
    return _DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))


def protect(data: bytes, *, entropy: bytes | None = None, description: str = "ADIX Profile") -> bytes:
    """Encrypt byte data using Windows DPAPI bound to the current Windows user."""
    if not isinstance(data, (bytes, bytearray)) or not 1 <= len(data) <= MAX_DATA_SIZE:
        raise ValueError("Data must be non-empty and bounded to 10MB.")

    if os.name != "nt":
        raise NotImplementedError("Windows DPAPI is only supported on Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    blob_in = _blob(bytes(data))
    blob_entropy = _blob(entropy) if entropy is not None else None
    blob_out = _DATA_BLOB()

    entropy_ptr = ctypes.byref(blob_entropy) if blob_entropy is not None else None

    result = crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        ctypes.c_wchar_p(description),
        entropy_ptr,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not result:
        error = kernel32.GetLastError()
        raise ValueError(f"DPAPI encryption failed (error {error}).")

    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def unprotect(ciphertext: bytes, *, entropy: bytes | None = None) -> bytes:
    """Decrypt DPAPI ciphertext bound to the current Windows user."""
    if not isinstance(ciphertext, (bytes, bytearray)) or not 1 <= len(ciphertext) <= (MAX_DATA_SIZE + 4096):
        raise ValueError("Ciphertext must be non-empty and bounded.")

    if os.name != "nt":
        raise NotImplementedError("Windows DPAPI is only supported on Windows.")

    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32

    blob_in = _blob(bytes(ciphertext))
    blob_entropy = _blob(entropy) if entropy is not None else None
    blob_out = _DATA_BLOB()

    entropy_ptr = ctypes.byref(blob_entropy) if blob_entropy is not None else None

    result = crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        entropy_ptr,
        None,
        None,
        CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not result:
        error = kernel32.GetLastError()
        raise ValueError(f"DPAPI decryption failed; profile ciphertext is invalid or tampered (error {error}).")

    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)
