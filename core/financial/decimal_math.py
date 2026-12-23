"""Reusable Decimal financial primitives with strict precision & conservative rounding.

Rules enforced:
- Precision >= 28 significant digits (explicit decimal.Context).
- Reject implicit binary float for financial inputs (TypeError).
- Reject bool, None, NaN, Infinity, -Infinity, empty or malformed strings.
- Volume ladder originates strictly at volume_min: V = volume_min + n * volume_step.
- Volumes ALWAYS round downward (ROUND_FLOOR); never round upward to meet volume_min.
- Costs, fees, buffers, and risk ALWAYS round upward (ROUND_CEILING).
"""

from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_FLOOR, Context, Decimal, InvalidOperation, localcontext
from typing import Union

from core.domain.models import RiskRejectionCode

DECIMAL_PRECISION = 34
AFTS_DECIMAL_CONTEXT = Context(prec=DECIMAL_PRECISION)

DecimalInput = Union[Decimal, int, str]


class FinancialMathError(ValueError):
    """Raised when a financial input or invariant violates safety policy."""

    def __init__(self, code: RiskRejectionCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def to_decimal(value: object, *, field_name: str = "value") -> Decimal:
    """Convert an exact input (Decimal, int, or str) to a finite Decimal.

    Explicitly rejects binary float, bool, None, NaN, and Infinity.
    """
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
            )
        try:
            dec = Decimal(stripped)
        except InvalidOperation as exc:
            raise FinancialMathError(
                RiskRejectionCode.REJECT_INVALID_SPEC,
                f"{field_name}: invalid decimal string {value!r}.",
            ) from exc
    else:
        raise TypeError(
            f"{field_name}: unsupported type {type(value).__name__}; pass Decimal, int, or str."
        )

    if not dec.is_finite():
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: non-finite Decimal ({dec}) is forbidden.",
        )
    return dec


def require_non_negative(value: object, *, field_name: str) -> Decimal:
    dec = to_decimal(value, field_name=field_name)
    if dec < Decimal("0"):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: must be >= 0 (got {dec}).",
        )
    return dec


def require_positive(value: object, *, field_name: str) -> Decimal:
    dec = to_decimal(value, field_name=field_name)
    if dec <= Decimal("0"):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            f"{field_name}: must be > 0 (got {dec}).",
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
    sign, digits, exp = value.normalize().as_tuple()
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
    """Floor upper_bound onto {volume_min + n * volume_step | n >= 0}.

    Never rounds upward. Raises FinancialMathError(REJECT_LOT_001) when
    upper_bound < volume_min.
    """
    ub = to_decimal(upper_bound, field_name="upper_bound")
    vmin = require_non_negative(volume_min, field_name="volume_min")
    step = require_positive(volume_step, field_name="volume_step")

    if ub < vmin:
        raise FinancialMathError(
            RiskRejectionCode.REJECT_LOT_001,
            f"Upper bound {ub} is strictly below volume_min {vmin}; upward rounding forbidden.",
        )

    with localcontext(AFTS_DECIMAL_CONTEXT):
        n = ((ub - vmin) / step).to_integral_value(rounding=ROUND_FLOOR)
        candidate = vmin + (n * step)
        if candidate > ub:
            n -= Decimal("1")
            candidate = vmin + (n * step)
        if candidate < vmin:
            raise FinancialMathError(
                RiskRejectionCode.REJECT_LOT_001,
                f"No valid ladder volume <= {ub} starting at {vmin}.",
            )
        # Preserve step decimal scale (without floating artifacts).
        scale = max(decimal_places(vmin), decimal_places(step))
        quantum = Decimal(10) ** (-scale)
        result = candidate.quantize(quantum)
        assert (result - vmin) % step == Decimal("0")
        assert result <= ub
        return result


def convert_to_account_currency_ceiling(
    amount_in_profit_ccy: DecimalInput,
    fx_rate_to_account: DecimalInput,
) -> Decimal:
    """Convert quote/profit-currency risk amount to account currency (ROUND_CEILING)."""
    amount = require_non_negative(amount_in_profit_ccy, field_name="amount_in_profit_ccy")
    rate = require_positive(fx_rate_to_account, field_name="fx_rate_to_account")
    with localcontext(AFTS_DECIMAL_CONTEXT):
        raw = amount * rate
        # Preserve full precision for intermediate risk calculation.
        return raw.quantize(Decimal("0.00000001"), rounding=ROUND_CEILING)
