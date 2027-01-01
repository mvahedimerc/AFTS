"""Phase 2 strict READ-ONLY broker, MT5 DTO, and P1.5 capability profile models.

Mandatory Phase 2 invariants (read-only only; zero order submission capability):
- TRADING_AUTHORIZED = False
- EXECUTION_ENABLED = False
- PHASE_4_EXECUTION = "NOT_AUTHORIZED"
- DEMO_ORDER_PERMISSION = False
- LIVE_ORDER_PERMISSION = False
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Any, Final, Literal, Protocol

from core.financial.decimal_math import format_utc_rfc3339

# Mandatory non-negotiable Phase 2 safety invariants.
TRADING_AUTHORIZED: Final[Literal[False]] = False
EXECUTION_ENABLED: Final[Literal[False]] = False
PHASE_4_EXECUTION: Final[Literal["NOT_AUTHORIZED"]] = "NOT_AUTHORIZED"
DEMO_ORDER_PERMISSION: Final[Literal[False]] = False
LIVE_ORDER_PERMISSION: Final[Literal[False]] = False

ADAPTER_VERSION: Final[str] = "2.0.0-readonly"
UNKNOWN_SENTINEL: Final[str] = "UNKNOWN"
DEFAULT_QUOTE_MAX_AGE_SECONDS: Final[int] = 15
DEFAULT_PROFILE_MAX_AGE_SECONDS: Final[int] = 3600


def safety_invariants_dict() -> dict[str, bool | str]:
    """Return immutable read-only safety flags for every API/status response."""
    return {
        "trading_authorized": TRADING_AUTHORIZED,
        "execution_enabled": EXECUTION_ENABLED,
        "phase_4_execution": PHASE_4_EXECUTION,
        "demo_order_permission": DEMO_ORDER_PERMISSION,
        "live_order_permission": LIVE_ORDER_PERMISSION,
    }


class ReadinessState(StrEnum):
    """Distinct operational readiness states (never implies trading auth)."""

    NOT_CONFIGURED = "NOT_CONFIGURED"
    TERMINAL_NOT_FOUND = "TERMINAL_NOT_FOUND"
    TERMINAL_DISCONNECTED = "TERMINAL_DISCONNECTED"
    ACCOUNT_UNAVAILABLE = "ACCOUNT_UNAVAILABLE"
    READ_ONLY_CONNECTED = "READ_ONLY_CONNECTED"
    DATA_STALE = "DATA_STALE"
    BROKER_PROFILE_INCOMPLETE = "BROKER_PROFILE_INCOMPLETE"
    POLICY_COMPROMISED = "POLICY_COMPROMISED"
    STORAGE_UNAVAILABLE = "STORAGE_UNAVAILABLE"
    ERROR = "ERROR"


class DataSourceStatus(StrEnum):
    """Explicit provenance label so simulated/missing data is never called live."""

    LIVE_MT5_READ_ONLY = "LIVE_MT5_READ_ONLY"
    SIMULATED = "SIMULATED"
    NOT_AVAILABLE = "NOT_AVAILABLE"
    UNKNOWN = "UNKNOWN"


class FreshnessStatus(StrEnum):
    """Timestamp freshness classification."""

    FRESH = "FRESH"
    STALE = "STALE"
    INVALID = "INVALID"
    UNKNOWN = "UNKNOWN"


class DataValidityStatus(StrEnum):
    """Fail-closed validation classification for adapter responses."""

    VALID = "VALID"
    INCOMPLETE = "INCOMPLETE"
    INVALID = "INVALID"
    DISCONNECTED = "DISCONNECTED"
    NOT_AVAILABLE = "NOT_AVAILABLE"
    IDENTITY_MISMATCH = "IDENTITY_MISMATCH"


class MT5ReadOnlyError(RuntimeError):
    """Structured fail-closed error raised by the read-only MT5 boundary."""

    def __init__(self, code: str, message: str, *, state: ReadinessState) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.state = state


def parse_exact_mt5_decimal(
    raw_value: object,
    *,
    field_name: str,
    allow_none: bool = True,
) -> tuple[Decimal | None, str | None]:
    """Convert raw MT5 numeric/string input into Decimal with raw-source audit text.

    Rejects booleans, NaN, Infinity, and malformed strings. When MT5 emits a C
    double (float), it is preserved via Decimal(str(raw_value)) alongside its
    exact raw_source_value text and NEVER subjected to binary float arithmetic.
    """
    if raw_value is None:
        if allow_none:
            return None, None
        raise MT5ReadOnlyError(
            "INVALID_DECIMAL_REQUIRED",
            f"Missing required numeric field '{field_name}'.",
            state=ReadinessState.ERROR,
        )
    if isinstance(raw_value, bool):
        raise MT5ReadOnlyError(
            "INVALID_DECIMAL_TYPE",
            f"Boolean is forbidden for numeric field '{field_name}'.",
            state=ReadinessState.ERROR,
        )
    if isinstance(raw_value, Decimal):
        if not raw_value.is_finite():
            raise MT5ReadOnlyError(
                "INVALID_DECIMAL_NON_FINITE",
                f"Non-finite Decimal for '{field_name}'.",
                state=ReadinessState.ERROR,
            )
        return raw_value, format(raw_value, "f")
    if isinstance(raw_value, int):
        dec = Decimal(raw_value)
        return dec, str(raw_value)
    if isinstance(raw_value, float):
        if not math.isfinite(raw_value):
            raise MT5ReadOnlyError(
                "INVALID_DECIMAL_NON_FINITE",
                f"Non-finite float for '{field_name}'.",
                state=ReadinessState.ERROR,
            )
        raw_text = repr(raw_value)
        try:
            dec = Decimal(str(raw_value))
        except InvalidOperation as exc:
            raise MT5ReadOnlyError(
                "INVALID_DECIMAL_FORMAT",
                f"Cannot parse float '{field_name}'.",
                state=ReadinessState.ERROR,
            ) from exc
        return dec, raw_text
    if isinstance(raw_value, str):
        text = raw_value.strip()
        if not text:
            raise MT5ReadOnlyError(
                "INVALID_DECIMAL_EMPTY",
                f"Empty decimal string for '{field_name}'.",
                state=ReadinessState.ERROR,
            )
        try:
            dec = Decimal(text)
        except InvalidOperation as exc:
            raise MT5ReadOnlyError(
                "INVALID_DECIMAL_FORMAT",
                f"Malformed decimal string for '{field_name}'.",
                state=ReadinessState.ERROR,
            ) from exc
        if not dec.is_finite():
            raise MT5ReadOnlyError(
                "INVALID_DECIMAL_NON_FINITE",
                f"Non-finite decimal string for '{field_name}'.",
                state=ReadinessState.ERROR,
            )
        return dec, text
    raise MT5ReadOnlyError(
        "INVALID_DECIMAL_TYPE",
        f"Unsupported type {type(raw_value).__name__} for '{field_name}'.",
        state=ReadinessState.ERROR,
    )


def _opt_dec_str(val: Decimal | None) -> str | None:
    return None if val is None else format(val, "f")


def _utc_str(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None or dt.utcoffset() != UTC.utcoffset(dt):
        raise MT5ReadOnlyError(
            "INVALID_TIMESTAMP",
            "Timestamp must be timezone-aware UTC.",
            state=ReadinessState.ERROR,
        )
    return format_utc_rfc3339(dt)


def evaluate_freshness(
    source_ts_utc: datetime | None,
    retrieved_at_utc: datetime,
    *,
    max_age_seconds: int = DEFAULT_QUOTE_MAX_AGE_SECONDS,
    max_future_skew_seconds: int = 30,
) -> FreshnessStatus:
    """Classify source timestamp freshness against retrieval UTC time."""
    if source_ts_utc is None:
        return FreshnessStatus.UNKNOWN
    if (
        source_ts_utc.tzinfo is None
        or source_ts_utc.utcoffset() != UTC.utcoffset(source_ts_utc)
        or retrieved_at_utc.tzinfo is None
        or retrieved_at_utc.utcoffset() != UTC.utcoffset(retrieved_at_utc)
    ):
        return FreshnessStatus.INVALID
    age = (retrieved_at_utc - source_ts_utc).total_seconds()
    if age < -max_future_skew_seconds:
        return FreshnessStatus.INVALID
    if age > max_age_seconds:
        return FreshnessStatus.STALE
    return FreshnessStatus.FRESH


@dataclass(frozen=True, slots=True)
class ReadOnlyEnvelope:
    """Required metadata envelope attached to every read-only MT5 response."""

    source_id: str
    source_status: DataSourceStatus
    terminal_id: str
    broker_server: str
    account_id: str
    retrieved_at_utc: datetime
    source_timestamp_utc: datetime | None
    freshness: FreshnessStatus
    validity: DataValidityStatus
    symbol: str | None = None
    adapter_version: str = ADAPTER_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "source_status": self.source_status.value,
            "terminal_id": self.terminal_id,
            "broker_server": self.broker_server,
            "account_id": self.account_id,
            "symbol": self.symbol,
            "retrieved_at_utc": _utc_str(self.retrieved_at_utc),
            "source_timestamp_utc": _utc_str(self.source_timestamp_utc),
            "freshness": self.freshness.value,
            "validity": self.validity.value,
            "adapter_version": self.adapter_version,
            **safety_invariants_dict(),
        }


@dataclass(frozen=True, slots=True)
class TerminalInfoDTO:
    """Read-only MT5 terminal metadata."""

    envelope: ReadOnlyEnvelope
    connected: bool
    build: int | None
    version_text: str | None
    terminal_path: str | None
    data_path: str | None
    company: str | None
    name: str | None
    trade_allowed_flag_observed: bool | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "envelope": self.envelope.to_dict(),
            "connected": self.connected,
            "build": self.build,
            "version_text": self.version_text,
            "terminal_path": self.terminal_path,
            "data_path": self.data_path,
            "company": self.company,
            "name": self.name,
            "trade_allowed_flag_observed": self.trade_allowed_flag_observed,
        }


@dataclass(frozen=True, slots=True)
class AccountInfoDTO:
    """Read-only MT5 account metadata (non-secret; permissions observed only)."""

    envelope: ReadOnlyEnvelope
    login: str | None
    server: str | None
    company: str | None
    currency: str | None
    account_type: str | None
    balance: Decimal | None
    balance_raw: str | None
    equity: Decimal | None
    equity_raw: str | None
    margin: Decimal | None
    margin_raw: str | None
    margin_free: Decimal | None
    margin_free_raw: str | None
    leverage: int | None
    trade_allowed_observed: bool | None
    trade_expert_observed: bool | None
    margin_so_call: Decimal | None = None
    margin_so_so: Decimal | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "envelope": self.envelope.to_dict(),
            "login": self.login,
            "server": self.server,
            "company": self.company,
            "currency": self.currency,
            "account_type": self.account_type,
            "balance": _opt_dec_str(self.balance),
            "balance_raw": self.balance_raw,
            "equity": _opt_dec_str(self.equity),
            "equity_raw": self.equity_raw,
            "margin": _opt_dec_str(self.margin),
            "margin_raw": self.margin_raw,
            "margin_free": _opt_dec_str(self.margin_free),
            "margin_free_raw": self.margin_free_raw,
            "leverage": self.leverage,
            "trade_allowed_observed": self.trade_allowed_observed,
            "trade_expert_observed": self.trade_expert_observed,
            "margin_so_call": _opt_dec_str(self.margin_so_call),
            "margin_so_so": _opt_dec_str(self.margin_so_so),
        }


# Authoritative MT5 SymbolInfo -> AFTS P1.5 SymbolSpecDTO field mapping.
MT5_TO_AFTS_SYMBOL_FIELD_MAP: Final[dict[str, str]] = {
    "name": "symbol",
    "currency_base": "base_currency",
    "currency_quote": "quote_currency",
    "currency_profit": "profit_currency",
    "currency_margin": "margin_currency",
    "digits": "digits",
    "point": "point",
    "trade_tick_size": "trade_tick_size",
    "trade_tick_value": "trade_tick_value",
    "trade_contract_size": "contract_size",
    "volume_min": "volume_min",
    "volume_max": "volume_max",
    "volume_step": "volume_step",
    "volume_limit": "volume_limit",
    "trade_stops_level": "stops_level",
    "trade_freeze_level": "freeze_level",
    "trade_mode": "trade_mode",
    "trade_calc_mode": "calculation_mode",
    "trade_exemode": "execution_mode",
    "filling_mode": "filling_mode",
    "expiration_mode": "expiration_mode",
    "swap_mode": "swap_mode",
    "swap_long": "swap_long",
    "swap_short": "swap_short",
    "margin_initial": "margin_initial",
    "margin_maintenance": "margin_maintenance",
    "order_mode": "allowed_order_types",
}


@dataclass(frozen=True, slots=True)
class SymbolSpecDTO:
    """All 27 P1.5 symbol capability fields (unknown values stay None)."""

    symbol: str
    base_currency: str | None = None
    quote_currency: str | None = None
    profit_currency: str | None = None
    margin_currency: str | None = None
    digits: int | None = None
    point: Decimal | None = None
    trade_tick_size: Decimal | None = None
    trade_tick_value: Decimal | None = None
    contract_size: Decimal | None = None
    volume_min: Decimal | None = None
    volume_max: Decimal | None = None
    volume_step: Decimal | None = None
    volume_limit: Decimal | None = None
    stops_level: Decimal | None = None
    freeze_level: Decimal | None = None
    trade_mode: str | None = None
    calculation_mode: str | None = None
    execution_mode: str | None = None
    filling_mode: str | None = None
    expiration_mode: str | None = None
    swap_mode: str | None = None
    swap_long: Decimal | None = None
    swap_short: Decimal | None = None
    margin_initial: Decimal | None = None
    margin_maintenance: Decimal | None = None
    allowed_order_types: tuple[str, ...] | None = None

    def missing_essential_fields(self) -> tuple[str, ...]:
        """Return essential sizing/contract fields that remain UNKNOWN (None)."""
        required: tuple[tuple[str, object], ...] = (
            ("profit_currency", self.profit_currency),
            ("margin_currency", self.margin_currency),
            ("trade_tick_size", self.trade_tick_size),
            ("trade_tick_value", self.trade_tick_value),
            ("contract_size", self.contract_size),
            ("volume_min", self.volume_min),
            ("volume_max", self.volume_max),
            ("volume_step", self.volume_step),
            ("calculation_mode", self.calculation_mode),
        )
        return tuple(name for name, val in required if val is None)

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "base_currency": self.base_currency,
            "quote_currency": self.quote_currency,
            "profit_currency": self.profit_currency,
            "margin_currency": self.margin_currency,
            "digits": self.digits,
            "point": _opt_dec_str(self.point),
            "trade_tick_size": _opt_dec_str(self.trade_tick_size),
            "trade_tick_value": _opt_dec_str(self.trade_tick_value),
            "contract_size": _opt_dec_str(self.contract_size),
            "volume_min": _opt_dec_str(self.volume_min),
            "volume_max": _opt_dec_str(self.volume_max),
            "volume_step": _opt_dec_str(self.volume_step),
            "volume_limit": _opt_dec_str(self.volume_limit),
            "stops_level": _opt_dec_str(self.stops_level),
            "freeze_level": _opt_dec_str(self.freeze_level),
            "trade_mode": self.trade_mode,
            "calculation_mode": self.calculation_mode,
            "execution_mode": self.execution_mode,
            "filling_mode": self.filling_mode,
            "expiration_mode": self.expiration_mode,
            "swap_mode": self.swap_mode,
            "swap_long": _opt_dec_str(self.swap_long),
            "swap_short": _opt_dec_str(self.swap_short),
            "margin_initial": _opt_dec_str(self.margin_initial),
            "margin_maintenance": _opt_dec_str(self.margin_maintenance),
            "allowed_order_types": (
                list(self.allowed_order_types)
                if self.allowed_order_types is not None
                else None
            ),
        }


@dataclass(frozen=True, slots=True)
class TickQuoteDTO:
    """Read-only bid/ask quote snapshot with exact Decimal values."""

    envelope: ReadOnlyEnvelope
    symbol: str
    bid: Decimal | None
    bid_raw: str | None
    ask: Decimal | None
    ask_raw: str | None
    last: Decimal | None = None
    volume: Decimal | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "envelope": self.envelope.to_dict(),
            "symbol": self.symbol,
            "bid": _opt_dec_str(self.bid),
            "bid_raw": self.bid_raw,
            "ask": _opt_dec_str(self.ask),
            "ask_raw": self.ask_raw,
            "last": _opt_dec_str(self.last),
            "volume": _opt_dec_str(self.volume),
        }


@dataclass(frozen=True, slots=True)
class BarDTO:
    """Read-only OHLC bar record with exact Decimal prices."""

    symbol: str
    timeframe: str
    time_utc: datetime
    open_price: Decimal
    high_price: Decimal
    low_price: Decimal
    close_price: Decimal
    tick_volume: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "time_utc": _utc_str(self.time_utc),
            "open": format(self.open_price, "f"),
            "high": format(self.high_price, "f"),
            "low": format(self.low_price, "f"),
            "close": format(self.close_price, "f"),
            "tick_volume": self.tick_volume,
        }


@dataclass(frozen=True, slots=True)
class PositionDTO:
    """Read-only open broker position snapshot."""

    ticket: int
    symbol: str
    side: str
    volume: Decimal
    price_open: Decimal
    sl: Decimal | None
    tp: Decimal | None
    profit: Decimal | None
    swap: Decimal | None
    time_utc: datetime

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticket": self.ticket,
            "symbol": self.symbol,
            "side": self.side,
            "volume": format(self.volume, "f"),
            "price_open": format(self.price_open, "f"),
            "sl": _opt_dec_str(self.sl),
            "tp": _opt_dec_str(self.tp),
            "profit": _opt_dec_str(self.profit),
            "swap": _opt_dec_str(self.swap),
            "time_utc": _utc_str(self.time_utc),
        }


@dataclass(frozen=True, slots=True)
class OrderDTO:
    """Read-only active pending order snapshot."""

    ticket: int
    symbol: str
    order_type: str
    volume_initial: Decimal
    volume_current: Decimal
    price_open: Decimal
    sl: Decimal | None
    tp: Decimal | None
    time_setup_utc: datetime

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticket": self.ticket,
            "symbol": self.symbol,
            "order_type": self.order_type,
            "volume_initial": format(self.volume_initial, "f"),
            "volume_current": format(self.volume_current, "f"),
            "price_open": format(self.price_open, "f"),
            "sl": _opt_dec_str(self.sl),
            "tp": _opt_dec_str(self.tp),
            "time_setup_utc": _utc_str(self.time_setup_utc),
        }


@dataclass(frozen=True, slots=True)
class HistoryOrderDTO:
    """Read-only historical order record."""

    ticket: int
    symbol: str
    order_type: str
    state: str
    volume_initial: Decimal
    volume_current: Decimal
    time_done_utc: datetime | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticket": self.ticket,
            "symbol": self.symbol,
            "order_type": self.order_type,
            "state": self.state,
            "volume_initial": format(self.volume_initial, "f"),
            "volume_current": format(self.volume_current, "f"),
            "time_done_utc": _utc_str(self.time_done_utc),
        }


@dataclass(frozen=True, slots=True)
class HistoryDealDTO:
    """Read-only historical deal record."""

    ticket: int
    order_ticket: int
    symbol: str
    deal_type: str
    volume: Decimal
    price: Decimal
    commission: Decimal | None
    swap: Decimal | None
    profit: Decimal | None
    time_utc: datetime

    def to_dict(self) -> dict[str, Any]:
        return {
            "ticket": self.ticket,
            "order_ticket": self.order_ticket,
            "symbol": self.symbol,
            "deal_type": self.deal_type,
            "volume": format(self.volume, "f"),
            "price": format(self.price, "f"),
            "commission": _opt_dec_str(self.commission),
            "swap": _opt_dec_str(self.swap),
            "profit": _opt_dec_str(self.profit),
            "time_utc": _utc_str(self.time_utc),
        }


@dataclass(frozen=True, slots=True)
class BrokerIdentity:
    """Identity binding tuple for broker/server/account/terminal verification."""

    broker_id: str
    broker_company: str
    broker_server: str
    account_id: str
    account_currency: str
    account_type: str
    terminal_id: str


@dataclass(frozen=True, slots=True)
class BrokerCapabilityProfile:
    """Versioned P1.5 Broker Capability Profile (broker-neutral, fail-closed)."""

    broker_id: str
    broker_company: str
    broker_server: str
    account_id: str
    account_currency: str
    account_type: str
    terminal_id: str
    captured_at_utc: datetime
    profile_version: str
    source_status: DataSourceStatus
    symbols: tuple[SymbolSpecDTO, ...]

    def missing_essential_by_symbol(self) -> dict[str, tuple[str, ...]]:
        missing: dict[str, tuple[str, ...]] = {}
        for spec in sorted(self.symbols, key=lambda s: s.symbol):
            fields = spec.missing_essential_fields()
            if fields:
                missing[spec.symbol] = fields
        return missing

    def is_complete(self) -> bool:
        if not self.symbols:
            return False
        if (
            self.broker_id == UNKNOWN_SENTINEL
            or self.broker_server == UNKNOWN_SENTINEL
            or self.account_id == UNKNOWN_SENTINEL
            or self.account_currency == UNKNOWN_SENTINEL
        ):
            return False
        return not self.missing_essential_by_symbol()

    def is_fresh(
        self,
        now_utc: datetime,
        *,
        max_age_seconds: int = DEFAULT_PROFILE_MAX_AGE_SECONDS,
    ) -> bool:
        status = evaluate_freshness(
            self.captured_at_utc,
            now_utc,
            max_age_seconds=max_age_seconds,
        )
        return status == FreshnessStatus.FRESH

    def content_sha256(self) -> str:
        payload = serialize_broker_profile(self, include_digest=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def to_dict(self, *, include_digest: bool = True) -> dict[str, Any]:
        body: dict[str, Any] = {
            "broker_id": self.broker_id,
            "broker_company": self.broker_company,
            "broker_server": self.broker_server,
            "account_id": self.account_id,
            "account_currency": self.account_currency,
            "account_type": self.account_type,
            "terminal_id": self.terminal_id,
            "captured_at_utc": _utc_str(self.captured_at_utc),
            "profile_version": self.profile_version,
            "source_status": self.source_status.value,
            "symbols": [
                s.to_dict() for s in sorted(self.symbols, key=lambda x: x.symbol)
            ],
            "missing_essential_by_symbol": {
                k: list(v) for k, v in self.missing_essential_by_symbol().items()
            },
            "is_complete": self.is_complete(),
            **safety_invariants_dict(),
        }
        if include_digest:
            body["content_sha256"] = self.content_sha256()
        return body


def serialize_broker_profile(
    profile: BrokerCapabilityProfile,
    *,
    include_digest: bool = True,
) -> str:
    """Return canonical deterministic UTF-8 JSON for a BrokerCapabilityProfile."""
    return json.dumps(
        profile.to_dict(include_digest=include_digest),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


@dataclass(frozen=True, slots=True)
class BrokerProfileComparison:
    """Structured diff between two BrokerCapabilityProfile snapshots."""

    identity_changed: bool
    changed_identity_fields: tuple[str, ...]
    added_symbols: tuple[str, ...]
    removed_symbols: tuple[str, ...]
    changed_symbols: dict[str, tuple[str, ...]]
    requires_invalidation: bool


def compare_broker_profiles(
    previous: BrokerCapabilityProfile,
    current: BrokerCapabilityProfile,
) -> BrokerProfileComparison:
    """Compare identity & symbol specifications; flag invalidation on any drift."""
    id_fields = (
        "broker_id",
        "broker_company",
        "broker_server",
        "account_id",
        "account_currency",
        "account_type",
        "terminal_id",
    )
    changed_id = tuple(
        f for f in id_fields if getattr(previous, f) != getattr(current, f)
    )
    prev_syms = {s.symbol: s.to_dict() for s in previous.symbols}
    curr_syms = {s.symbol: s.to_dict() for s in current.symbols}
    added = tuple(sorted(set(curr_syms) - set(prev_syms)))
    removed = tuple(sorted(set(prev_syms) - set(curr_syms)))
    changed_syms: dict[str, tuple[str, ...]] = {}
    for sym in sorted(set(prev_syms) & set(curr_syms)):
        p_d = prev_syms[sym]
        c_d = curr_syms[sym]
        diff = tuple(k for k in sorted(p_d) if p_d[k] != c_d[k])
        if diff:
            changed_syms[sym] = diff
    requires_invalidation = bool(changed_id or removed or changed_syms)
    return BrokerProfileComparison(
        identity_changed=bool(changed_id),
        changed_identity_fields=changed_id,
        added_symbols=added,
        removed_symbols=removed,
        changed_symbols=changed_syms,
        requires_invalidation=requires_invalidation,
    )


@dataclass(frozen=True, slots=True)
class ProfileInvalidationResult:
    """Outcome of binding validation against expected broker/account/terminal."""

    valid: bool
    mismatched_fields: tuple[str, ...]
    reason: str | None = None


def validate_profile_binding(
    profile: BrokerCapabilityProfile,
    *,
    expected_broker_id: str | None = None,
    expected_broker_server: str | None = None,
    expected_account_id: str | None = None,
    expected_account_currency: str | None = None,
    expected_terminal_id: str | None = None,
) -> ProfileInvalidationResult:
    """Fail-closed binding check; mismatches invalidate the profile."""
    checks: tuple[tuple[str, str, str | None], ...] = (
        ("broker_id", profile.broker_id, expected_broker_id),
        ("broker_server", profile.broker_server, expected_broker_server),
        ("account_id", profile.account_id, expected_account_id),
        ("account_currency", profile.account_currency, expected_account_currency),
        ("terminal_id", profile.terminal_id, expected_terminal_id),
    )
    mismatched = tuple(
        name for name, actual, exp in checks if exp is not None and actual != exp
    )
    if mismatched:
        return ProfileInvalidationResult(
            valid=False,
            mismatched_fields=mismatched,
            reason=f"Profile binding mismatch on: {', '.join(mismatched)}",
        )
    return ProfileInvalidationResult(valid=True, mismatched_fields=())


class MT5ReadOnlyPort(Protocol):
    """Strict READ-ONLY port interface (zero execution methods permitted)."""

    def get_readiness_state(self) -> ReadinessState: ...

    def get_source_status(self) -> DataSourceStatus: ...

    def read_terminal_info(self) -> TerminalInfoDTO: ...

    def read_account_info(self) -> AccountInfoDTO: ...

    def read_symbols(self) -> tuple[SymbolSpecDTO, ...]: ...

    def read_symbol_info(self, symbol: str) -> tuple[ReadOnlyEnvelope, SymbolSpecDTO]: ...

    def read_tick(self, symbol: str) -> TickQuoteDTO: ...

    def read_bars(
        self, symbol: str, timeframe: str, start_utc: datetime, end_utc: datetime
    ) -> tuple[ReadOnlyEnvelope, tuple[BarDTO, ...]]: ...

    def read_ticks_history(
        self, symbol: str, start_utc: datetime, end_utc: datetime
    ) -> tuple[ReadOnlyEnvelope, tuple[TickQuoteDTO, ...]]: ...

    def read_positions(self) -> tuple[ReadOnlyEnvelope, tuple[PositionDTO, ...]]: ...

    def read_orders(self) -> tuple[ReadOnlyEnvelope, tuple[OrderDTO, ...]]: ...

    def read_history(
        self, start_utc: datetime, end_utc: datetime
    ) -> tuple[
        ReadOnlyEnvelope, tuple[HistoryOrderDTO, ...], tuple[HistoryDealDTO, ...]
    ]: ...

    def capture_broker_profile(
        self, profile_version: str
    ) -> BrokerCapabilityProfile: ...


class BrokerProfileStorePort(Protocol):
    """Port for reading and persisting read-only BrokerCapabilityProfile snapshots."""

    def load_latest(self) -> BrokerCapabilityProfile | None: ...

    def save_snapshot(self, profile: BrokerCapabilityProfile) -> None: ...


@dataclass(frozen=True, slots=True)
class StoredBrokerProfileRecord:
    """Persisted metadata wrapper around a redacted BrokerCapabilityProfile."""

    snapshot_id: str
    profile: BrokerCapabilityProfile
    account_id_masked: str
    account_binding_digest: str
    account_binding_scheme: str
    raw_content_sha256: str
    redacted_content_sha256: str
    persisted_at_utc: datetime


def compute_account_binding_digest(
    account_id: str,
    *,
    broker_id: str,
    broker_server: str,
    binding_key: bytes | None = None,
) -> tuple[str, str]:
    """Compute a deterministic account-binding digest without persisting raw login.

    Uses HMAC-SHA256 when a server-side ``binding_key`` (>= 32 bytes) is supplied;
    otherwise falls back to a domain-separated SHA-256 labeled explicitly as
    ``SHA256_DOMAIN_SCOPED`` so callers can distinguish keyed vs unkeyed binding.
    Never return this digest in external API responses or logs.
    """
    domain_msg = f"afts-broker-account-v1:{broker_id}:{broker_server}:{account_id}".encode()
    if binding_key is not None:
        if len(binding_key) < 32:
            raise MT5ReadOnlyError(
                "INVALID_BINDING_KEY",
                "Profile binding key must be at least 32 bytes.",
                state=ReadinessState.ERROR,
            )
        digest = hmac.new(binding_key, domain_msg, hashlib.sha256).hexdigest()
        return digest, "HMAC_SHA256"
    return hashlib.sha256(domain_msg).hexdigest(), "SHA256_DOMAIN_SCOPED"


class VerifiableBrokerProfileStorePort(BrokerProfileStorePort, Protocol):
    """Extended store port supporting safe account-binding verification & metadata."""

    def load_latest_record(self) -> StoredBrokerProfileRecord | None: ...

    def verify_account_binding(
        self,
        record: StoredBrokerProfileRecord,
        expected_account_id: str,
    ) -> bool: ...

    def save_snapshot_record(
        self, profile: BrokerCapabilityProfile
    ) -> StoredBrokerProfileRecord: ...
