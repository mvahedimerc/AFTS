"""Exact Decimal & arbitrary-precision scaled-integer financial primitives (v2.0.0).

Rules enforced:
- Precision >= 28 significant digits (DECIMAL_PRECISION = 34 for diagnostic context).
- Exact scaled-integer arithmetic (Python int) for FX conversion & volume ladder flooring.
- Reject implicit binary float, bool, None, NaN, sNaN, Infinity, -Infinity, sci notation,
  whitespace padding, underscores, > 64 total digits, or > 36 fractional digits.
- Volume ladder originates strictly at volume_min > 0: V = volume_min + n * volume_step.
- Zero `assert` statements (InternalRiskInvariantError remains active under `python -O`).
- Strict UTC validation requiring `ts.tzinfo is datetime.UTC` (rejects non-UTC zero-offset zones)
  and RFC-3339 trailing `Z` wire strings with up to 6 fractional digits.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_CEILING, ROUND_FLOOR, Context, Decimal, InvalidOperation, localcontext

from core.domain._iso4217_generated import (
    ISO4217_ACTIVE_FIAT_CODES,
    ISO4217_ACTIVE_FUND_CODES,
    ISO4217_NON_CURRENCY_SENTINELS,
    ISO4217_PRECIOUS_METAL_UNITS,
    ISO4217_SUPRANATIONAL_AND_BOND_UNITS,
)
from core.domain.models import (
    ASCII_CURRENCY_RE,
    EXACT_DECIMAL_RE,
    MAX_DECIMAL_FRACTIONAL_DIGITS,
    MAX_DECIMAL_TOTAL_DIGITS,
    FxQuoteOrientation,
    InternalRiskInvariantError,
    RejectionCause,
    RiskRejectionCode,
)

DECIMAL_PRECISION = 34
AFTS_DECIMAL_CONTEXT = Context(prec=DECIMAL_PRECISION)
FX_CONVERTED_OUT_SCALE = 8
STRICT_UTC_STR_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?Z$"
)
EPOCH_UTC = datetime(1970, 1, 1, tzinfo=UTC)

DecimalInput = Decimal | int | str


@dataclass(frozen=True, slots=True)
class ScaledInt:
    """Exact decimal value coeff * 10**(-scale) backed by unbounded Python int."""

    coeff: int
    scale: int


class FinancialMathError(ValueError):
    """Raised when an external financial input violates v2.0.0 safety rules."""

    def __init__(
        self,
        code: RiskRejectionCode,
        message: str,
        *,
        cause: RejectionCause = RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
        field_name: str = "value",
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.cause = cause
        self.field_name = field_name


def parse_scaled_int(value: object, *, field_name: str = "value") -> ScaledInt:
    """Parse exact decimal string or exact Decimal into ScaledInt without rounding."""
    if type(value) is bool:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: boolean is not a valid financial input.",
            cause=RejectionCause.INVALID_FINANCIAL_VALUE_TYPE,
            field_name=field_name,
        )
    if type(value) is float:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: implicit binary float is forbidden.",
            cause=RejectionCause.INVALID_FINANCIAL_VALUE_TYPE,
            field_name=field_name,
        )
    if value is None:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: None is not a valid financial input.",
            cause=RejectionCause.INVALID_FINANCIAL_VALUE_TYPE,
            field_name=field_name,
        )

    if type(value) is Decimal:
        if not value.is_finite():
            raise FinancialMathError(
                RiskRejectionCode.REJECT_INVALID_SPEC,
                f"{field_name}: non-finite Decimal ({value}) is forbidden.",
                cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
                field_name=field_name,
            )
        exp = value.as_tuple().exponent
        if not isinstance(exp, int):
            raise FinancialMathError(
                RiskRejectionCode.REJECT_INVALID_SPEC,
                f"{field_name}: non-finite exponent is forbidden.",
                cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
                field_name=field_name,
            )
        if value.is_zero():
            if exp > MAX_DECIMAL_TOTAL_DIGITS - 1:
                raise FinancialMathError(
                    RiskRejectionCode.REJECT_INVALID_SPEC,
                    f"{field_name}: exceeds max {MAX_DECIMAL_TOTAL_DIGITS} total digits.",
                    cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
                    field_name=field_name,
                )
            est_frac = max(0, -exp)
            est_total = 1 + est_frac
        elif exp >= 0:
            est_frac = 0
            est_total = value.adjusted() + 1
        else:
            est_frac = -exp
            est_total = max(1, value.adjusted() + 1) + est_frac
        if est_total > MAX_DECIMAL_TOTAL_DIGITS:
            raise FinancialMathError(
                RiskRejectionCode.REJECT_INVALID_SPEC,
                f"{field_name}: exceeds max {MAX_DECIMAL_TOTAL_DIGITS} total digits.",
                cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
                field_name=field_name,
            )
        if est_frac > MAX_DECIMAL_FRACTIONAL_DIGITS:
            raise FinancialMathError(
                RiskRejectionCode.REJECT_INVALID_SPEC,
                f"{field_name}: exceeds max {MAX_DECIMAL_FRACTIONAL_DIGITS} fractional digits.",
                cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
                field_name=field_name,
            )
        raw = format(value, "f")
    elif type(value) is str:
        raw = value
    else:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: unsupported type {type(value).__name__}.",
            cause=RejectionCause.INVALID_FINANCIAL_VALUE_TYPE,
            field_name=field_name,
        )

    if not EXACT_DECIMAL_RE.fullmatch(raw):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: malformed decimal string {raw!r}.",
            cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
            field_name=field_name,
        )

    neg = raw.startswith("-")
    body = raw[1:] if raw[0] in "+-" else raw
    if "." in body:
        int_part, frac_part = body.split(".")
        total_digits = len(int_part) + len(frac_part)
        scale = len(frac_part)
        digits = int_part + frac_part
    else:
        total_digits = len(body)
        scale = 0
        digits = body

    if total_digits > MAX_DECIMAL_TOTAL_DIGITS:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: exceeds max {MAX_DECIMAL_TOTAL_DIGITS} total digits.",
            cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
            field_name=field_name,
        )
    if scale > MAX_DECIMAL_FRACTIONAL_DIGITS:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: exceeds max {MAX_DECIMAL_FRACTIONAL_DIGITS} fractional digits.",
            cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
            field_name=field_name,
        )

    coeff = int(digits)
    if coeff == 0:
        return ScaledInt(coeff=0, scale=0)
    return ScaledInt(coeff=-coeff if neg else coeff, scale=scale)


def scaled_to_decimal(val: ScaledInt) -> Decimal:
    """Convert ScaledInt to Decimal without rounding."""
    if val.coeff == 0:
        return Decimal(0).scaleb(-val.scale) if val.scale > 0 else Decimal(0)
    return Decimal(val.coeff).scaleb(-val.scale)


def format_scaled_int(val: ScaledInt, min_decimals: int = 0) -> str:
    """Format ScaledInt as plain non-scientific decimal string."""
    coeff = val.coeff
    scale = val.scale
    neg = coeff < 0
    abs_coeff = -coeff if neg else coeff
    digits = str(abs_coeff)
    if scale < min_decimals:
        digits = digits + ("0" * (min_decimals - scale))
        scale = min_decimals
    if scale == 0:
        return ("-" if neg else "") + digits
    padded = digits.zfill(scale + 1)
    return ("-" if neg else "") + padded[:-scale] + "." + padded[-scale:]


def ceil_div_nonneg(num: int, den: int) -> int:
    """Exact ceil(num / den) for non-negative int num and positive int den."""
    if den <= 0:
        raise InternalRiskInvariantError(f"ceil_div_nonneg requires den > 0, got {den}.")
    if num < 0:
        raise InternalRiskInvariantError(f"ceil_div_nonneg requires num >= 0, got {num}.")
    q, r = divmod(num, den)
    return q + (1 if r > 0 else 0)


def scaled_add(a: ScaledInt, b: ScaledInt) -> ScaledInt:
    sc = max(a.scale, b.scale)
    ac = a.coeff * (10 ** (sc - a.scale))
    bc = b.coeff * (10 ** (sc - b.scale))
    return ScaledInt(coeff=ac + bc, scale=sc)


def scaled_sub(a: ScaledInt, b: ScaledInt) -> ScaledInt:
    sc = max(a.scale, b.scale)
    ac = a.coeff * (10 ** (sc - a.scale))
    bc = b.coeff * (10 ** (sc - b.scale))
    return ScaledInt(coeff=ac - bc, scale=sc)


def scaled_mul(a: ScaledInt, b: ScaledInt) -> ScaledInt:
    if a.coeff == 0 or b.coeff == 0:
        return ScaledInt(coeff=0, scale=0)
    return ScaledInt(coeff=a.coeff * b.coeff, scale=a.scale + b.scale)


def scaled_cmp(a: ScaledInt, b: ScaledInt) -> int:
    sc = max(a.scale, b.scale)
    ac = a.coeff * (10 ** (sc - a.scale))
    bc = b.coeff * (10 ** (sc - b.scale))
    if ac < bc:
        return -1
    if ac > bc:
        return 1
    return 0


def scaled_max(a: ScaledInt, b: ScaledInt) -> ScaledInt:
    return a if scaled_cmp(a, b) >= 0 else b


def scaled_min(a: ScaledInt, b: ScaledInt) -> ScaledInt:
    return a if scaled_cmp(a, b) <= 0 else b


def scaled_ceil_to_scale(val: ScaledInt, out_scale: int) -> ScaledInt:
    """Round non-negative ScaledInt upward (ROUND_CEILING) to exact out_scale."""
    if val.coeff < 0:
        raise InternalRiskInvariantError("scaled_ceil_to_scale requires non-negative value.")
    if val.coeff == 0:
        return ScaledInt(coeff=0, scale=out_scale)
    if val.scale <= out_scale:
        return ScaledInt(coeff=val.coeff * (10 ** (out_scale - val.scale)), scale=out_scale)
    factor = 10 ** (val.scale - out_scale)
    return ScaledInt(coeff=ceil_div_nonneg(val.coeff, factor), scale=out_scale)


def fx_convert_direct_ceil(
    amount: object,
    ask_rate: object,
    *,
    out_scale: int = FX_CONVERTED_OUT_SCALE,
    field_name: str = "amount",
) -> ScaledInt:
    """Exact DIRECT FX conversion (amount * ask_rate), ROUND_CEILING to out_scale."""
    a = parse_scaled_int(amount, field_name=field_name)
    r = parse_scaled_int(ask_rate, field_name="ask")
    if a.coeff < 0:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: must be >= 0 for FX conversion.",
            cause=RejectionCause.SIGN_CONSTRAINT_VIOLATION,
            field_name=field_name,
        )
    if r.coeff <= 0:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_FX_QUOTE,
            "FX ask rate must be > 0.",
            cause=RejectionCause.FX_QUOTE_INVALID_OR_MISSING,
            field_name="ask",
        )
    if a.coeff == 0:
        return ScaledInt(coeff=0, scale=out_scale)
    prod = a.coeff * r.coeff
    p_scale = a.scale + r.scale
    if p_scale <= out_scale:
        return ScaledInt(coeff=prod * (10 ** (out_scale - p_scale)), scale=out_scale)
    return ScaledInt(
        coeff=ceil_div_nonneg(prod, 10 ** (p_scale - out_scale)),
        scale=out_scale,
    )


def fx_convert_inverse_ceil(
    amount: object,
    bid_rate: object,
    *,
    out_scale: int = FX_CONVERTED_OUT_SCALE,
    field_name: str = "amount",
) -> ScaledInt:
    """Single-step exact INVERSE FX conversion (amount / bid_rate), ROUND_CEILING to out_scale."""
    a = parse_scaled_int(amount, field_name=field_name)
    b = parse_scaled_int(bid_rate, field_name="bid")
    if a.coeff < 0:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: must be >= 0 for FX conversion.",
            cause=RejectionCause.SIGN_CONSTRAINT_VIOLATION,
            field_name=field_name,
        )
    if b.coeff <= 0:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_FX_QUOTE,
            "FX bid rate must be > 0.",
            cause=RejectionCause.FX_QUOTE_INVALID_OR_MISSING,
            field_name="bid",
        )
    if a.coeff == 0:
        return ScaledInt(coeff=0, scale=out_scale)
    num_exp = b.scale + out_scale
    den_exp = a.scale
    if num_exp >= den_exp:
        num = a.coeff * (10 ** (num_exp - den_exp))
        den = b.coeff
    else:
        num = a.coeff
        den = b.coeff * (10 ** (den_exp - num_exp))
    return ScaledInt(coeff=ceil_div_nonneg(num, den), scale=out_scale)


def convert_currency_ceiling(
    amount: object,
    rate: object,
    orientation: FxQuoteOrientation,
    *,
    out_scale: int = FX_CONVERTED_OUT_SCALE,
    field_name: str = "amount",
) -> ScaledInt:
    """Convert non-negative amount conservatively upward by orientation."""
    if orientation == FxQuoteOrientation.DIRECT:
        return fx_convert_direct_ceil(amount, rate, out_scale=out_scale, field_name=field_name)
    if orientation == FxQuoteOrientation.INVERSE:
        return fx_convert_inverse_ceil(amount, rate, out_scale=out_scale, field_name=field_name)
    raise FinancialMathError(
        RiskRejectionCode.REJECT_INVALID_FX_QUOTE,
        f"Unsupported FX quote orientation: {orientation!r}",
        cause=RejectionCause.FX_QUOTE_INVALID_OR_MISSING,
        field_name="orientation",
    )


def _pow10(exp: int) -> int:
    """Return exact integer 10**exp for non-negative exp (forbids negative exponents)."""
    if exp < 0:
        raise InternalRiskInvariantError(f"Negative decimal scale exponent: {exp}.")
    result = 1
    base = 10
    remaining = exp
    while remaining > 0:
        if remaining & 1:
            result *= base
        base *= base
        remaining >>= 1
    return result


def exact_floor_ladder_steps(
    numerator: ScaledInt,
    denominator: ScaledInt,
    volume_min: ScaledInt,
    volume_step: ScaledInt,
) -> int:
    """Exact floor(((numerator / denominator) - volume_min) / volume_step).

    Uses pure unbounded Python int arithmetic (no intermediate rounded division).
    Returns -1 when numerator/denominator < volume_min.
    """
    if denominator.coeff <= 0:
        raise InternalRiskInvariantError("exact_floor_ladder_steps requires denominator > 0.")
    if volume_min.coeff <= 0:
        raise InternalRiskInvariantError("exact_floor_ladder_steps requires volume_min > 0.")
    if volume_step.coeff <= 0:
        raise InternalRiskInvariantError("exact_floor_ladder_steps requires volume_step > 0.")

    n_i, n_s = numerator.coeff, numerator.scale
    d_i, d_s = denominator.coeff, denominator.scale
    v_i, v_s = volume_min.coeff, volume_min.scale
    s_i, s_s = volume_step.coeff, volume_step.scale

    top = n_i * _pow10(d_s + v_s + s_s) - v_i * d_i * _pow10(n_s + s_s)
    bot = s_i * d_i * _pow10(n_s + v_s)
    if top < 0:
        return -1
    return top // bot


def scaled_is_on_volume_ladder(
    volume: ScaledInt,
    volume_min: ScaledInt,
    volume_step: ScaledInt,
) -> bool:
    """Return True iff volume == volume_min + k * volume_step for integer k >= 0."""
    if volume_min.coeff <= 0 or volume_step.coeff <= 0:
        return False
    if scaled_cmp(volume, volume_min) < 0:
        return False
    diff = scaled_sub(volume, volume_min)
    sc = max(diff.scale, volume_step.scale)
    dc = diff.coeff * _pow10(sc - diff.scale)
    step_c = volume_step.coeff * _pow10(sc - volume_step.scale)
    return (dc % step_c) == 0


def validate_currency_classification(
    raw_currency: object,
    *,
    supported_monetary_currencies: frozenset[str],
    field_name: str,
    allow_active_extension_codes: frozenset[str] = frozenset(),
) -> str:
    """Validate and classify a monetary currency against pinned ISO-4217 registries."""
    if type(raw_currency) is not str or not ASCII_CURRENCY_RE.fullmatch(raw_currency):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_CURRENCY,
            f"{field_name}: invalid currency code format {raw_currency!r}.",
            cause=RejectionCause.CURRENCY_INVALID_OR_WITHDRAWN,
            field_name=field_name,
        )
    code = raw_currency.upper()
    if (
        code in ISO4217_PRECIOUS_METAL_UNITS
        or code in ISO4217_SUPRANATIONAL_AND_BOND_UNITS
        or code in ISO4217_NON_CURRENCY_SENTINELS
    ):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_NON_MONETARY_UNIT,
            f"{field_name}: {code} is a non-monetary unit and forbidden in monetary fields.",
            cause=RejectionCause.NON_MONETARY_UNIT_FORBIDDEN,
            field_name=field_name,
        )
    if code in allow_active_extension_codes:
        return code
    if code not in ISO4217_ACTIVE_FIAT_CODES and code not in ISO4217_ACTIVE_FUND_CODES:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_CURRENCY,
            f"{field_name}: {code} is not an active ISO-4217 currency or authorized extension.",
            cause=RejectionCause.CURRENCY_INVALID_OR_WITHDRAWN,
            field_name=field_name,
        )
    if code not in supported_monetary_currencies:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_UNSUPPORTED_CURRENCY,
            f"{field_name}: {code} is ISO-valid but not enabled by governance policy.",
            cause=RejectionCause.CURRENCY_NOT_ALLOWED_BY_POLICY,
            field_name=field_name,
        )
    return code


def validate_utc_datetime(ts: object, *, field_name: str) -> int:
    """Strictly require exact datetime.UTC identity and return UTC epoch microseconds."""
    if type(ts) is not datetime:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
            f"{field_name}: expected exact datetime instance, got {type(ts).__name__}.",
            cause=RejectionCause.INVALID_UTC_TIMESTAMP,
            field_name=field_name,
        )
    if ts.tzinfo is not UTC:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
            f"{field_name}: tzinfo must be exact datetime.UTC (non-UTC zero-offset rejected).",
            cause=RejectionCause.INVALID_UTC_TIMESTAMP,
            field_name=field_name,
        )
    if ts.utcoffset() != timedelta(0) or ts.dst() not in (None, timedelta(0)):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
            f"{field_name}: timestamp offset/DST must be strictly UTC zero.",
            cause=RejectionCause.INVALID_UTC_TIMESTAMP,
            field_name=field_name,
        )
    if ts.tzname() != "UTC":
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
            f"{field_name}: tzname must be exactly 'UTC'.",
            cause=RejectionCause.INVALID_UTC_TIMESTAMP,
            field_name=field_name,
        )
    delta = ts - EPOCH_UTC
    return ((delta.days * 86_400) + delta.seconds) * 1_000_000 + delta.microseconds


def parse_strict_utc_str(raw: object, *, field_name: str) -> tuple[datetime, int]:
    """Parse strict RFC-3339 trailing-'Z' UTC string (max 6 fractional digits)."""
    if type(raw) is not str:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
            f"{field_name}: expected strict UTC string, got {type(raw).__name__}.",
            cause=RejectionCause.INVALID_UTC_TIMESTAMP,
            field_name=field_name,
        )
    match = STRICT_UTC_STR_RE.fullmatch(raw)
    if match is None:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
            f"{field_name}: invalid strict UTC format {raw!r} (trailing 'Z', max 6 frac digits).",
            cause=RejectionCause.INVALID_UTC_TIMESTAMP,
            field_name=field_name,
        )
    year, month, day, hour, minute, second, frac = match.groups()
    micro = int((frac or "").ljust(6, "0"))
    try:
        dt = datetime(
            int(year),
            int(month),
            int(day),
            int(hour),
            int(minute),
            int(second),
            micro,
            tzinfo=UTC,
        )
    except ValueError as exc:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
            f"{field_name}: calendar-invalid UTC timestamp {raw!r}.",
            cause=RejectionCause.INVALID_UTC_TIMESTAMP,
            field_name=field_name,
        ) from exc
    return dt, validate_utc_datetime(dt, field_name=field_name)


def format_utc_rfc3339(ts: datetime) -> str:
    """Format validated datetime.UTC to canonical RFC-3339 trailing 'Z'."""
    validate_utc_datetime(ts, field_name="timestamp")
    if ts.microsecond == 0:
        return ts.strftime("%Y-%m-%dT%H:%M:%SZ")
    frac = f"{ts.microsecond:06d}".rstrip("0")
    return ts.strftime("%Y-%m-%dT%H:%M:%S") + f".{frac}Z"


# ---------------------------------------------------------------------------
# Phase 1 v1 compatible helpers (retained without `assert` statements)
# ---------------------------------------------------------------------------


def to_decimal(value: object, *, field_name: str = "value") -> Decimal:
    """Convert exact input (Decimal, int, or str) to a finite Decimal."""
    if isinstance(value, bool):
        raise TypeError(f"{field_name}: boolean is not a valid financial input.")
    if isinstance(value, float):
        raise TypeError(
            f"{field_name}: implicit binary float ({value!r}) is forbidden; "
            "pass Decimal or decimal string."
        )
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise FinancialMathError(
                RiskRejectionCode.REJECT_INVALID_SPEC,
                f"{field_name}: empty string is not a valid Decimal.",
                cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
                field_name=field_name,
            )
        try:
            dec = Decimal(stripped)
        except InvalidOperation as exc:
            raise FinancialMathError(
                RiskRejectionCode.REJECT_INVALID_SPEC,
                f"{field_name}: invalid decimal string {value!r}.",
                cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
                field_name=field_name,
            ) from exc
    else:
        raise TypeError(
            f"{field_name}: unsupported type {type(value).__name__}; pass Decimal, int, or str."
        )

    if not dec.is_finite():
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: non-finite Decimal ({dec}) is forbidden.",
            cause=RejectionCause.NON_FINITE_OR_MALFORMED_DECIMAL,
            field_name=field_name,
        )
    return dec


def require_non_negative(value: object, *, field_name: str) -> Decimal:
    dec = to_decimal(value, field_name=field_name)
    if dec < Decimal("0"):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: must be >= 0 (got {dec}).",
            cause=RejectionCause.SIGN_CONSTRAINT_VIOLATION,
            field_name=field_name,
        )
    return dec


def require_positive(value: object, *, field_name: str) -> Decimal:
    dec = to_decimal(value, field_name=field_name)
    if dec <= Decimal("0"):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: must be > 0 (got {dec}).",
            cause=RejectionCause.SIGN_CONSTRAINT_VIOLATION,
            field_name=field_name,
        )
    return dec


def round_cost_ceiling(value: object, quantum: str = "0.01") -> Decimal:
    """Round monetary cost or risk conservatively upward (ROUND_CEILING)."""
    dec = require_non_negative(value, field_name="cost")
    q = to_decimal(quantum, field_name="quantum")
    with localcontext(AFTS_DECIMAL_CONTEXT):
        return dec.quantize(q, rounding=ROUND_CEILING)


def round_value_floor(value: object, quantum: str = "0.01") -> Decimal:
    """Round volume/reduction quantity conservatively downward (ROUND_FLOOR)."""
    dec = require_non_negative(value, field_name="value")
    q = to_decimal(quantum, field_name="quantum")
    with localcontext(AFTS_DECIMAL_CONTEXT):
        return dec.quantize(q, rounding=ROUND_FLOOR)


def decimal_places(value: Decimal) -> int:
    """Return exact decimal places for display without hardcoded .toFixed(2)."""
    normalized = value.normalize()
    exponent = normalized.as_tuple().exponent
    if not isinstance(exponent, int):
        return 0
    return max(0, -exponent)


def format_exact(value: Decimal, min_decimals: int = 0) -> str:
    """Format Decimal cleanly without scientific notation."""
    _sign, _digits, exp = value.normalize().as_tuple()
    if not isinstance(exp, int):
        raise ValueError("Cannot format non-finite Decimal.")
    places = max(min_decimals, -exp)
    q = Decimal(10) ** (-places)
    return f"{value.quantize(q):f}"


def is_on_volume_ladder(
    volume: DecimalInput,
    volume_min: DecimalInput,
    volume_step: DecimalInput,
) -> bool:
    """Return True iff volume == volume_min + n * volume_step for integer n >= 0."""
    v = require_non_negative(volume, field_name="volume")
    vmin = require_non_negative(volume_min, field_name="volume_min")
    step = require_positive(volume_step, field_name="volume_step")
    if v < vmin:
        return False
    with localcontext(AFTS_DECIMAL_CONTEXT):
        offset = v - vmin
        remainder = offset % step
        return remainder == Decimal("0")


def floor_to_volume_ladder(
    upper_bound: DecimalInput,
    volume_min: DecimalInput,
    volume_step: DecimalInput,
) -> Decimal:
    """Floor upper_bound onto {volume_min + n * volume_step | n >= 0}."""
    ub = to_decimal(upper_bound, field_name="upper_bound")
    vmin = require_non_negative(volume_min, field_name="volume_min")
    step = require_positive(volume_step, field_name="volume_step")
    if ub < vmin:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_LOT_001,
            f"Upper bound {ub} is strictly below volume_min {vmin}; upward rounding forbidden.",
            cause=RejectionCause.RISK_VOLUME_BELOW_VOLUME_MIN,
            field_name="upper_bound",
        )
    ub_s = parse_scaled_int(ub, field_name="upper_bound")
    vmin_s = parse_scaled_int(vmin, field_name="volume_min")
    step_s = parse_scaled_int(step, field_name="volume_step")
    if vmin_s.coeff == 0:
        with localcontext(AFTS_DECIMAL_CONTEXT):
            n_dec = (ub / step).to_integral_value(rounding=ROUND_FLOOR)
            candidate = n_dec * step
            if candidate > ub:
                candidate -= step
    else:
        n = exact_floor_ladder_steps(ub_s, ScaledInt(1, 0), vmin_s, step_s)
        if n < 0:
            raise FinancialMathError(
                RiskRejectionCode.REJECT_LOT_001,
                f"No valid ladder volume <= {ub} starting at {vmin}.",
                cause=RejectionCause.RISK_VOLUME_BELOW_VOLUME_MIN,
                field_name="upper_bound",
            )
        candidate = scaled_to_decimal(
            scaled_add(vmin_s, scaled_mul(ScaledInt(n, 0), step_s))
        )
    scale = max(decimal_places(vmin), decimal_places(step))
    quantum = Decimal(10) ** (-scale)
    result = candidate.quantize(quantum)
    if (result - vmin) % step != Decimal("0"):
        raise InternalRiskInvariantError("floor_to_volume_ladder produced off-ladder result.")
    if result > ub:
        raise InternalRiskInvariantError("floor_to_volume_ladder exceeded upper_bound.")
    return result


def convert_to_account_currency_ceiling(
    amount_in_profit_ccy: DecimalInput,
    fx_rate_to_account: DecimalInput,
) -> Decimal:
    """Convert quote/profit-currency risk amount to account currency (ROUND_CEILING)."""
    amount = require_non_negative(amount_in_profit_ccy, field_name="amount_in_profit_ccy")
    rate = require_positive(fx_rate_to_account, field_name="fx_rate_to_account")
    scaled = fx_convert_direct_ceil(amount, rate, out_scale=FX_CONVERTED_OUT_SCALE)
    return scaled_to_decimal(scaled)
