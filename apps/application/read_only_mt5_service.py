"""Phase 2 strict READ-ONLY MT5 application service.

Depends ONLY on stdlib and core.broker ports/models. Never imports database,
infrastructure, fastapi, sqlalchemy, or MetaTrader5. Enforces fail-closed
ReadinessState transitions, binding checks, and safety invariants on every call.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any, Final

from core.broker.models import (
    DEFAULT_PROFILE_MAX_AGE_SECONDS,
    BrokerCapabilityProfile,
    BrokerProfileStorePort,
    DataSourceStatus,
    FreshnessStatus,
    MT5ReadOnlyError,
    MT5ReadOnlyPort,
    ReadinessState,
    safety_invariants_dict,
    validate_profile_binding,
)


def _utc_now() -> datetime:
    return datetime.now(tz=UTC)


_REDACTED_PROFILE_DIGEST_SCOPE: Final[str] = "REDACTED_CANONICAL_JSON_SHA256"


def _mask_identifier(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.startswith("***") or cleaned in {"UNKNOWN", "NOT_CONFIGURED"}:
        return cleaned
    if len(cleaned) <= 3:
        return "***"
    return f"***{cleaned[-3:]}"


def _redact_envelope_dict(env_dict: dict[str, Any]) -> dict[str, Any]:
    redacted = dict(env_dict)
    raw_account = redacted.get("account_id")
    if isinstance(raw_account, str):
        masked = _mask_identifier(raw_account)
        redacted["account_id"] = masked if masked is not None else "UNKNOWN"
    return redacted


def _build_redacted_profile_payload(profile: BrokerCapabilityProfile) -> dict[str, Any]:
    """Serialize a redacted profile whose content_sha256 matches the returned payload.

    Internal checks (``profile.is_complete()``, ``profile.is_fresh()``,
    ``validate_profile_binding()``, ``compare_broker_profiles()``, and internal
    ``profile.content_sha256()``) continue to operate on the unredacted
    ``BrokerCapabilityProfile``.

    For externally observable API responses, ``account_id`` is replaced with its
    masked representation BEFORE canonical JSON serialization and SHA-256
    hashing. Consequently:
    - The returned ``content_sha256`` never commits to the raw account login,
      preventing brute-force recovery or unkeyed cross-profile correlation.
    - Recomputing SHA-256 over the exact returned ``profile`` JSON (omitting
      ``content_sha256``, using ``sort_keys=True, separators=(",", ":"),
      ensure_ascii=False``, UTF-8) reproduces ``content_sha256`` deterministically.
    """
    payload = profile.to_dict(include_digest=False)
    raw_account = payload.get("account_id")
    if isinstance(raw_account, str):
        masked_acct = _mask_identifier(raw_account)
        payload["account_id"] = masked_acct if masked_acct is not None else "UNKNOWN"
    canonical_json = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    payload["content_sha256"] = hashlib.sha256(
        canonical_json.encode("utf-8")
    ).hexdigest()
    return payload


def _redact_error(code: str, message: str, *, state: ReadinessState) -> dict[str, Any]:
    return {
        "ok": False,
        "readiness_state": state.value,
        "error": {
            "code": code,
            "message": message,
        },
        **safety_invariants_dict(),
    }


def _validate_symbol_arg(symbol: str) -> str:
    cleaned = symbol.strip()
    if not cleaned or len(cleaned) > 32:
        raise MT5ReadOnlyError(
            "INVALID_SYMBOL",
            "Symbol must be 1..32 non-whitespace characters.",
            state=ReadinessState.ERROR,
        )
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-#")
    if any(ch not in allowed for ch in cleaned):
        raise MT5ReadOnlyError(
            "INVALID_SYMBOL",
            "Symbol contains disallowed characters.",
            state=ReadinessState.ERROR,
        )
    return cleaned


class ReadOnlyMT5ApplicationService:
    """Orchestrates strict READ-ONLY MT5 queries and P1.5 profile retrieval."""

    def __init__(
        self,
        *,
        port: MT5ReadOnlyPort | None = None,
        profile_store: BrokerProfileStorePort | None = None,
        expected_broker_id: str | None = None,
        expected_broker_server: str | None = None,
        expected_account_id: str | None = None,
        expected_account_currency: str | None = None,
        expected_terminal_id: str | None = None,
        policy_compromised: bool = False,
        storage_unavailable: bool = False,
        profile_max_age_seconds: int = DEFAULT_PROFILE_MAX_AGE_SECONDS,
    ) -> None:
        self._port = port
        self._profile_store = profile_store
        self._expected_broker_id = expected_broker_id
        self._expected_broker_server = expected_broker_server
        self._expected_account_id = expected_account_id
        self._expected_account_currency = expected_account_currency
        self._expected_terminal_id = expected_terminal_id
        self._policy_compromised = policy_compromised
        self._storage_unavailable = storage_unavailable
        self._profile_max_age_seconds = profile_max_age_seconds

    def _effective_state(self) -> tuple[ReadinessState, DataSourceStatus, str | None]:
        if self._policy_compromised:
            return (
                ReadinessState.POLICY_COMPROMISED,
                DataSourceStatus.NOT_AVAILABLE,
                "Policy integrity guard reported compromise; fail-closed.",
            )
        if self._storage_unavailable:
            return (
                ReadinessState.STORAGE_UNAVAILABLE,
                DataSourceStatus.NOT_AVAILABLE,
                "Required read-only metadata storage is unavailable.",
            )
        if self._port is None:
            return (
                ReadinessState.NOT_CONFIGURED,
                DataSourceStatus.NOT_AVAILABLE,
                "MT5 read-only adapter is not configured in this runtime.",
            )
        try:
            state = self._port.get_readiness_state()
            source_status = self._port.get_source_status()
        except MT5ReadOnlyError as exc:
            return exc.state, DataSourceStatus.NOT_AVAILABLE, exc.message
        except Exception as exc:
            return (
                ReadinessState.ERROR,
                DataSourceStatus.NOT_AVAILABLE,
                f"Adapter status probe failed ({type(exc).__name__}).",
            )
        return state, source_status, None

    def _require_port(self) -> MT5ReadOnlyPort:
        state, _, reason = self._effective_state()
        if state in {
            ReadinessState.POLICY_COMPROMISED,
            ReadinessState.STORAGE_UNAVAILABLE,
            ReadinessState.NOT_CONFIGURED,
            ReadinessState.TERMINAL_NOT_FOUND,
            ReadinessState.TERMINAL_DISCONNECTED,
            ReadinessState.ACCOUNT_UNAVAILABLE,
            ReadinessState.ERROR,
        }:
            raise MT5ReadOnlyError(
                state.value,
                reason or f"Read-only MT5 service unavailable ({state.value}).",
                state=state,
            )
        if self._port is None:
            raise MT5ReadOnlyError(
                ReadinessState.NOT_CONFIGURED.value,
                "MT5 read-only adapter is not configured.",
                state=ReadinessState.NOT_CONFIGURED,
            )
        return self._port

    def _verify_account_binding(self, account_id: str, server: str) -> None:
        if (
            self._expected_account_id is not None
            and account_id != self._expected_account_id
        ) or (
            self._expected_broker_server is not None
            and server != self._expected_broker_server
        ):
            raise MT5ReadOnlyError(
                "IDENTITY_MISMATCH",
                "Observed account or broker server does not match bound identity.",
                state=ReadinessState.ERROR,
            )

    def get_status(self) -> tuple[int, dict[str, Any]]:
        state, source_status, reason = self._effective_state()
        if state == ReadinessState.READ_ONLY_CONNECTED and self._profile_store is not None:
            try:
                latest = self._profile_store.load_latest()
            except Exception:
                state = ReadinessState.STORAGE_UNAVAILABLE
                reason = "Broker profile store read failed."
            else:
                if latest is not None and not latest.is_complete():
                    state = ReadinessState.BROKER_PROFILE_INCOMPLETE
                    reason = "Broker capability profile is missing essential fields."
                elif latest is not None and not latest.is_fresh(
                    _utc_now(), max_age_seconds=self._profile_max_age_seconds
                ):
                    state = ReadinessState.DATA_STALE
                    reason = "Broker capability profile exceeds freshness window."

        http_status = 200 if state == ReadinessState.READ_ONLY_CONNECTED else 503
        return http_status, {
            "ok": state == ReadinessState.READ_ONLY_CONNECTED,
            "mode": "READ_ONLY",
            "readiness_state": state.value,
            "source_status": source_status.value,
            "detail": reason,
            "mt5_real_runtime_verified": False,
            "adapter_configured": self._port is not None,
            "broker_id": self._expected_broker_id,
            "expected_broker_server": self._expected_broker_server,
            "terminal_id": self._expected_terminal_id,
            "broker_profile_configured": self._profile_store is not None,
            "profile_storage_mode": (
                "CONFIGURED" if self._profile_store is not None else "NOT_CONFIGURED"
            ),
            **safety_invariants_dict(),
        }

    def get_terminal_info(self) -> tuple[int, dict[str, Any]]:
        try:
            port = self._require_port()
            dto = port.read_terminal_info()
            terminal_payload = dto.to_dict()
            terminal_payload["envelope"] = _redact_envelope_dict(
                terminal_payload["envelope"]
            )
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "data": terminal_payload,
                **safety_invariants_dict(),
            }
        except MT5ReadOnlyError as exc:
            return 503, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "TERMINAL_READ_FAILED",
                f"Terminal query failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )

    def get_account_info(self) -> tuple[int, dict[str, Any]]:
        try:
            port = self._require_port()
            dto = port.read_account_info()
            self._verify_account_binding(
                dto.envelope.account_id, dto.envelope.broker_server
            )
            account_payload = dto.to_dict()
            masked_login = _mask_identifier(dto.login)
            account_payload["login"] = masked_login
            account_payload["login_redacted"] = masked_login
            account_payload["envelope"] = _redact_envelope_dict(
                account_payload["envelope"]
            )
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "data": account_payload,
                **safety_invariants_dict(),
            }
        except MT5ReadOnlyError as exc:
            return 503, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "ACCOUNT_READ_FAILED",
                f"Account query failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )

    def get_symbols(self) -> tuple[int, dict[str, Any]]:
        try:
            port = self._require_port()
            symbols = port.read_symbols()
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "source_status": port.get_source_status().value,
                "count": len(symbols),
                "symbols": [s.to_dict() for s in symbols],
                **safety_invariants_dict(),
            }
        except MT5ReadOnlyError as exc:
            return 503, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "SYMBOLS_READ_FAILED",
                f"Symbols query failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )

    def get_symbol_info(self, symbol: str) -> tuple[int, dict[str, Any]]:
        try:
            clean_symbol = _validate_symbol_arg(symbol)
            port = self._require_port()
            envelope, spec = port.read_symbol_info(clean_symbol)
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "envelope": _redact_envelope_dict(envelope.to_dict()),
                "symbol": spec.to_dict(),
                "missing_essential_fields": list(spec.missing_essential_fields()),
                **safety_invariants_dict(),
            }
        except MT5ReadOnlyError as exc:
            code_status = 400 if exc.code == "INVALID_SYMBOL" else 503
            return code_status, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "SYMBOL_READ_FAILED",
                f"Symbol info query failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )

    def get_quote(self, symbol: str) -> tuple[int, dict[str, Any]]:
        try:
            clean_symbol = _validate_symbol_arg(symbol)
            port = self._require_port()
            tick = port.read_tick(clean_symbol)
            if tick.envelope.freshness == FreshnessStatus.STALE:
                stale_payload = tick.to_dict()
                stale_payload["envelope"] = _redact_envelope_dict(
                    stale_payload["envelope"]
                )
                return 503, {
                    "ok": False,
                    "readiness_state": ReadinessState.DATA_STALE.value,
                    "error": {
                        "code": "DATA_STALE",
                        "message": "Quote exceeds freshness threshold.",
                    },
                    "data": stale_payload,
                    **safety_invariants_dict(),
                }
            if tick.envelope.freshness == FreshnessStatus.INVALID:
                return 503, _redact_error(
                    "INVALID_QUOTE_TIMESTAMP",
                    "Quote timestamp is invalid or outside allowed clock skew.",
                    state=ReadinessState.ERROR,
                )
            tick_payload = tick.to_dict()
            tick_payload["envelope"] = _redact_envelope_dict(tick_payload["envelope"])
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "data": tick_payload,
                **safety_invariants_dict(),
            }
        except MT5ReadOnlyError as exc:
            code_status = 400 if exc.code == "INVALID_SYMBOL" else 503
            return code_status, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "QUOTE_READ_FAILED",
                f"Quote query failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )

    def get_positions(self) -> tuple[int, dict[str, Any]]:
        try:
            port = self._require_port()
            envelope, positions = port.read_positions()
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "envelope": _redact_envelope_dict(envelope.to_dict()),
                "count": len(positions),
                "positions": [p.to_dict() for p in positions],
                **safety_invariants_dict(),
            }
        except MT5ReadOnlyError as exc:
            return 503, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "POSITIONS_READ_FAILED",
                f"Positions query failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )

    def get_orders(self) -> tuple[int, dict[str, Any]]:
        try:
            port = self._require_port()
            envelope, orders = port.read_orders()
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "envelope": _redact_envelope_dict(envelope.to_dict()),
                "count": len(orders),
                "orders": [o.to_dict() for o in orders],
                **safety_invariants_dict(),
            }
        except MT5ReadOnlyError as exc:
            return 503, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "ORDERS_READ_FAILED",
                f"Orders query failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )

    def get_history(
        self,
        *,
        start_utc: datetime,
        end_utc: datetime,
    ) -> tuple[int, dict[str, Any]]:
        if (
            start_utc.tzinfo is None
            or end_utc.tzinfo is None
            or start_utc.utcoffset() != UTC.utcoffset(start_utc)
            or end_utc.utcoffset() != UTC.utcoffset(end_utc)
        ):
            return 400, _redact_error(
                "INVALID_TIME_RANGE",
                "start_utc and end_utc must be timezone-aware UTC timestamps.",
                state=ReadinessState.ERROR,
            )
        if end_utc < start_utc:
            return 400, _redact_error(
                "INVALID_TIME_RANGE",
                "end_utc must be greater than or equal to start_utc.",
                state=ReadinessState.ERROR,
            )
        try:
            port = self._require_port()
            envelope, hist_orders, hist_deals = port.read_history(start_utc, end_utc)
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "envelope": _redact_envelope_dict(envelope.to_dict()),
                "orders_count": len(hist_orders),
                "deals_count": len(hist_deals),
                "history_orders": [o.to_dict() for o in hist_orders],
                "history_deals": [d.to_dict() for d in hist_deals],
                **safety_invariants_dict(),
            }
        except MT5ReadOnlyError as exc:
            return 503, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "HISTORY_READ_FAILED",
                f"History query failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )

    def _resolve_profile(self) -> BrokerCapabilityProfile | None:
        if self._storage_unavailable:
            raise MT5ReadOnlyError(
                "STORAGE_UNAVAILABLE",
                "Broker profile storage is unavailable.",
                state=ReadinessState.STORAGE_UNAVAILABLE,
            )
        if self._profile_store is not None:
            try:
                stored = self._profile_store.load_latest()
            except Exception as exc:
                raise MT5ReadOnlyError(
                    "STORAGE_UNAVAILABLE",
                    f"Broker profile storage read failed ({type(exc).__name__}).",
                    state=ReadinessState.STORAGE_UNAVAILABLE,
                ) from exc
            if stored is not None:
                return stored
        if self._port is not None:
            port = self._require_port()
            return port.capture_broker_profile("p1.5-readonly-live")
        return None

    def get_broker_profile(self) -> tuple[int, dict[str, Any]]:
        if self._policy_compromised:
            return 503, _redact_error(
                ReadinessState.POLICY_COMPROMISED.value,
                "Policy integrity guard reported compromise; fail-closed.",
                state=ReadinessState.POLICY_COMPROMISED,
            )
        try:
            profile = self._resolve_profile()
        except MT5ReadOnlyError as exc:
            return 503, _redact_error(exc.code, exc.message, state=exc.state)
        except Exception as exc:
            return 503, _redact_error(
                "BROKER_PROFILE_READ_FAILED",
                f"Broker profile read failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )
        if profile is None:
            return 503, _redact_error(
                ReadinessState.NOT_CONFIGURED.value,
                "No BrokerCapabilityProfile is configured or captured.",
                state=ReadinessState.NOT_CONFIGURED,
            )
        binding = validate_profile_binding(
            profile,
            expected_broker_id=self._expected_broker_id,
            expected_broker_server=self._expected_broker_server,
            expected_account_id=self._expected_account_id,
            expected_account_currency=self._expected_account_currency,
            expected_terminal_id=self._expected_terminal_id,
        )
        if not binding.valid:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.ERROR.value,
                "error": {
                    "code": "PROFILE_BINDING_MISMATCH",
                    "message": binding.reason or "Profile binding mismatch.",
                },
                "mismatched_fields": list(binding.mismatched_fields),
                **safety_invariants_dict(),
            }
        profile_payload = _build_redacted_profile_payload(profile)
        profile_storage_mode = (
            "CONFIGURED" if self._profile_store is not None else "NOT_CONFIGURED"
        )
        if not profile.is_complete():
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.BROKER_PROFILE_INCOMPLETE.value,
                "error": {
                    "code": "BROKER_PROFILE_INCOMPLETE",
                    "message": "Profile is missing essential symbol or identity fields.",
                },
                "profile_storage_mode": profile_storage_mode,
                "profile_digest_scope": _REDACTED_PROFILE_DIGEST_SCOPE,
                "profile": profile_payload,
                **safety_invariants_dict(),
            }
        if not profile.is_fresh(
            _utc_now(), max_age_seconds=self._profile_max_age_seconds
        ):
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.DATA_STALE.value,
                "error": {
                    "code": "PROFILE_STALE",
                    "message": "Broker capability profile exceeds freshness threshold.",
                },
                "profile_storage_mode": profile_storage_mode,
                "profile_digest_scope": _REDACTED_PROFILE_DIGEST_SCOPE,
                "profile": profile_payload,
                **safety_invariants_dict(),
            }
        return 200, {
            "ok": True,
            "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
            "profile_storage_mode": profile_storage_mode,
            "profile_digest_scope": _REDACTED_PROFILE_DIGEST_SCOPE,
            "profile": profile_payload,
            **safety_invariants_dict(),
        }


def build_unconfigured_read_only_service() -> ReadOnlyMT5ApplicationService:
    """Default fail-closed production wiring when no MT5 runtime is bound."""
    return ReadOnlyMT5ApplicationService(port=None, profile_store=None)
