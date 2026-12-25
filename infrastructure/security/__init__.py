"""AFTS infrastructure security adapters (DPAPI key protection)."""

from __future__ import annotations

from infrastructure.security.dpapi import (
    DPAPIError,
    dpapi_protect,
    dpapi_unprotect,
    is_dpapi_available,
)

__all__ = [
    "DPAPIError",
    "dpapi_protect",
    "dpapi_unprotect",
    "is_dpapi_available",
]
