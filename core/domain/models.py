"""Domain enumerations, Schema v2.0.0 contracts, UTC utilities, and auth models."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID, uuid4

SCHEMA_VERSION_V2 = "2.0.0"
EXACT_DECIMAL_RE = re.compile(r"^[+-]?\d+(\.\d+)?$")
ASCII_CURRENCY_RE = re.compile(r"^[A-Za-z]{3}$")
QUOTE_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
MAX_DECIMAL_TOTAL_DIGITS = 64
MAX_DECIMAL_FRACTIONAL_DIGITS = 36


class InternalRiskInvariantError(RuntimeError):
    """Raised exclusively for internal bugs/post-condition violations (INV-FATAL).

    Never mapped into RiskRejectionCode or ordinary user rejection results.
    """


class PolicyIntegrityError(RuntimeError):
    """Raised on policy integrity, trust-anchor, or single-worker startup failures."""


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


class MarginCalcMode(StrEnum):
    """Explicit broker margin calculation mode."""

    FOREX = "FOREX"
    CFD = "CFD"
    CFD_LEVERAGE = "CFD_LEVERAGE"
    UNKNOWN = "UNKNOWN"


class MarginCalculationSource(StrEnum):
    """Provenance tag for margin-per-lot inputs."""

    MT5_ORDER_CALC_MARGIN = "MT5_ORDER_CALC_MARGIN"
    BROKER_MARGIN_FORMULA = "BROKER_MARGIN_FORMULA"
    ENGINEERING_FIXTURE = "ENGINEERING_FIXTURE"
    UNKNOWN = "UNKNOWN"


class FxQuoteOrientation(StrEnum):
    """FX conversion direction relative to account currency."""

    DIRECT = "DIRECT"    # base = source_ccy, counter = account_ccy -> multiply by ask
    INVERSE = "INVERSE"  # base = account_ccy, counter = source_ccy -> divide by bid


class LossCalculationSource(StrEnum):
    """Provenance & denomination contract for SL loss per lot."""

    TICK_VALUE_FORMULA = "TICK_VALUE_FORMULA"                # requires profit_currency
    MT5_ORDER_CALC_PROFIT = "MT5_ORDER_CALC_PROFIT"          # requires account_currency
    MT5_TRADE_TICK_VALUE_ACCT = "MT5_TRADE_TICK_VALUE_ACCT"  # requires account_currency
    UNKNOWN = "UNKNOWN"


class SpreadCostSource(StrEnum):
    """Provenance tag for entry/exit spread adjustments."""

    BROKER_QUOTE_SNAPSHOT = "BROKER_QUOTE_SNAPSHOT"
    ZERO_CONFIRMED_SPREAD = "ZERO_CONFIRMED_SPREAD"
    EXECUTABLE_BASIS_ZERO = "EXECUTABLE_BASIS_ZERO"
    GOVERNED_CONSERVATIVE_ESTIMATE = "GOVERNED_CONSERVATIVE_ESTIMATE"
    UNKNOWN = "UNKNOWN"


class CommissionSource(StrEnum):
    """Provenance tag for entry/exit commissions."""

    BROKER_FEE_SCHEDULE = "BROKER_FEE_SCHEDULE"
    MT5_ORDER_FEE_SPEC = "MT5_ORDER_FEE_SPEC"
    ZERO_CONFIRMED_NO_COMMISSION = "ZERO_CONFIRMED_NO_COMMISSION"
    UNKNOWN = "UNKNOWN"


class CommissionScheduleMode(StrEnum):
    """Explicit commission accounting structure preventing double-counting."""

    PER_LOT_ONLY = "PER_LOT_ONLY"
    FIXED_ONLY = "FIXED_ONLY"
    PER_LOT_PLUS_TOPUP = "PER_LOT_PLUS_TOPUP"


class SwapSource(StrEnum):
    """Provenance tag for swap holding-cost allowances."""

    BROKER_SWAP_TABLE = "BROKER_SWAP_TABLE"
    ZERO_CONFIRMED_INTRADAY_OR_SWAP_FREE = "ZERO_CONFIRMED_INTRADAY_OR_SWAP_FREE"
    UNKNOWN = "UNKNOWN"


class ExecUncertaintySource(StrEnum):
    """Provenance tag for execution uncertainty buffers."""

    GOVERNED_POLICY_DEFAULT = "GOVERNED_POLICY_DEFAULT"
    EMPIRICAL_EXECUTION_VARIANCE = "EMPIRICAL_EXECUTION_VARIANCE"
    BROKER_SLIPPAGE_SURCHARGE = "BROKER_SLIPPAGE_SURCHARGE"
    ZERO_WAIVED_BY_POLICY = "ZERO_WAIVED_BY_POLICY"
    UNKNOWN = "UNKNOWN"


class FixedOrderCostCategory(StrEnum):
    """Allowed ticket-level fixed order cost categories (outside per-lot term)."""

    TICKET_MIN_COMMISSION_TOPUP = "TICKET_MIN_COMMISSION_TOPUP"
    TICKET_FLAT_BROKER_FEE = "TICKET_FLAT_BROKER_FEE"
    REGULATORY_STAMP_FEE = "REGULATORY_STAMP_FEE"
    CLEARING_FLAT_FEE = "CLEARING_FLAT_FEE"
    NONE_CONFIRMED_ZERO = "NONE_CONFIRMED_ZERO"


class FixedCostSource(StrEnum):
    """Provenance tag for ticket-level fixed order cost items."""

    BROKER_FEE_SCHEDULE = "BROKER_FEE_SCHEDULE"
    MT5_ORDER_FEE_SPEC = "MT5_ORDER_FEE_SPEC"
    ZERO_CONFIRMED_NO_FIXED_FEE = "ZERO_CONFIRMED_NO_FIXED_FEE"
    UNKNOWN = "UNKNOWN"


class SlippageSource(StrEnum):
    """Provenance tag for slippage buffer estimates."""

    EMPIRICAL_DEMO = "EMPIRICAL_DEMO"
    ENGINEERING_DEFAULT = "ENGINEERING DEFAULT"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    UNKNOWN = "UNKNOWN"


class SlippageFallbackMode(StrEnum):
    """Explicit policy when sample count is below min_slippage_samples."""

    CONSERVATIVE_DEFAULT = "CONSERVATIVE_DEFAULT"
    REJECT_INSUFFICIENT_DATA = "REJECT_INSUFFICIENT_DATA"


class RejectionCategory(StrEnum):
    """Official rejection classification categories (F-033)."""

    POLICY_CLOCK = "POLICY_CLOCK"
    INVALID_INPUT = "INVALID_INPUT"
    BROKER_CONSTRAINT = "BROKER_CONSTRAINT"
    RISK_LIMIT = "RISK_LIMIT"
    MARGIN_CONSTRAINT = "MARGIN_CONSTRAINT"
    AUTH = "AUTH"


class RiskRejectionCode(StrEnum):
    """Exact 43-member official AFTS rejection code enum (36 REJECT_* + 7 ERR_*)."""

    # 36 REJECT_* codes (P01..P28)
    REJECT_POLICY_INTEGRITY_FAILED = "REJECT_POLICY_INTEGRITY_FAILED"
    REJECT_SCHEMA_VERSION_MISMATCH = "REJECT_SCHEMA_VERSION_MISMATCH"
    REJECT_CLOCK_UNAVAILABLE = "REJECT_CLOCK_UNAVAILABLE"
    REJECT_CLOCK_SKEW = "REJECT_CLOCK_SKEW"
    REJECT_INVALID_TIMESTAMP = "REJECT_INVALID_TIMESTAMP"
    REJECT_INVALID_BROKER_SPEC = "REJECT_INVALID_BROKER_SPEC"
    REJECT_UNSUPPORTED_MARGIN_MODE = "REJECT_UNSUPPORTED_MARGIN_MODE"
    REJECT_INVALID_CURRENCY = "REJECT_INVALID_CURRENCY"
    REJECT_NON_MONETARY_UNIT = "REJECT_NON_MONETARY_UNIT"
    REJECT_UNSUPPORTED_CURRENCY = "REJECT_UNSUPPORTED_CURRENCY"
    REJECT_CURRENCY_MISMATCH = "REJECT_CURRENCY_MISMATCH"
    REJECT_INVALID_SPEC = "REJECT_INVALID_SPEC"
    REJECT_FUTURE_TIMESTAMP = "REJECT_FUTURE_TIMESTAMP"
    REJECT_STALE_BROKER_SPEC = "REJECT_STALE_BROKER_SPEC"
    REJECT_STALE_FX_QUOTE = "REJECT_STALE_FX_QUOTE"
    REJECT_STALE_COST_PROVENANCE = "REJECT_STALE_COST_PROVENANCE"
    REJECT_STALE_DATA = "REJECT_STALE_DATA"
    REJECT_UNKNOWN_COST = "REJECT_UNKNOWN_COST"
    REJECT_DUPLICATE_COST_COMPONENT = "REJECT_DUPLICATE_COST_COMPONENT"
    REJECT_SPREAD_DOUBLE_COUNT = "REJECT_SPREAD_DOUBLE_COUNT"
    REJECT_UNVERIFIED_ZERO_SPREAD = "REJECT_UNVERIFIED_ZERO_SPREAD"
    REJECT_DUPLICATE_FX_QUOTE = "REJECT_DUPLICATE_FX_QUOTE"
    REJECT_CONFLICTING_FX_QUOTE = "REJECT_CONFLICTING_FX_QUOTE"
    REJECT_FX_BROKER_BINDING_MISMATCH = "REJECT_FX_BROKER_BINDING_MISMATCH"
    REJECT_AMBIGUOUS_FX_QUOTE = "REJECT_AMBIGUOUS_FX_QUOTE"
    REJECT_INVALID_FX_QUOTE = "REJECT_INVALID_FX_QUOTE"
    REJECT_PORTFOLIO_CAP = "REJECT_PORTFOLIO_CAP"
    REJECT_FIXED_LOT_REQUIRED = "REJECT_FIXED_LOT_REQUIRED"
    REJECT_FIXED_LOT_BELOW_MIN = "REJECT_FIXED_LOT_BELOW_MIN"
    REJECT_FIXED_LOT_ABOVE_LIMIT = "REJECT_FIXED_LOT_ABOVE_LIMIT"
    REJECT_FIXED_LOT_OFF_LADDER = "REJECT_FIXED_LOT_OFF_LADDER"
    REJECT_LOT_001 = "REJECT_LOT_001"
    REJECT_FIXED_LOT_OVER_BUDGET = "REJECT_FIXED_LOT_OVER_BUDGET"
    REJECT_MARGIN = "REJECT_MARGIN"
    REJECT_SLIPPAGE_INSUFFICIENT_DATA = "REJECT_SLIPPAGE_INSUFFICIENT_DATA"
    REJECT_SLIPPAGE_TOLERANCE = "REJECT_SLIPPAGE_TOLERANCE"

    # 7 ERR_* codes reserved for P7/P8 authorization layer (P29 — out of Batch 1)
    ERR_MISSING_RISK_AUTH = "ERR_MISSING_RISK_AUTH"
    ERR_AUTH_EXPIRED = "ERR_AUTH_EXPIRED"
    ERR_AUTH_REPLAY = "ERR_AUTH_REPLAY"
    ERR_AUTH_STALE_BROKER_SPEC = "ERR_AUTH_STALE_BROKER_SPEC"
    ERR_AUTH_STALE_MANDATE = "ERR_AUTH_STALE_MANDATE"
    ERR_AUTH_STALE_DATA = "ERR_AUTH_STALE_DATA"
    ERR_AUTH_PARAM_MISMATCH = "ERR_AUTH_PARAM_MISMATCH"


class RejectionCause(StrEnum):
    """Canonical machine-readable rejection causes disambiguating shared codes (F-033)."""

    POLICY_INTEGRITY_COMPROMISED = "POLICY_INTEGRITY_COMPROMISED"
    SCHEMA_VERSION_MISMATCH = "SCHEMA_VERSION_MISMATCH"
    CLOCK_UNAVAILABLE = "CLOCK_UNAVAILABLE"
    CLOCK_SKEW_EXCEEDED = "CLOCK_SKEW_EXCEEDED"
    INVALID_UTC_TIMESTAMP = "INVALID_UTC_TIMESTAMP"
    BROKER_SPEC_INVALID = "BROKER_SPEC_INVALID"
    MARGIN_MODE_UNSUPPORTED = "MARGIN_MODE_UNSUPPORTED"
    CURRENCY_INVALID_OR_WITHDRAWN = "CURRENCY_INVALID_OR_WITHDRAWN"
    NON_MONETARY_UNIT_FORBIDDEN = "NON_MONETARY_UNIT_FORBIDDEN"
    CURRENCY_NOT_ALLOWED_BY_POLICY = "CURRENCY_NOT_ALLOWED_BY_POLICY"
    CURRENCY_DENOMINATION_MISMATCH = "CURRENCY_DENOMINATION_MISMATCH"

    # REJECT_INVALID_SPEC disambiguators (P12 vs P19)
    INVALID_FINANCIAL_VALUE_TYPE = "INVALID_FINANCIAL_VALUE_TYPE"
    NON_FINITE_OR_MALFORMED_DECIMAL = "NON_FINITE_OR_MALFORMED_DECIMAL"
    SIGN_CONSTRAINT_VIOLATION = "SIGN_CONSTRAINT_VIOLATION"
    FIXED_COST_SUMMARY_OR_ITEM_INVALID = "FIXED_COST_SUMMARY_OR_ITEM_INVALID"
    FIXED_DEMO_LOT_INVALID_VALUE = "FIXED_DEMO_LOT_INVALID_VALUE"

    TIMESTAMP_IN_FUTURE = "TIMESTAMP_IN_FUTURE"
    BROKER_SPEC_STALE = "BROKER_SPEC_STALE"
    FX_QUOTE_STALE = "FX_QUOTE_STALE"
    COST_PROVENANCE_STALE = "COST_PROVENANCE_STALE"
    DATA_STALE = "DATA_STALE"
    COST_SOURCE_UNKNOWN = "COST_SOURCE_UNKNOWN"
    COST_COMPONENT_DUPLICATED = "COST_COMPONENT_DUPLICATED"
    SPREAD_DOUBLE_COUNTED = "SPREAD_DOUBLE_COUNTED"
    ZERO_SPREAD_UNVERIFIED = "ZERO_SPREAD_UNVERIFIED"
    FX_QUOTE_ID_DUPLICATED = "FX_QUOTE_ID_DUPLICATED"
    FX_QUOTE_CONFLICT = "FX_QUOTE_CONFLICT"
    FX_BROKER_BINDING_MISMATCH = "FX_BROKER_BINDING_MISMATCH"
    FX_QUOTE_AMBIGUOUS_TIE = "FX_QUOTE_AMBIGUOUS_TIE"
    FX_QUOTE_INVALID_OR_MISSING = "FX_QUOTE_INVALID_OR_MISSING"
    EFFECTIVE_MAX_RISK_NOT_ABOVE_FIXED_COSTS = "EFFECTIVE_MAX_RISK_NOT_ABOVE_FIXED_COSTS"
    FIXED_DEMO_LOT_MISSING = "FIXED_DEMO_LOT_MISSING"
    FIXED_DEMO_LOT_BELOW_VOLUME_MIN = "FIXED_DEMO_LOT_BELOW_VOLUME_MIN"
    FIXED_DEMO_LOT_ABOVE_LIMIT = "FIXED_DEMO_LOT_ABOVE_LIMIT"
    FIXED_DEMO_LOT_OFF_LADDER = "FIXED_DEMO_LOT_OFF_LADDER"

    # REJECT_LOT_001 disambiguators (P23, P24, P26)
    BROKER_CAP_BELOW_VOLUME_MIN = "BROKER_CAP_BELOW_VOLUME_MIN"
    TARGET_RISK_NOT_ABOVE_FIXED_COSTS = "TARGET_RISK_NOT_ABOVE_FIXED_COSTS"
    TARGET_VOLUME_BELOW_VOLUME_MIN = "TARGET_VOLUME_BELOW_VOLUME_MIN"
    RISK_VOLUME_BELOW_VOLUME_MIN = "RISK_VOLUME_BELOW_VOLUME_MIN"

    FIXED_DEMO_LOT_RISK_EXCEEDS_BUDGET = "FIXED_DEMO_LOT_RISK_EXCEEDS_BUDGET"
    MARGIN_INSUFFICIENT = "MARGIN_INSUFFICIENT"
    SLIPPAGE_SAMPLES_INSUFFICIENT = "SLIPPAGE_SAMPLES_INSUFFICIENT"
    SLIPPAGE_EXCEEDS_TOLERANCE = "SLIPPAGE_EXCEEDS_TOLERANCE"


@dataclass(frozen=True, slots=True)
class RejectionDetail:
    """Mandatory deterministic rejection entry (parity key: 5 canonical fields)."""

    priority_rank: int
    code: RiskRejectionCode
    category: RejectionCategory
    cause: RejectionCause
    field_name: str
    message: str

    def sort_key(self) -> tuple[int, str, str, str]:
        return (self.priority_rank, self.code.value, self.cause.value, self.field_name)

    def parity_tuple(self) -> tuple[int, str, str, str, str]:
        return (
            self.priority_rank,
            self.code.value,
            self.category.value,
            self.cause.value,
            self.field_name,
        )


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


def new_id() -> UUID:
    """Generate a UUIDv4 identifier."""
    return uuid4()


def _validate_exact_decimal_string(raw: object) -> tuple[int, int]:
    """Validate strict decimal string grammar and digit/scale bounds."""
    if type(raw) is not str or not EXACT_DECIMAL_RE.fullmatch(raw):
        raise ValueError(f"Invalid exact decimal string: {raw!r}")
    body = raw[1:] if raw[0] in "+-" else raw
    if "." in body:
        int_part, frac_part = body.split(".")
        total_digits = len(int_part) + len(frac_part)
        frac_digits = len(frac_part)
    else:
        total_digits = len(body)
        frac_digits = 0
    if total_digits > MAX_DECIMAL_TOTAL_DIGITS:
        raise ValueError(f"Decimal exceeds max {MAX_DECIMAL_TOTAL_DIGITS} total digits.")
    if frac_digits > MAX_DECIMAL_FRACTIONAL_DIGITS:
        raise ValueError(
            f"Decimal exceeds max {MAX_DECIMAL_FRACTIONAL_DIGITS} fractional digits."
        )
    return total_digits, frac_digits


def _validate_decimal_bounds(dec: Decimal) -> None:
    if type(dec) is not Decimal or not dec.is_finite():
        raise TypeError("Money.amount must be an exact finite Decimal.")
    tup = dec.as_tuple()
    exp = tup.exponent
    if not isinstance(exp, int):
        raise ValueError("Money.amount must have a finite integer exponent.")
    if dec.is_zero():
        if exp > MAX_DECIMAL_TOTAL_DIGITS - 1:
            raise ValueError(f"Decimal exceeds max {MAX_DECIMAL_TOTAL_DIGITS} total digits.")
        frac_digits = max(0, -exp)
        total_digits = 1 + frac_digits
    elif exp >= 0:
        # e.g. Decimal("1E+63") -> 64 digits (valid); Decimal("1E+64") -> 65 digits (rejected)
        int_digits = dec.adjusted() + 1
        frac_digits = 0
        total_digits = int_digits
    else:
        frac_digits = -exp
        int_digits = max(1, dec.adjusted() + 1)
        total_digits = int_digits + frac_digits
    if total_digits > MAX_DECIMAL_TOTAL_DIGITS:
        raise ValueError(f"Decimal exceeds max {MAX_DECIMAL_TOTAL_DIGITS} total digits.")
    if frac_digits > MAX_DECIMAL_FRACTIONAL_DIGITS:
        raise ValueError(
            f"Decimal exceeds max {MAX_DECIMAL_FRACTIONAL_DIGITS} fractional digits."
        )


@dataclass(frozen=True, slots=True)
class Money:
    """Runtime-validated explicitly denominated exact Decimal monetary amount."""

    amount: Decimal
    currency: str

    def __post_init__(self) -> None:
        _validate_decimal_bounds(self.amount)
        if type(self.currency) is not str or not ASCII_CURRENCY_RE.fullmatch(self.currency):
            raise ValueError(f"Invalid ISO currency code format: {self.currency!r}")
        object.__setattr__(self, "currency", self.currency.upper())

    @classmethod
    def from_str(cls, raw_amount: object, raw_currency: object) -> Money:
        """Construct Money strictly from exact decimal string and 3-letter currency."""
        _validate_exact_decimal_string(raw_amount)
        if type(raw_amount) is not str:
            raise TypeError("Money.from_str requires str amount.")
        if type(raw_currency) is not str:
            raise TypeError("Money.from_str requires str currency.")
        return cls(amount=Decimal(raw_amount), currency=raw_currency)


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
