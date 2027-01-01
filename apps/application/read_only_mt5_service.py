"""Phase 2 strict READ-ONLY MT5 application service.

Depends ONLY on stdlib and core.broker ports/models. Never imports database,
infrastructure, fastapi, sqlalchemy, or MetaTrader5. Enforces fail-closed
ReadinessState transitions, binding checks, and safety invariants on every call.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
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
    ProfileInvalidationResult,
    ReadinessState,
    StoredBrokerProfileRecord,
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
        capture_cooldown_seconds: int = 300,
        allow_simulated_persistence: bool = False,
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
        self._capture_cooldown_seconds = max(0, capture_cooldown_seconds)
        self._allow_simulated_persistence = allow_simulated_persistence
        self._capture_lock = threading.RLock()
        self._last_capture_attempt_mono: float | None = None
        self._last_captured_at_utc: str | None = None
        self._last_captured_digest: str | None = None
        self._last_captured_source_status: str | None = None
        self._last_captured_symbol_count: int | None = None

    @property
    def has_profile_store(self) -> bool:
        return self._profile_store is not None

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

    def _load_profile_from_store(
        self,
    ) -> tuple[StoredBrokerProfileRecord | None, BrokerCapabilityProfile | None]:
        store = self._profile_store
        if store is None:
            return None, None
        load_rec = getattr(store, "load_latest_record", None)
        if callable(load_rec):
            rec = load_rec()
            if rec is None:
                return None, None
            if isinstance(rec, StoredBrokerProfileRecord):
                return rec, rec.profile
            return None, None
        stored = store.load_latest()
        return None, stored

    def _validate_loaded_binding(
        self,
        record: StoredBrokerProfileRecord | None,
        profile: BrokerCapabilityProfile,
    ) -> ProfileInvalidationResult:
        store = self._profile_store
        verify_fn = getattr(store, "verify_account_binding", None)
        use_digest_account_check = (
            record is not None
            and callable(verify_fn)
            and self._expected_account_id is not None
        )
        base_result = validate_profile_binding(
            profile,
            expected_broker_id=self._expected_broker_id,
            expected_broker_server=self._expected_broker_server,
            expected_account_id=(
                None if use_digest_account_check else self._expected_account_id
            ),
            expected_account_currency=self._expected_account_currency,
            expected_terminal_id=self._expected_terminal_id,
        )
        mismatched = list(base_result.mismatched_fields)
        if (
            use_digest_account_check
            and record is not None
            and self._expected_account_id is not None
            and not bool(verify_fn(record, self._expected_account_id))
            and "account_id" not in mismatched
        ):
            mismatched.append("account_id")
        if mismatched:
            return ProfileInvalidationResult(
                valid=False,
                mismatched_fields=tuple(mismatched),
                reason=f"Profile binding mismatch on: {', '.join(mismatched)}",
            )
        return ProfileInvalidationResult(valid=True, mismatched_fields=())

    def _inspect_profile_status(self) -> dict[str, Any]:
        """Inspect durable profile readiness without calling MT5 discovery."""
        with self._capture_lock:
            last_captured_at = self._last_captured_at_utc
            last_digest = self._last_captured_digest
            last_source = self._last_captured_source_status
            last_symbol_count = self._last_captured_symbol_count

        if self._storage_unavailable:
            return {
                "broker_profile_configured": self._profile_store is not None,
                "profile_storage_mode": "UNAVAILABLE",
                "profile_state": "STORAGE_UNAVAILABLE",
                "last_profile_captured_at_utc": last_captured_at,
                "last_profile_digest": last_digest,
                "last_profile_source_status": last_source,
                "last_profile_symbol_count": last_symbol_count,
            }
        if self._profile_store is None:
            return {
                "broker_profile_configured": False,
                "profile_storage_mode": "NOT_CONFIGURED",
                "profile_state": "NOT_CONFIGURED",
                "last_profile_captured_at_utc": last_captured_at,
                "last_profile_digest": last_digest,
                "last_profile_source_status": last_source,
                "last_profile_symbol_count": last_symbol_count,
            }
        try:
            record, latest = self._load_profile_from_store()
        except Exception:
            return {
                "broker_profile_configured": True,
                "profile_storage_mode": "UNAVAILABLE",
                "profile_state": "STORAGE_UNAVAILABLE",
                "last_profile_captured_at_utc": last_captured_at,
                "last_profile_digest": last_digest,
                "last_profile_source_status": last_source,
                "last_profile_symbol_count": last_symbol_count,
            }
        if latest is None:
            return {
                "broker_profile_configured": True,
                "profile_storage_mode": "CONFIGURED",
                "profile_state": "MISSING",
                "last_profile_captured_at_utc": last_captured_at,
                "last_profile_digest": last_digest,
                "last_profile_source_status": last_source,
                "last_profile_symbol_count": last_symbol_count,
            }

        redacted_digest = (
            record.redacted_content_sha256
            if record is not None
            else str(_build_redacted_profile_payload(latest)["content_sha256"])
        )
        captured_at_str = latest.captured_at_utc.astimezone(UTC).isoformat().replace(
            "+00:00", "Z"
        )
        source_label = latest.source_status.value
        sym_count = len(latest.symbols)

        binding = self._validate_loaded_binding(record, latest)
        if not binding.valid:
            prof_state = "BINDING_MISMATCH"
        elif not latest.is_complete():
            prof_state = "INCOMPLETE"
        elif not latest.is_fresh(_utc_now(), max_age_seconds=self._profile_max_age_seconds):
            prof_state = "STALE"
        else:
            prof_state = "AVAILABLE"

        return {
            "broker_profile_configured": True,
            "profile_storage_mode": "CONFIGURED",
            "profile_state": prof_state,
            "last_profile_captured_at_utc": captured_at_str,
            "last_profile_digest": redacted_digest,
            "last_profile_source_status": source_label,
            "last_profile_symbol_count": sym_count,
        }

    def get_status(self) -> tuple[int, dict[str, Any]]:
        state, source_status, reason = self._effective_state()
        profile_info = self._inspect_profile_status()
        # Preserve MT5 connectivity independently of durable profile storage state.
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
            **profile_info,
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

    def _record_capture_telemetry(
        self,
        profile: BrokerCapabilityProfile,
        *,
        redacted_digest: str,
    ) -> None:
        captured_str = profile.captured_at_utc.astimezone(UTC).isoformat().replace(
            "+00:00", "Z"
        )
        with self._capture_lock:
            self._last_captured_at_utc = captured_str
            self._last_captured_digest = redacted_digest
            self._last_captured_source_status = profile.source_status.value
            self._last_captured_symbol_count = len(profile.symbols)

    def capture_and_persist_profile(
        self,
        *,
        profile_version: str = "p1.5-readonly-live",
        force: bool = False,
    ) -> tuple[int, dict[str, Any]]:
        """Run a bounded read-only discovery capture and persist if valid.

        Never persists partial/incomplete profiles, binding mismatches, or
        SIMULATED provenance (unless ``allow_simulated_persistence=True``).
        Never called automatically on GET requests when durable storage is wired.
        """
        if self._policy_compromised:
            return 503, _redact_error(
                ReadinessState.POLICY_COMPROMISED.value,
                "Policy integrity guard reported compromise; fail-closed.",
                state=ReadinessState.POLICY_COMPROMISED,
            )
        if self._storage_unavailable:
            return 503, _redact_error(
                "STORAGE_UNAVAILABLE",
                "Broker profile storage is unavailable.",
                state=ReadinessState.STORAGE_UNAVAILABLE,
            )

        with self._capture_lock:
            if not force and self._profile_store is not None:
                try:
                    existing_rec, existing_prof = self._load_profile_from_store()
                except Exception as exc:
                    return 503, _redact_error(
                        "STORAGE_UNAVAILABLE",
                        f"Broker profile storage read failed ({type(exc).__name__}).",
                        state=ReadinessState.STORAGE_UNAVAILABLE,
                    )
                if (
                    existing_prof is not None
                    and self._validate_loaded_binding(existing_rec, existing_prof).valid
                    and existing_prof.is_complete()
                    and existing_prof.is_fresh(
                        _utc_now(), max_age_seconds=self._profile_max_age_seconds
                    )
                ):
                    payload = _build_redacted_profile_payload(existing_prof)
                    self._record_capture_telemetry(
                        existing_prof, redacted_digest=str(payload["content_sha256"])
                    )
                    return 200, {
                        "ok": True,
                        "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                        "profile_storage_mode": "CONFIGURED",
                        "profile_state": "AVAILABLE",
                        "profile_digest_scope": _REDACTED_PROFILE_DIGEST_SCOPE,
                        "persisted": False,
                        "profile": payload,
                        **safety_invariants_dict(),
                    }

            now_mono = time.monotonic()
            if (
                not force
                and self._capture_cooldown_seconds > 0
                and self._last_capture_attempt_mono is not None
                and (now_mono - self._last_capture_attempt_mono)
                < self._capture_cooldown_seconds
            ):
                return 503, _redact_error(
                    "CAPTURE_COOLDOWN_ACTIVE",
                    "Profile capture skipped because cooldown window has not elapsed.",
                    state=ReadinessState.DATA_STALE,
                )
            self._last_capture_attempt_mono = now_mono

            try:
                port = self._require_port()
                captured = port.capture_broker_profile(profile_version)
            except MT5ReadOnlyError as exc:
                return 503, _redact_error(exc.code, exc.message, state=exc.state)
            except Exception as exc:
                return 503, _redact_error(
                    "BROKER_PROFILE_CAPTURE_FAILED",
                    f"Broker profile capture failed ({type(exc).__name__}).",
                    state=ReadinessState.ERROR,
                )

            binding = validate_profile_binding(
                captured,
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
                    "profile_state": "BINDING_MISMATCH",
                    "persisted": False,
                    **safety_invariants_dict(),
                }
            if not captured.is_complete():
                return 503, {
                    "ok": False,
                    "readiness_state": ReadinessState.BROKER_PROFILE_INCOMPLETE.value,
                    "error": {
                        "code": "BROKER_PROFILE_INCOMPLETE",
                        "message": (
                            "Captured profile is missing essential symbol or identity fields."
                        ),
                    },
                    "profile_state": "INCOMPLETE",
                    "persisted": False,
                    **safety_invariants_dict(),
                }
            if (
                captured.source_status != DataSourceStatus.LIVE_MT5_READ_ONLY
                and not self._allow_simulated_persistence
            ):
                return 503, _redact_error(
                    "NON_LIVE_PROFILE_NOT_PERSISTED",
                    "Only LIVE_MT5_READ_ONLY profiles may be persisted in production.",
                    state=ReadinessState.ERROR,
                )

            persisted = False
            storage_mode = "NOT_CONFIGURED"
            if self._profile_store is not None:
                try:
                    save_rec = getattr(self._profile_store, "save_snapshot_record", None)
                    if callable(save_rec):
                        save_rec(captured)
                    else:
                        self._profile_store.save_snapshot(captured)
                    persisted = True
                    storage_mode = "CONFIGURED"
                except MT5ReadOnlyError as exc:
                    return 503, _redact_error(
                        exc.code,
                        exc.message,
                        state=exc.state,
                    )
                except Exception as exc:
                    return 503, _redact_error(
                        "STORAGE_UNAVAILABLE",
                        f"Broker profile persistence failed ({type(exc).__name__}).",
                        state=ReadinessState.STORAGE_UNAVAILABLE,
                    )

            payload = _build_redacted_profile_payload(captured)
            self._record_capture_telemetry(
                captured, redacted_digest=str(payload["content_sha256"])
            )
            return 200, {
                "ok": True,
                "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
                "profile_storage_mode": storage_mode,
                "profile_state": "AVAILABLE",
                "profile_digest_scope": _REDACTED_PROFILE_DIGEST_SCOPE,
                "persisted": persisted,
                "profile": payload,
                **safety_invariants_dict(),
            }

    def _resolve_profile(
        self,
    ) -> tuple[StoredBrokerProfileRecord | None, BrokerCapabilityProfile | None, str]:
        if self._storage_unavailable:
            raise MT5ReadOnlyError(
                "STORAGE_UNAVAILABLE",
                "Broker profile storage is unavailable.",
                state=ReadinessState.STORAGE_UNAVAILABLE,
            )
        if self._profile_store is not None:
            try:
                record, stored = self._load_profile_from_store()
            except MT5ReadOnlyError:
                raise
            except Exception as exc:
                raise MT5ReadOnlyError(
                    "STORAGE_UNAVAILABLE",
                    f"Broker profile storage read failed ({type(exc).__name__}).",
                    state=ReadinessState.STORAGE_UNAVAILABLE,
                ) from exc
            # When durable storage is configured, GET reads strictly from storage
            # and never triggers expensive MT5 discovery on every request.
            return record, stored, "CONFIGURED"
        if self._port is not None:
            port = self._require_port()
            return None, port.capture_broker_profile("p1.5-readonly-live"), "NOT_CONFIGURED"
        return None, None, "NOT_CONFIGURED"

    def get_broker_profile(self) -> tuple[int, dict[str, Any]]:
        if self._policy_compromised:
            return 503, _redact_error(
                ReadinessState.POLICY_COMPROMISED.value,
                "Policy integrity guard reported compromise; fail-closed.",
                state=ReadinessState.POLICY_COMPROMISED,
            )
        try:
            record, profile, profile_storage_mode = self._resolve_profile()
        except MT5ReadOnlyError as exc:
            err_body = _redact_error(exc.code, exc.message, state=exc.state)
            if exc.state == ReadinessState.STORAGE_UNAVAILABLE:
                err_body["profile_storage_mode"] = "UNAVAILABLE"
                err_body["profile_state"] = "STORAGE_UNAVAILABLE"
            return 503, err_body
        except Exception as exc:
            return 503, _redact_error(
                "BROKER_PROFILE_READ_FAILED",
                f"Broker profile read failed ({type(exc).__name__}).",
                state=ReadinessState.ERROR,
            )
        if profile is None:
            if profile_storage_mode == "CONFIGURED":
                err_missing = _redact_error(
                    "PROFILE_MISSING",
                    "No BrokerCapabilityProfile snapshot has been persisted yet.",
                    state=ReadinessState.NOT_CONFIGURED,
                )
                err_missing["profile_storage_mode"] = "CONFIGURED"
                err_missing["profile_state"] = "MISSING"
                return 503, err_missing
            err_unconf = _redact_error(
                ReadinessState.NOT_CONFIGURED.value,
                "No BrokerCapabilityProfile is configured or captured.",
                state=ReadinessState.NOT_CONFIGURED,
            )
            err_unconf["profile_storage_mode"] = "NOT_CONFIGURED"
            err_unconf["profile_state"] = "NOT_CONFIGURED"
            return 503, err_unconf
        binding = self._validate_loaded_binding(record, profile)
        if not binding.valid:
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.ERROR.value,
                "error": {
                    "code": "PROFILE_BINDING_MISMATCH",
                    "message": binding.reason or "Profile binding mismatch.",
                },
                "mismatched_fields": list(binding.mismatched_fields),
                "profile_storage_mode": profile_storage_mode,
                "profile_state": "BINDING_MISMATCH",
                **safety_invariants_dict(),
            }
        profile_payload = _build_redacted_profile_payload(profile)
        if not profile.is_complete():
            return 503, {
                "ok": False,
                "readiness_state": ReadinessState.BROKER_PROFILE_INCOMPLETE.value,
                "error": {
                    "code": "BROKER_PROFILE_INCOMPLETE",
                    "message": "Profile is missing essential symbol or identity fields.",
                },
                "profile_storage_mode": profile_storage_mode,
                "profile_state": "INCOMPLETE",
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
                "profile_state": "STALE",
                "profile_digest_scope": _REDACTED_PROFILE_DIGEST_SCOPE,
                "profile": profile_payload,
                **safety_invariants_dict(),
            }
        return 200, {
            "ok": True,
            "readiness_state": ReadinessState.READ_ONLY_CONNECTED.value,
            "profile_storage_mode": profile_storage_mode,
            "profile_state": "AVAILABLE",
            "profile_digest_scope": _REDACTED_PROFILE_DIGEST_SCOPE,
            "profile": profile_payload,
            **safety_invariants_dict(),
        }


def build_unconfigured_read_only_service() -> ReadOnlyMT5ApplicationService:
    """Default fail-closed production wiring when no MT5 runtime is bound."""
    return ReadOnlyMT5ApplicationService(port=None, profile_store=None)
