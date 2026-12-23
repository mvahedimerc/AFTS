"""Domain enumerations, UTC utilities, and authorization separation models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4


class TestStatus(StrEnum):
    """Canonical five-value test status taxonomy."""

    NOT_IMPLEMENTED = "NOT IMPLEMENTED"
    NOT_EXECUTED = "NOT EXECUTED"
    PASS = "PASS"  # noqa: S105  # enum status value, not a password
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"


class RiskProfile(StrEnum):
    """Three canonical AFTS risk profiles."""

    CAPITAL_PRESERVATION = "CAPITAL_PRESERVATION"
    NORMAL = "NORMAL"
    CONTROLLED_GROWTH = "CONTROLLED_GROWTH"


class PriceBasis(StrEnum):
    """Explicit price basis tag preventing spread double-counting."""

    EXECUTABLE_PRICE_BASIS = "EXECUTABLE_PRICE_BASIS"
    MID_OR_SIGNAL_PRICE_BASIS = "MID_OR_SIGNAL_PRICE_BASIS"


class ProfitCalcMode(StrEnum):
    """Known MT5/broker profit calculation modes (UNKNOWN fails closed)."""

    FOREX = "FOREX"
    CFD = "CFD"
    CFD_LEVERAGE = "CFD_LEVERAGE"
    FUTURES = "FUTURES"
    EXCHANGE_STOCKS = "EXCHANGE_STOCKS"
    UNKNOWN = "UNKNOWN"


class SlippageSource(StrEnum):
    """Provenance tag for slippage buffer estimates."""

    EMPIRICAL_DEMO = "EMPIRICAL_DEMO"
    ENGINEERING_DEFAULT = "ENGINEERING DEFAULT"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class SlippageFallbackMode(StrEnum):
    """Explicit policy when sample count is below min_slippage_samples."""

    CONSERVATIVE_DEFAULT = "CONSERVATIVE_DEFAULT"
    REJECT_INSUFFICIENT_DATA = "REJECT_INSUFFICIENT_DATA"


class RiskRejectionCode(StrEnum):
    """Deterministic fail-closed rejection and validation error codes."""

    REJECT_LOT_001 = "REJECT_LOT_001"
    REJECT_PORTFOLIO_CAP = "REJECT_PORTFOLIO_CAP"
    REJECT_MARGIN = "REJECT_MARGIN"
    REJECT_INVALID_SPEC = "REJECT_INVALID_SPEC"
    REJECT_INVALID_BROKER_SPEC = "REJECT_INVALID_BROKER_SPEC"
    REJECT_UNKNOWN_COST = "REJECT_UNKNOWN_COST"
    REJECT_FIXED_LOT_REQUIRED = "REJECT_FIXED_LOT_REQUIRED"
    REJECT_FIXED_LOT_OFF_LADDER = "REJECT_FIXED_LOT_OFF_LADDER"
    REJECT_FIXED_LOT_OVER_BUDGET = "REJECT_FIXED_LOT_OVER_BUDGET"
    REJECT_SPREAD_DOUBLE_COUNT = "REJECT_SPREAD_DOUBLE_COUNT"
    REJECT_SLIPPAGE_TOLERANCE = "REJECT_SLIPPAGE_TOLERANCE"
    REJECT_SLIPPAGE_INSUFFICIENT_DATA = "REJECT_SLIPPAGE_INSUFFICIENT_DATA"
    REJECT_STALE_DATA = "REJECT_STALE_DATA"
    ERR_AUTH_EXPIRED = "ERR_AUTH_EXPIRED"
    ERR_AUTH_REPLAY = "ERR_AUTH_REPLAY"
    ERR_AUTH_STALE_BROKER_SPEC = "ERR_AUTH_STALE_BROKER_SPEC"
    ERR_AUTH_STALE_MANDATE = "ERR_AUTH_STALE_MANDATE"
    ERR_AUTH_STALE_DATA = "ERR_AUTH_STALE_DATA"
    ERR_AUTH_PARAM_MISMATCH = "ERR_AUTH_PARAM_MISMATCH"
    ERR_MISSING_RISK_AUTH = "ERR_MISSING_RISK_AUTH"


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def new_id() -> UUID:
    """Generate a UUIDv4 identifier."""
    return uuid4()


@dataclass(frozen=True, slots=True)
class Money:
    """Explicitly denominated Decimal monetary amount."""

    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        if not self.currency or len(self.currency) != 3 or not self.currency.isalpha():
            raise ValueError(f"Invalid ISO currency code: {self.currency!r}")
        if not isinstance(self.amount, Decimal) or not self.amount.is_finite():
            raise TypeError("Money.amount must be a finite Decimal.")


@dataclass(frozen=True, slots=True)
class RiskAuthorization:
    """Issued exclusively by P7 Risk Authority (distinct from ExecutionAuthorization)."""

    risk_auth_id: UUID
    reservation_id: UUID
    idempotency_key: str
    nonce: str
    account_id: str
    symbol: str
    mandate_version: str
    broker_spec_version: str
    data_version: str
    entry_price: Decimal
    stop_loss: Decimal
    approved_volume: Decimal
    reserved_risk: Money
    issued_at_utc: datetime
    expires_at_utc: datetime


@dataclass(frozen=True, slots=True)
class ExecutionAuthorization:
    """Issued by P8 Execution Coordinator referencing a valid RiskAuthorization."""

    execution_auth_id: UUID
    risk_auth_id: UUID
    client_order_id: str
    symbol: str
    mandate_version: str
    broker_spec_version: str
    data_version: str
    entry_price: Decimal
    stop_loss: Decimal
    volume: Decimal
    issued_at_utc: datetime
    expires_at_utc: datetime
