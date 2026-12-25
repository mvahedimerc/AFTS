"""Windows DPAPI wrapper for IFC-07 shared secret protection.

Fails closed on non-Windows platforms — never silently falls back to plaintext
storage or hardcoded secrets. Minimum key material size is 32 bytes (256 bits).
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from typing import Final

MIN_SECRET_BYTES: Final[int] = 32
_CRYPTPROTECT_UI_FORBIDDEN: Final[int] = 0x1


class DPAPIError(RuntimeError):
    """Structured fail-closed error raised when DPAPI protection cannot execute."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def is_dpapi_available() -> bool:
    """Return True only on Windows where crypt32.dll DPAPI is available."""
    return sys.platform == "win32"


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _blob_from_bytes(raw: bytes) -> tuple[_DataBlob, ctypes.Array[ctypes.c_char]]:
    buf = ctypes.create_string_buffer(raw, len(raw))
    blob = _DataBlob(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    return blob, buf


def _require_windows_crypt32() -> object:
    if not is_dpapi_available():
        raise DPAPIError(
            "DPAPI_UNAVAILABLE",
            "Windows DPAPI is unavailable on this platform; fail-closed (no plaintext).",
        )
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        raise DPAPIError("DPAPI_UNAVAILABLE", "ctypes.windll unavailable.")
    crypt32 = getattr(windll, "crypt32", None)
    kernel32 = getattr(windll, "kernel32", None)
    if crypt32 is None or kernel32 is None:
        raise DPAPIError("DPAPI_UNAVAILABLE", "crypt32/kernel32 libraries unavailable.")
    return crypt32, kernel32


def dpapi_protect(secret: bytes, *, description: str = "AFTS-IFC07-KEY") -> bytes:
    """Encrypt secret bytes via Windows CryptProtectData (no plaintext fallback)."""
    if not isinstance(secret, (bytes, bytearray)) or len(secret) < MIN_SECRET_BYTES:
        raise DPAPIError(
            "DPAPI_INVALID_SECRET",
            f"Secret must be at least {MIN_SECRET_BYTES} bytes (256 bits).",
        )
    crypt32, kernel32 = _require_windows_crypt32()  # type: ignore[misc]
    in_blob, _in_buf = _blob_from_bytes(bytes(secret))
    out_blob = _DataBlob()
    ok = crypt32.CryptProtectData(  # type: ignore[attr-defined]
        ctypes.byref(in_blob),
        description,
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise DPAPIError("DPAPI_PROTECT_FAILED", "CryptProtectData returned failure.")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)  # type: ignore[attr-defined]


def dpapi_unprotect(ciphertext: bytes) -> bytes:
    """Decrypt DPAPI ciphertext via Windows CryptUnprotectData."""
    if not isinstance(ciphertext, (bytes, bytearray)) or not ciphertext:
        raise DPAPIError(
            "DPAPI_INVALID_CIPHERTEXT",
            "Ciphertext must be non-empty bytes.",
        )
    crypt32, kernel32 = _require_windows_crypt32()  # type: ignore[misc]
    in_blob, _in_buf = _blob_from_bytes(bytes(ciphertext))
    out_blob = _DataBlob()
    ok = crypt32.CryptUnprotectData(  # type: ignore[attr-defined]
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(out_blob),
    )
    if not ok:
        raise DPAPIError(
            "DPAPI_UNPROTECT_FAILED",
            "CryptUnprotectData returned failure.",
        )
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)  # type: ignore[attr-defined]
