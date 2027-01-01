"""SQLAlchemy 2.x append-only adapter for Phase 2 BrokerCapabilityProfile persistence.

Design guarantees:
- Strictly conforms to ``BrokerProfileStorePort`` and
  ``VerifiableBrokerProfileStorePort`` without altering ADR-0009 boundaries.
- Never stores raw MT5 account logins, passwords, tokens, API keys, or DPAPI keys.
  Stores only ``account_id_masked`` (``***<last3>``) and a deterministic
  ``account_binding_digest`` (HMAC-SHA256 when a server-side binding secret is
  configured, else explicitly labeled ``SHA256_DOMAIN_SCOPED``).
- Preserves all 27 ``SymbolSpecDTO`` fields and exact ``Decimal`` scale/precision
  via validated decimal strings (zero binary float conversion).
- Preserves timezone-aware UTC capture timestamps and append-only snapshot history.
- Enforces explicit ACID transactions and SAVEPOINT-backed concurrency safety on
  unique snapshot identity tuples.
- Fails closed on incomplete profiles, malformed values, invalid identity bindings,
  simulated provenance against real IFC Markets identity, and integrity mismatches.
- Never returns raw account identifiers, internal raw digests, or binding digests
  in exception messages or audit event payloads.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Final
from uuid import UUID, uuid4

from core.broker.models import (
    UNKNOWN_SENTINEL,
    BrokerCapabilityProfile,
    DataSourceStatus,
    MT5ReadOnlyError,
    ReadinessState,
    StoredBrokerProfileRecord,
    SymbolSpecDTO,
    compute_account_binding_digest,
    validate_profile_binding,
)
from database.models import (
    AuditEventRecord,
    BrokerCapabilityProfileRecord,
    BrokerProfileSymbolRecord,
)
from database.session import transaction_scope
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload, sessionmaker

_MAX_DECIMAL_TEXT_LEN: Final[int] = 64
_DIGEST_HEX_LEN: Final[int] = 64
_REAL_TARGET_BROKER_ID: Final[str] = "ifc_markets"
_REAL_TARGET_BROKER_SERVER: Final[str] = "ifcmarkets-demo"
_AUDIT_ACTOR: Final[str] = "afts-readonly-runtime"
_AUDIT_EVENT_SNAPSHOT_SAVED: Final[str] = "broker_profile.snapshot_saved"
_MAX_SAVE_ATTEMPTS: Final[int] = 3


class BrokerProfilePersistenceError(MT5ReadOnlyError):
    """Fail-closed error raised by the durable broker profile store."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        state: ReadinessState = ReadinessState.STORAGE_UNAVAILABLE,
    ) -> None:
        super().__init__(code, message, state=state)


def _mask_account_identifier(raw_account_id: str) -> str:
    cleaned = raw_account_id.strip()
    if not cleaned:
        raise BrokerProfilePersistenceError(
            "INVALID_ACCOUNT_ID",
            "Account identifier cannot be blank.",
            state=ReadinessState.BROKER_PROFILE_INCOMPLETE,
        )
    if cleaned.startswith("***") or cleaned == UNKNOWN_SENTINEL:
        raise BrokerProfilePersistenceError(
            "INVALID_ACCOUNT_ID",
            "A raw, unmasked observed account identifier is required to bind a snapshot.",
            state=ReadinessState.BROKER_PROFILE_INCOMPLETE,
        )
    if len(cleaned) <= 3:
        return "***"
    return f"***{cleaned[-3:]}"


def _ensure_utc(dt: datetime, *, field_name: str) -> datetime:
    if dt.tzinfo is None or dt.utcoffset() != UTC.utcoffset(dt):
        raise BrokerProfilePersistenceError(
            "INVALID_TIMESTAMP",
            f"{field_name} must be a timezone-aware UTC timestamp.",
            state=ReadinessState.ERROR,
        )
    return dt.astimezone(UTC)


def _normalize_loaded_utc(dt: datetime) -> datetime:
    """Normalize DB-returned datetime to datetime.UTC (handles SQLite naive values)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _serialize_opt_decimal(val: Decimal | None, *, field_name: str) -> str | None:
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, Decimal):
        raise BrokerProfilePersistenceError(
            "INVALID_DECIMAL_TYPE",
            f"Field '{field_name}' must be an exact Decimal or None.",
            state=ReadinessState.ERROR,
        )
    if not val.is_finite():
        raise BrokerProfilePersistenceError(
            "INVALID_DECIMAL_NON_FINITE",
            f"Field '{field_name}' must be a finite Decimal.",
            state=ReadinessState.ERROR,
        )
    text = format(val, "f")
    if len(text) > _MAX_DECIMAL_TEXT_LEN:
        raise BrokerProfilePersistenceError(
            "DECIMAL_TEXT_TOO_LONG",
            f"Field '{field_name}' exceeds storage length limit ({_MAX_DECIMAL_TEXT_LEN}).",
            state=ReadinessState.ERROR,
        )
    return text


def _parse_opt_decimal(raw: str | None, *, field_name: str) -> Decimal | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        raise BrokerProfilePersistenceError(
            "PROFILE_INTEGRITY_MISMATCH",
            f"Stored decimal field '{field_name}' is empty.",
            state=ReadinessState.STORAGE_UNAVAILABLE,
        )
    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise BrokerProfilePersistenceError(
            "PROFILE_INTEGRITY_MISMATCH",
            f"Stored decimal field '{field_name}' is malformed.",
            state=ReadinessState.STORAGE_UNAVAILABLE,
        ) from exc
    if not dec.is_finite():
        raise BrokerProfilePersistenceError(
            "PROFILE_INTEGRITY_MISMATCH",
            f"Stored decimal field '{field_name}' is non-finite.",
            state=ReadinessState.STORAGE_UNAVAILABLE,
        )
    return dec


def _compute_redacted_canonical_sha256(
    profile: BrokerCapabilityProfile,
    *,
    account_id_masked: str,
) -> str:
    payload = profile.to_dict(include_digest=False)
    payload["account_id"] = account_id_masked
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _symbol_to_orm(
    spec: SymbolSpecDTO,
    *,
    profile_id: UUID,
) -> BrokerProfileSymbolRecord:
    if isinstance(spec.digits, bool):
        raise BrokerProfilePersistenceError(
            "INVALID_SYMBOL_FIELD",
            f"Symbol '{spec.symbol}' digits cannot be boolean.",
            state=ReadinessState.ERROR,
        )
    allowed_orders: list[str] | None = None
    if spec.allowed_order_types is not None:
        if not isinstance(spec.allowed_order_types, tuple) or not all(
            isinstance(item, str) for item in spec.allowed_order_types
        ):
            raise BrokerProfilePersistenceError(
                "INVALID_SYMBOL_FIELD",
                f"Symbol '{spec.symbol}' allowed_order_types must be a tuple of strings.",
                state=ReadinessState.ERROR,
            )
        allowed_orders = list(spec.allowed_order_types)

    sym = spec.symbol
    return BrokerProfileSymbolRecord(
        id=uuid4(),
        profile_id=profile_id,
        symbol=sym,
        base_currency=spec.base_currency,
        quote_currency=spec.quote_currency,
        profit_currency=spec.profit_currency,
        margin_currency=spec.margin_currency,
        digits=spec.digits,
        point=_serialize_opt_decimal(spec.point, field_name=f"{sym}.point"),
        trade_tick_size=_serialize_opt_decimal(
            spec.trade_tick_size, field_name=f"{sym}.trade_tick_size"
        ),
        trade_tick_value=_serialize_opt_decimal(
            spec.trade_tick_value, field_name=f"{sym}.trade_tick_value"
        ),
        contract_size=_serialize_opt_decimal(
            spec.contract_size, field_name=f"{sym}.contract_size"
        ),
        volume_min=_serialize_opt_decimal(spec.volume_min, field_name=f"{sym}.volume_min"),
        volume_max=_serialize_opt_decimal(spec.volume_max, field_name=f"{sym}.volume_max"),
        volume_step=_serialize_opt_decimal(
            spec.volume_step, field_name=f"{sym}.volume_step"
        ),
        volume_limit=_serialize_opt_decimal(
            spec.volume_limit, field_name=f"{sym}.volume_limit"
        ),
        stops_level=_serialize_opt_decimal(
            spec.stops_level, field_name=f"{sym}.stops_level"
        ),
        freeze_level=_serialize_opt_decimal(
            spec.freeze_level, field_name=f"{sym}.freeze_level"
        ),
        trade_mode=spec.trade_mode,
        calculation_mode=spec.calculation_mode,
        execution_mode=spec.execution_mode,
        filling_mode=spec.filling_mode,
        expiration_mode=spec.expiration_mode,
        swap_mode=spec.swap_mode,
        swap_long=_serialize_opt_decimal(spec.swap_long, field_name=f"{sym}.swap_long"),
        swap_short=_serialize_opt_decimal(spec.swap_short, field_name=f"{sym}.swap_short"),
        margin_initial=_serialize_opt_decimal(
            spec.margin_initial, field_name=f"{sym}.margin_initial"
        ),
        margin_maintenance=_serialize_opt_decimal(
            spec.margin_maintenance, field_name=f"{sym}.margin_maintenance"
        ),
        allowed_order_types_json=allowed_orders,
    )


def _symbol_from_orm(row: BrokerProfileSymbolRecord) -> SymbolSpecDTO:
    sym = row.symbol
    allowed_orders: tuple[str, ...] | None = None
    if row.allowed_order_types_json is not None:
        if not isinstance(row.allowed_order_types_json, list) or not all(
            isinstance(item, str) for item in row.allowed_order_types_json
        ):
            raise BrokerProfilePersistenceError(
                "PROFILE_INTEGRITY_MISMATCH",
                f"Stored allowed_order_types for symbol '{sym}' is malformed.",
                state=ReadinessState.STORAGE_UNAVAILABLE,
            )
        allowed_orders = tuple(row.allowed_order_types_json)

    return SymbolSpecDTO(
        symbol=sym,
        base_currency=row.base_currency,
        quote_currency=row.quote_currency,
        profit_currency=row.profit_currency,
        margin_currency=row.margin_currency,
        digits=row.digits,
        point=_parse_opt_decimal(row.point, field_name=f"{sym}.point"),
        trade_tick_size=_parse_opt_decimal(
            row.trade_tick_size, field_name=f"{sym}.trade_tick_size"
        ),
        trade_tick_value=_parse_opt_decimal(
            row.trade_tick_value, field_name=f"{sym}.trade_tick_value"
        ),
        contract_size=_parse_opt_decimal(
            row.contract_size, field_name=f"{sym}.contract_size"
        ),
        volume_min=_parse_opt_decimal(row.volume_min, field_name=f"{sym}.volume_min"),
        volume_max=_parse_opt_decimal(row.volume_max, field_name=f"{sym}.volume_max"),
        volume_step=_parse_opt_decimal(row.volume_step, field_name=f"{sym}.volume_step"),
        volume_limit=_parse_opt_decimal(
            row.volume_limit, field_name=f"{sym}.volume_limit"
        ),
        stops_level=_parse_opt_decimal(row.stops_level, field_name=f"{sym}.stops_level"),
        freeze_level=_parse_opt_decimal(
            row.freeze_level, field_name=f"{sym}.freeze_level"
        ),
        trade_mode=row.trade_mode,
        calculation_mode=row.calculation_mode,
        execution_mode=row.execution_mode,
        filling_mode=row.filling_mode,
        expiration_mode=row.expiration_mode,
        swap_mode=row.swap_mode,
        swap_long=_parse_opt_decimal(row.swap_long, field_name=f"{sym}.swap_long"),
        swap_short=_parse_opt_decimal(row.swap_short, field_name=f"{sym}.swap_short"),
        margin_initial=_parse_opt_decimal(
            row.margin_initial, field_name=f"{sym}.margin_initial"
        ),
        margin_maintenance=_parse_opt_decimal(
            row.margin_maintenance, field_name=f"{sym}.margin_maintenance"
        ),
        allowed_order_types=allowed_orders,
    )


def _record_from_orm(row: BrokerCapabilityProfileRecord) -> StoredBrokerProfileRecord:
    try:
        source_status = DataSourceStatus(row.source_status)
    except ValueError as exc:
        raise BrokerProfilePersistenceError(
            "PROFILE_INTEGRITY_MISMATCH",
            "Stored broker profile has an invalid source_status.",
            state=ReadinessState.STORAGE_UNAVAILABLE,
        ) from exc

    if not row.is_complete or row.symbol_count <= 0 or len(row.symbols) != row.symbol_count:
        raise BrokerProfilePersistenceError(
            "PROFILE_INTEGRITY_MISMATCH",
            "Stored broker profile symbol count or completeness flag is inconsistent.",
            state=ReadinessState.STORAGE_UNAVAILABLE,
        )

    symbols = tuple(
        _symbol_from_orm(sym_row)
        for sym_row in sorted(row.symbols, key=lambda item: item.symbol)
    )
    captured_utc = _normalize_loaded_utc(row.captured_at_utc)
    persisted_utc = _normalize_loaded_utc(row.persisted_at_utc)

    profile = BrokerCapabilityProfile(
        broker_id=row.broker_id,
        broker_company=row.broker_company,
        broker_server=row.broker_server,
        account_id=row.account_id_masked,
        account_currency=row.account_currency,
        account_type=row.account_type,
        terminal_id=row.terminal_id,
        captured_at_utc=captured_utc,
        profile_version=row.profile_version,
        source_status=source_status,
        symbols=symbols,
    )
    recomputed_redacted_sha = _compute_redacted_canonical_sha256(
        profile, account_id_masked=row.account_id_masked
    )
    if (
        len(row.redacted_content_sha256) != _DIGEST_HEX_LEN
        or not hmac.compare_digest(recomputed_redacted_sha, row.redacted_content_sha256)
    ):
        raise BrokerProfilePersistenceError(
            "PROFILE_INTEGRITY_MISMATCH",
            "Stored broker profile digest does not match reconstructed payload.",
            state=ReadinessState.STORAGE_UNAVAILABLE,
        )

    return StoredBrokerProfileRecord(
        snapshot_id=str(row.id),
        profile=profile,
        account_id_masked=row.account_id_masked,
        account_binding_digest=row.account_binding_digest,
        account_binding_scheme=row.account_binding_scheme,
        raw_content_sha256=row.raw_content_sha256,
        redacted_content_sha256=row.redacted_content_sha256,
        persisted_at_utc=persisted_utc,
    )


class SQLAlchemyBrokerProfileStore:
    """PostgreSQL/SQLAlchemy 2.x append-only store for BrokerCapabilityProfile."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        *,
        expected_broker_id: str | None = None,
        expected_broker_server: str | None = None,
        expected_account_id: str | None = None,
        expected_account_currency: str | None = None,
        expected_terminal_id: str | None = None,
        binding_secret: bytes | None = None,
        allow_simulated: bool = False,
        record_audit_event: bool = True,
    ) -> None:
        if binding_secret is not None and len(binding_secret) < 32:
            raise BrokerProfilePersistenceError(
                "INVALID_BINDING_KEY",
                "Profile binding secret must be at least 32 bytes.",
                state=ReadinessState.ERROR,
            )
        self._session_factory = session_factory
        self._expected_broker_id = expected_broker_id
        self._expected_broker_server = expected_broker_server
        self._expected_account_id = expected_account_id
        self._expected_account_currency = expected_account_currency
        self._expected_terminal_id = expected_terminal_id
        self._binding_secret = binding_secret
        self._allow_simulated = allow_simulated
        self._record_audit_event = record_audit_event
        self._write_lock = threading.RLock()

    def _validate_profile_for_save(self, profile: BrokerCapabilityProfile) -> None:
        if not isinstance(profile, BrokerCapabilityProfile):
            raise BrokerProfilePersistenceError(
                "INVALID_PROFILE_TYPE",
                "Snapshot must be a BrokerCapabilityProfile instance.",
                state=ReadinessState.ERROR,
            )
        _ensure_utc(profile.captured_at_utc, field_name="captured_at_utc")

        if profile.source_status in {
            DataSourceStatus.NOT_AVAILABLE,
            DataSourceStatus.UNKNOWN,
        }:
            raise BrokerProfilePersistenceError(
                "INVALID_SOURCE_STATUS",
                "Cannot persist profile with unavailable or unknown provenance.",
                state=ReadinessState.ERROR,
            )
        if profile.source_status == DataSourceStatus.SIMULATED:
            if not self._allow_simulated:
                raise BrokerProfilePersistenceError(
                    "SIMULATED_PROFILE_FORBIDDEN",
                    "Refusing to persist SIMULATED profile in durable production store.",
                    state=ReadinessState.ERROR,
                )
            if (
                profile.broker_id.strip().lower() == _REAL_TARGET_BROKER_ID
                or profile.broker_server.strip().lower() == _REAL_TARGET_BROKER_SERVER
            ):
                raise BrokerProfilePersistenceError(
                    "SIMULATED_REAL_BROKER_FORBIDDEN",
                    "Refusing to persist SIMULATED data under real IFC Markets identity.",
                    state=ReadinessState.ERROR,
                )

        required_text_fields: tuple[tuple[str, str], ...] = (
            ("broker_id", profile.broker_id),
            ("broker_company", profile.broker_company),
            ("broker_server", profile.broker_server),
            ("account_id", profile.account_id),
            ("account_currency", profile.account_currency),
            ("account_type", profile.account_type),
            ("terminal_id", profile.terminal_id),
            ("profile_version", profile.profile_version),
        )
        for field_name, value in required_text_fields:
            if not isinstance(value, str) or not value.strip() or (
                value.strip() == UNKNOWN_SENTINEL
            ):
                raise BrokerProfilePersistenceError(
                    "BROKER_PROFILE_INCOMPLETE",
                    f"Required identity field '{field_name}' is blank or UNKNOWN.",
                    state=ReadinessState.BROKER_PROFILE_INCOMPLETE,
                )

        if not profile.is_complete():
            raise BrokerProfilePersistenceError(
                "BROKER_PROFILE_INCOMPLETE",
                "Cannot persist incomplete BrokerCapabilityProfile snapshot.",
                state=ReadinessState.BROKER_PROFILE_INCOMPLETE,
            )

        seen_symbols: set[str] = set()
        for spec in profile.symbols:
            clean_sym = spec.symbol.strip()
            if not clean_sym:
                raise BrokerProfilePersistenceError(
                    "INVALID_SYMBOL",
                    "Symbol specification name cannot be blank.",
                    state=ReadinessState.BROKER_PROFILE_INCOMPLETE,
                )
            if clean_sym in seen_symbols:
                raise BrokerProfilePersistenceError(
                    "DUPLICATE_SYMBOL",
                    f"Duplicate symbol specification '{clean_sym}' in profile snapshot.",
                    state=ReadinessState.ERROR,
                )
            seen_symbols.add(clean_sym)

        binding = validate_profile_binding(
            profile,
            expected_broker_id=self._expected_broker_id,
            expected_broker_server=self._expected_broker_server,
            expected_account_id=self._expected_account_id,
            expected_account_currency=self._expected_account_currency,
            expected_terminal_id=self._expected_terminal_id,
        )
        if not binding.valid:
            raise BrokerProfilePersistenceError(
                "PROFILE_BINDING_MISMATCH",
                binding.reason or "Profile binding validation failed.",
                state=ReadinessState.ERROR,
            )

    def _find_existing_snapshot(
        self,
        session: Session,
        *,
        broker_id: str,
        broker_server: str,
        terminal_id: str,
        account_binding_digest: str,
        profile_version: str,
        raw_content_sha256: str,
    ) -> BrokerCapabilityProfileRecord | None:
        stmt = (
            select(BrokerCapabilityProfileRecord)
            .options(selectinload(BrokerCapabilityProfileRecord.symbols))
            .where(
                BrokerCapabilityProfileRecord.broker_id == broker_id,
                BrokerCapabilityProfileRecord.broker_server == broker_server,
                BrokerCapabilityProfileRecord.terminal_id == terminal_id,
                BrokerCapabilityProfileRecord.account_binding_digest
                == account_binding_digest,
                BrokerCapabilityProfileRecord.profile_version == profile_version,
                BrokerCapabilityProfileRecord.raw_content_sha256 == raw_content_sha256,
            )
            .limit(1)
        )
        return session.execute(stmt).scalar_one_or_none()

    def _verify_and_convert_existing(
        self,
        existing: BrokerCapabilityProfileRecord,
        *,
        redacted_sha: str,
        conflict_message: str,
    ) -> StoredBrokerProfileRecord:
        if not hmac.compare_digest(existing.redacted_content_sha256, redacted_sha):
            raise BrokerProfilePersistenceError(
                "PROFILE_INTEGRITY_CONFLICT",
                conflict_message,
                state=ReadinessState.STORAGE_UNAVAILABLE,
            )
        return _record_from_orm(existing)

    def save_snapshot_record(
        self, profile: BrokerCapabilityProfile
    ) -> StoredBrokerProfileRecord:
        """Persist a validated complete profile snapshot idempotently and atomically.

        Uses a per-instance ``threading.RLock`` to serialize the full read-check,
        insert, conflict-recovery, and readback cycle within a single store
        instance (required for shared-connection pools such as SQLite
        ``StaticPool``). Cross-instance and cross-process races remain enforced
        by ``uq_bcp_binding_version_digest``, SAVEPOINT rollback, outer
        transaction rollback, and bounded retry against fresh sessions.
        """
        self._validate_profile_for_save(profile)
        account_masked = _mask_account_identifier(profile.account_id)
        binding_digest, binding_scheme = compute_account_binding_digest(
            profile.account_id,
            broker_id=profile.broker_id,
            broker_server=profile.broker_server,
            binding_key=self._binding_secret,
        )
        raw_sha = profile.content_sha256()
        redacted_sha = _compute_redacted_canonical_sha256(
            profile, account_id_masked=account_masked
        )
        captured_utc = _ensure_utc(profile.captured_at_utc, field_name="captured_at_utc")
        ordered_symbols = sorted(profile.symbols, key=lambda s: s.symbol)

        with self._write_lock:
            for attempt in range(1, _MAX_SAVE_ATTEMPTS + 1):
                try:
                    with transaction_scope(self._session_factory) as session:
                        existing = self._find_existing_snapshot(
                            session,
                            broker_id=profile.broker_id,
                            broker_server=profile.broker_server,
                            terminal_id=profile.terminal_id,
                            account_binding_digest=binding_digest,
                            profile_version=profile.profile_version,
                            raw_content_sha256=raw_sha,
                        )
                        if existing is not None:
                            return self._verify_and_convert_existing(
                                existing,
                                redacted_sha=redacted_sha,
                                conflict_message=(
                                    "Existing snapshot shares identity tuple "
                                    "with conflicting digest."
                                ),
                            )

                        snapshot_id = uuid4()
                        header = BrokerCapabilityProfileRecord(
                            id=snapshot_id,
                            broker_id=profile.broker_id,
                            broker_company=profile.broker_company,
                            broker_server=profile.broker_server,
                            account_id_masked=account_masked,
                            account_binding_digest=binding_digest,
                            account_binding_scheme=binding_scheme,
                            account_currency=profile.account_currency,
                            account_type=profile.account_type,
                            terminal_id=profile.terminal_id,
                            profile_version=profile.profile_version,
                            source_status=profile.source_status.value,
                            symbol_count=len(ordered_symbols),
                            is_complete=True,
                            raw_content_sha256=raw_sha,
                            redacted_content_sha256=redacted_sha,
                            captured_at_utc=captured_utc,
                        )
                        header.symbols = [
                            _symbol_to_orm(spec, profile_id=snapshot_id)
                            for spec in ordered_symbols
                        ]

                        try:
                            with session.begin_nested():
                                session.add(header)
                                if self._record_audit_event:
                                    session.add(
                                        AuditEventRecord(
                                            event_id=uuid4(),
                                            event_type=_AUDIT_EVENT_SNAPSHOT_SAVED,
                                            actor=_AUDIT_ACTOR,
                                            correlation_id=str(snapshot_id),
                                            occurred_at_utc=datetime.now(tz=UTC),
                                            payload_json={
                                                "broker_id": profile.broker_id,
                                                "broker_server": profile.broker_server,
                                                "terminal_id": profile.terminal_id,
                                                "account_id_masked": account_masked,
                                                "account_binding_scheme": binding_scheme,
                                                "profile_version": profile.profile_version,
                                                "source_status": profile.source_status.value,
                                                "symbol_count": len(ordered_symbols),
                                                "redacted_content_sha256": redacted_sha,
                                                "captured_at_utc": (
                                                    captured_utc.isoformat().replace(
                                                        "+00:00", "Z"
                                                    )
                                                ),
                                            },
                                        )
                                    )
                                session.flush()
                        except IntegrityError:
                            # SAVEPOINT has been rolled back; check for the winning
                            # row immediately when visible in this transaction.
                            raced = self._find_existing_snapshot(
                                session,
                                broker_id=profile.broker_id,
                                broker_server=profile.broker_server,
                                terminal_id=profile.terminal_id,
                                account_binding_digest=binding_digest,
                                profile_version=profile.profile_version,
                                raw_content_sha256=raw_sha,
                            )
                            if raced is not None:
                                return self._verify_and_convert_existing(
                                    raced,
                                    redacted_sha=redacted_sha,
                                    conflict_message=(
                                        "Concurrent snapshot shares identity tuple "
                                        "with conflicting digest."
                                    ),
                                )
                            raise

                        loaded = self._find_existing_snapshot(
                            session,
                            broker_id=profile.broker_id,
                            broker_server=profile.broker_server,
                            terminal_id=profile.terminal_id,
                            account_binding_digest=binding_digest,
                            profile_version=profile.profile_version,
                            raw_content_sha256=raw_sha,
                        )
                        if loaded is None:
                            raise BrokerProfilePersistenceError(
                                "PROFILE_PERSIST_READBACK_FAILED",
                                "Persisted broker profile snapshot could not be read back.",
                                state=ReadinessState.STORAGE_UNAVAILABLE,
                            )
                        return _record_from_orm(loaded)
                except IntegrityError:
                    # Outer transaction was rolled back cleanly by transaction_scope.
                    # Retry bounded times so cross-instance/MVCC races see the winner;
                    # real non-unique constraint failures re-raise on the final attempt.
                    if attempt == _MAX_SAVE_ATTEMPTS:
                        raise

        raise BrokerProfilePersistenceError(
            "PROFILE_PERSIST_READBACK_FAILED",
            "Persisted broker profile snapshot could not be committed after retries.",
            state=ReadinessState.STORAGE_UNAVAILABLE,
        )

    def save_snapshot(self, profile: BrokerCapabilityProfile) -> None:
        """Satisfy BrokerProfileStorePort.save_snapshot()."""
        self.save_snapshot_record(profile)

    def load_latest_record(
        self,
        *,
        broker_id: str | None = None,
        broker_server: str | None = None,
        terminal_id: str | None = None,
    ) -> StoredBrokerProfileRecord | None:
        """Load the latest persisted snapshot deterministically (no silent fallback).

        When no explicit filter arguments are provided, returns the newest row
        globally so callers detect any binding mismatch against the latest
        persisted snapshot instead of silently substituting an older record.
        """
        stmt = select(BrokerCapabilityProfileRecord).options(
            selectinload(BrokerCapabilityProfileRecord.symbols)
        )
        if broker_id is not None:
            stmt = stmt.where(BrokerCapabilityProfileRecord.broker_id == broker_id)
        if broker_server is not None:
            stmt = stmt.where(
                BrokerCapabilityProfileRecord.broker_server == broker_server
            )
        if terminal_id is not None:
            stmt = stmt.where(BrokerCapabilityProfileRecord.terminal_id == terminal_id)
        stmt = stmt.order_by(
            desc(BrokerCapabilityProfileRecord.captured_at_utc),
            desc(BrokerCapabilityProfileRecord.persisted_at_utc),
            desc(BrokerCapabilityProfileRecord.id),
        ).limit(1)

        with transaction_scope(self._session_factory) as session:
            row = session.execute(stmt).scalar_one_or_none()
            if row is None:
                return None
            return _record_from_orm(row)

    def load_latest(self) -> BrokerCapabilityProfile | None:
        """Satisfy BrokerProfileStorePort.load_latest()."""
        record = self.load_latest_record()
        return None if record is None else record.profile

    def load_history(
        self,
        *,
        limit: int = 20,
        broker_id: str | None = None,
        broker_server: str | None = None,
        terminal_id: str | None = None,
    ) -> tuple[StoredBrokerProfileRecord, ...]:
        """Return append-only snapshot history ordered newest-first."""
        if limit < 1 or limit > 500:
            raise BrokerProfilePersistenceError(
                "INVALID_HISTORY_LIMIT",
                "History limit must be between 1 and 500.",
                state=ReadinessState.ERROR,
            )
        stmt = select(BrokerCapabilityProfileRecord).options(
            selectinload(BrokerCapabilityProfileRecord.symbols)
        )
        if broker_id is not None:
            stmt = stmt.where(BrokerCapabilityProfileRecord.broker_id == broker_id)
        if broker_server is not None:
            stmt = stmt.where(
                BrokerCapabilityProfileRecord.broker_server == broker_server
            )
        if terminal_id is not None:
            stmt = stmt.where(BrokerCapabilityProfileRecord.terminal_id == terminal_id)
        stmt = stmt.order_by(
            desc(BrokerCapabilityProfileRecord.captured_at_utc),
            desc(BrokerCapabilityProfileRecord.persisted_at_utc),
            desc(BrokerCapabilityProfileRecord.id),
        ).limit(limit)

        with transaction_scope(self._session_factory) as session:
            rows = session.execute(stmt).scalars().all()
            return tuple(_record_from_orm(row) for row in rows)

    def verify_account_binding(
        self,
        record: StoredBrokerProfileRecord,
        expected_account_id: str,
    ) -> bool:
        """Verify expected raw account ID against stored digest in constant time."""
        cleaned = expected_account_id.strip()
        if not cleaned or cleaned.startswith("***") or cleaned == UNKNOWN_SENTINEL:
            return False
        if record.account_binding_scheme == "HMAC_SHA256":
            if self._binding_secret is None:
                return False
            expected_digest, _ = compute_account_binding_digest(
                cleaned,
                broker_id=record.profile.broker_id,
                broker_server=record.profile.broker_server,
                binding_key=self._binding_secret,
            )
            return hmac.compare_digest(expected_digest, record.account_binding_digest)
        if record.account_binding_scheme == "SHA256_DOMAIN_SCOPED":
            expected_digest, _ = compute_account_binding_digest(
                cleaned,
                broker_id=record.profile.broker_id,
                broker_server=record.profile.broker_server,
                binding_key=None,
            )
            return hmac.compare_digest(expected_digest, record.account_binding_digest)
        return False

    def __repr__(self) -> str:
        has_secret = self._binding_secret is not None
        return (
            "SQLAlchemyBrokerProfileStore("
            f"expected_broker_id={self._expected_broker_id!r}, "
            f"expected_broker_server={self._expected_broker_server!r}, "
            f"hmac_binding_enabled={has_secret}, "
            f"allow_simulated={self._allow_simulated})"
        )
