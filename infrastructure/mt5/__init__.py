"""Phase 2 strict READ-ONLY MT5 discovery and adapter infrastructure."""

from __future__ import annotations

from infrastructure.mt5.adapter import (
    ALLOWED_MT5_READ_OPERATIONS,
    MT5ReadOnlyAdapter,
)
from infrastructure.mt5.discovery import (
    RuntimeDiscoveryReport,
    discover_mt5_runtime,
)

__all__ = [
    "ALLOWED_MT5_READ_OPERATIONS",
    "MT5ReadOnlyAdapter",
    "RuntimeDiscoveryReport",
    "discover_mt5_runtime",
]
