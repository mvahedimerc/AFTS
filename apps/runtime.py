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
- When ``db_engine`` is provided (and no explicit ``profile_store`` is injected),
  ``infrastructure.persistence.broker_profile_store.SQLAlchemyBrokerProfileStore``
  is wired lazily inside ``build_read_only_mt5_runtime`` so read-only profile
  snapshots persist append-only with redacted identifiers while keeping
  ``apps.runtime`` importable in stdlib-only environments.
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
    safety_invariants_dict,
)
from infrastructure.mt5.adapter import MT5ReadOnlyAdapter

from apps.application.read_only_mt5_service import (
    ReadOnlyMT5ApplicationService,
    build_unconfigured_read_only_service,
)
from apps.application.read_only_qualification_service import (
    ReadOnlyQualificationService,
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

            if (
                self._startup_state == ReadinessState.READ_ONLY_CONNECTED
                and self._service.has_profile_store
            ):
                try:
                    cap_code, cap_body = self._service.capture_and_persist_profile(
                        force=False
                    )
                    if cap_code != 200:
                        err_info = cap_body.get("error")
                        err_code = (
                            str(err_info.get("code", "UNKNOWN"))
                            if isinstance(err_info, dict)
                            else "UNKNOWN"
                        )
                        logger.warning(
                            "Startup broker profile capture did not persist: %s",
                            err_code,
                        )
                except Exception as exc:
                    logger.warning(
                        "Startup broker profile capture raised %s",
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
    db_engine: Any | None = None,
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

    raw_binding_key = getattr(settings, "afts_profile_binding_key", None)
    binding_secret: bytes | None = None
    if raw_binding_key is not None:
        secret_text = (
            raw_binding_key.get_secret_value().strip()
            if hasattr(raw_binding_key, "get_secret_value")
            else str(raw_binding_key).strip()
        )
        if secret_text:
            binding_secret = secret_text.encode("utf-8")
    capture_cooldown = int(getattr(settings, "afts_profile_capture_cooldown_seconds", 300))

    resolved_store = profile_store
    if resolved_store is None and db_engine is not None:
        from database.session import build_session_factory
        from infrastructure.persistence.broker_profile_store import (
            SQLAlchemyBrokerProfileStore,
        )

        resolved_store = SQLAlchemyBrokerProfileStore(
            session_factory=build_session_factory(db_engine),
            expected_broker_id=broker_id,
            expected_broker_server=broker_server,
            expected_account_id=optional_login,
            expected_terminal_id=optional_terminal_id,
            binding_secret=binding_secret,
            allow_simulated=False,
            record_audit_event=True,
        )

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
        profile_store=resolved_store,
        expected_broker_id=broker_id,
        expected_broker_server=broker_server,
        expected_account_id=optional_login,
        expected_terminal_id=optional_terminal_id,
        profile_max_age_seconds=settings.afts_profile_max_age_seconds,
        capture_cooldown_seconds=capture_cooldown,
    )
    return ReadOnlyMT5Runtime(
        service=service,
        adapter=adapter,
        enabled=True,
        startup_state=ReadinessState.NOT_CONFIGURED,
        startup_reason="MT5 read-only adapter wired; awaiting initial probe.",
    )


def build_system_status_payload(
    *,
    env: str,
    execution_mode: str,
    mt5_service: ReadOnlyMT5ApplicationService,
    qualification_service: ReadOnlyQualificationService,
    mt5_runtime: ReadOnlyMT5Runtime | None,
    db_ok: bool,
    db_detail: str,
    policy_ready: bool,
    policy_state: str,
    timestamp_utc: str,
    correlation_id: str,
) -> dict[str, Any]:
    """Compose truthful Phase 2 global status without conflating subsystems.

    Database readiness, policy readiness, MT5 read-only connectivity, broker
    profile storage, qualification report availability, and trading/execution
    permissions are reported independently. ``READ_ONLY_CONNECTED`` NEVER
    implies trading readiness.
    """
    mt5_code, mt5_status = mt5_service.get_status()
    mt5_readiness_state = str(
        mt5_status.get("readiness_state", ReadinessState.NOT_CONFIGURED.value)
    )
    mt5_source_status = str(mt5_status.get("source_status", "NOT_AVAILABLE"))
    mt5_adapter_configured = bool(mt5_status.get("adapter_configured", False))
    mt5_connected = (
        mt5_code == 200
        and mt5_readiness_state == ReadinessState.READ_ONLY_CONNECTED.value
    )
    if mt5_connected:
        mt5_integration = "READ_ONLY_CONNECTED"
    elif mt5_adapter_configured:
        mt5_integration = mt5_readiness_state
    else:
        mt5_integration = "NOT_CONFIGURED"

    qual_summary = qualification_service.get_status_summary()

    return {
        "api_health": "ok",
        "phase": "PHASE_2_READ_ONLY",
        "runtime_identity": "afts-api-phase2-readonly",
        "env": env,
        "execution_mode": execution_mode,
        "order_submission": "DISABLED",
        "trading_enabled": False,
        "live_mode_allowed": False,
        **safety_invariants_dict(),
        "mt5_integration": mt5_integration,
        "mt5_adapter_configured": mt5_adapter_configured,
        "mt5_runtime_enabled": bool(mt5_runtime.enabled) if mt5_runtime is not None else False,
        "mt5_connected": mt5_connected,
        "mt5_readiness_state": mt5_readiness_state,
        "mt5_source_status": mt5_source_status,
        "mt5_real_runtime_verified": bool(
            mt5_status.get("mt5_real_runtime_verified", False)
        ),
        "mt5_trading_ready": False,
        "broker_id": mt5_status.get("broker_id"),
        "expected_broker_server": mt5_status.get("expected_broker_server"),
        "broker_profile": {
            "configured": bool(mt5_status.get("broker_profile_configured", False)),
            "storage_mode": str(mt5_status.get("profile_storage_mode", "NOT_CONFIGURED")),
            "state": str(mt5_status.get("profile_state", "NOT_CONFIGURED")),
            "last_captured_at_utc": mt5_status.get("last_profile_captured_at_utc"),
            "last_digest": mt5_status.get("last_profile_digest"),
            "last_source_status": mt5_status.get("last_profile_source_status"),
            "last_symbol_count": mt5_status.get("last_profile_symbol_count"),
        },
        "qualification": qual_summary,
        "database_ready": db_ok,
        "database": db_detail,
        "policy_ready": policy_ready,
        "policy_state": policy_state,
        "ready": db_ok and policy_ready,
        "timestamp_utc": timestamp_utc,
        "correlation_id": correlation_id,
    }
