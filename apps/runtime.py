"""Phase 2 explicit read-only MT5 runtime composition root.

Lives under ``apps.runtime`` (outside ``apps.api`` and ``apps.application``) so
unidirectional ADR-0009 layering remains intact:
- ``apps.api.main`` delegates composition to ``apps.runtime`` without importing
  ``infrastructure`` or ``MetaTrader5``.
- ``apps.application`` continues to depend exclusively on ports/models.
- ``infrastructure.mt5.adapter.MT5ReadOnlyAdapter`` is wired explicitly ONLY when
  ``AFTS_EXECUTION_MODE=READ_ONLY`` and broker/server/terminal-path bindings are
  all explicitly configured (never ``NOT_CONFIGURED``).
- Account login remains strictly optional and is never required, logged, or
  emitted to validate broker binding.
- No durable ``BrokerProfileStorePort`` implementation exists yet in Phase 2, so
  ``profile_store`` stays ``None`` unless explicitly injected (reported honestly
  as ``NOT_CONFIGURED``).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING, Any

from core.broker.models import (
    UNKNOWN_SENTINEL,
    BrokerProfileStorePort,
    ReadinessState,
)
from infrastructure.mt5.adapter import MT5ReadOnlyAdapter

from apps.application.read_only_mt5_service import (
    ReadOnlyMT5ApplicationService,
    build_unconfigured_read_only_service,
)

if TYPE_CHECKING:
    from core.config.settings import Settings

logger = logging.getLogger("afts.runtime")

_NOT_CONFIGURED_SENTINEL = "NOT_CONFIGURED"


def _clean_optional(value: str | None) -> str | None:
    """Normalize optional binding strings; treat blank or NOT_CONFIGURED as None."""
    if value is None:
        return None
    stripped = value.strip()
    if not stripped or stripped.upper() == _NOT_CONFIGURED_SENTINEL:
        return None
    return stripped


class ReadOnlyMT5Runtime:
    """Owns the single-worker lifecycle of an optional MT5ReadOnlyAdapter."""

    def __init__(
        self,
        *,
        service: ReadOnlyMT5ApplicationService,
        adapter: MT5ReadOnlyAdapter | None,
        enabled: bool,
        startup_state: ReadinessState,
        startup_reason: str | None = None,
    ) -> None:
        self._service = service
        self._adapter = adapter
        self._enabled = enabled
        self._startup_state = startup_state
        self._startup_reason = startup_reason
        self._started = False
        self._lock = threading.RLock()

    @property
    def service(self) -> ReadOnlyMT5ApplicationService:
        return self._service

    @property
    def adapter(self) -> MT5ReadOnlyAdapter | None:
        return self._adapter

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def startup_state(self) -> ReadinessState:
        with self._lock:
            return self._startup_state

    @property
    def startup_reason(self) -> str | None:
        with self._lock:
            return self._startup_reason

    def startup(self) -> ReadinessState:
        """Probe initial MT5 read-only readiness safely without crashing the API."""
        with self._lock:
            if not self._enabled or self._adapter is None:
                return self._startup_state
            if self._started:
                return self._startup_state
            self._started = True
            try:
                state = self._adapter.get_readiness_state()
                self._startup_state = state
                self._startup_reason = (
                    None
                    if state == ReadinessState.READ_ONLY_CONNECTED
                    else f"Initial MT5 read-only probe returned {state.value}."
                )
            except Exception as exc:
                self._startup_state = ReadinessState.ERROR
                self._startup_reason = (
                    f"Initial MT5 read-only probe failed ({type(exc).__name__})."
                )
                logger.warning(
                    "MT5 read-only startup probe failed: %s",
                    type(exc).__name__,
                )
            return self._startup_state

    def shutdown(self) -> None:
        """Gracefully and idempotently release the MT5 read-only adapter."""
        with self._lock:
            self._started = False
            if self._adapter is None:
                return
            try:
                self._adapter.shutdown()
            except Exception as exc:
                logger.warning(
                    "MT5 read-only adapter shutdown raised %s",
                    type(exc).__name__,
                )


def build_read_only_mt5_runtime(
    settings: Settings,
    *,
    mt5_client: Any | None = None,
    profile_store: BrokerProfileStorePort | None = None,
    clock: Callable[[], datetime] | None = None,
) -> ReadOnlyMT5Runtime:
    """Explicitly compose the Phase 2 read-only MT5 service from Settings.

    Fails closed (returns unconfigured NOT_CONFIGURED service) unless:
    - ``settings.afts_execution_mode == "READ_ONLY"``
    - ``afts_broker_id``, ``afts_broker_server``, and ``afts_mt5_terminal_path``
      are all explicitly set and not equal to ``NOT_CONFIGURED``.

    Never requires ``afts_account_login`` for broker binding. Never activates
    any trading or order-execution capability. Does NOT initialize MetaTrader5
    at construction time; initialization occurs on ``startup()`` (or lazily on
    the first read-only request).
    """
    if settings.afts_trading_enabled:
        raise ValueError("SAFETY_VIOLATION: AFTS_TRADING_ENABLED must remain false.")
    if settings.afts_allow_live_mode:
        raise ValueError("SAFETY_VIOLATION: AFTS_ALLOW_LIVE_MODE must remain false.")
    if settings.afts_risk_authority_workers != 1:
        raise ValueError(
            "SINGLE_WORKER_VIOLATION: AFTS_RISK_AUTHORITY_WORKERS must equal 1."
        )

    if settings.afts_execution_mode != "READ_ONLY":
        return ReadOnlyMT5Runtime(
            service=build_unconfigured_read_only_service(),
            adapter=None,
            enabled=False,
            startup_state=ReadinessState.NOT_CONFIGURED,
            startup_reason="AFTS_EXECUTION_MODE is DISABLED; MT5 adapter not wired.",
        )

    broker_id = _clean_optional(settings.afts_broker_id)
    broker_server = _clean_optional(settings.afts_broker_server)
    terminal_path = _clean_optional(settings.afts_mt5_terminal_path)

    missing: list[str] = []
    if broker_id is None:
        missing.append("AFTS_BROKER_ID")
    if broker_server is None:
        missing.append("AFTS_BROKER_SERVER")
    if terminal_path is None:
        missing.append("AFTS_MT5_TERMINAL_PATH")

    if missing:
        reason = (
            "MT5 read-only adapter not wired; missing required binding(s): "
            + ", ".join(missing)
        )
        return ReadOnlyMT5Runtime(
            service=build_unconfigured_read_only_service(),
            adapter=None,
            enabled=False,
            startup_state=ReadinessState.NOT_CONFIGURED,
            startup_reason=reason,
        )

    # Account login is strictly optional for broker binding.
    optional_login = _clean_optional(settings.afts_account_login)
    optional_terminal_id = _clean_optional(settings.afts_terminal_id)

    assert broker_id is not None and broker_server is not None and terminal_path is not None

    adapter = MT5ReadOnlyAdapter(
        source_id="mt5-readonly",
        terminal_id=optional_terminal_id or UNKNOWN_SENTINEL,
        broker_id=broker_id,
        terminal_path=terminal_path,
        expected_account_login=optional_login,
        expected_broker_server=broker_server,
        quote_max_age_seconds=settings.afts_quote_max_age_seconds,
        mt5_client=mt5_client,
        clock=clock,
    )
    service = ReadOnlyMT5ApplicationService(
        port=adapter,
        profile_store=profile_store,
        expected_broker_id=broker_id,
        expected_broker_server=broker_server,
        expected_account_id=optional_login,
        expected_terminal_id=optional_terminal_id,
        profile_max_age_seconds=settings.afts_profile_max_age_seconds,
    )
    return ReadOnlyMT5Runtime(
        service=service,
        adapter=adapter,
        enabled=True,
        startup_state=ReadinessState.NOT_CONFIGURED,
        startup_reason="MT5 read-only adapter wired; awaiting initial probe.",
    )
