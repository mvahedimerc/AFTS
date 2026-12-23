"""Canonical Phase 1 Risk Engine foundation (NO order submission, broker-agnostic).

Implements:
- Three profiles (CAPITAL_PRESERVATION, NORMAL fixed Demo volume, CONTROLLED_GROWTH).
- Zero double-counting cost model tagged with PriceBasis.
- Fixed ticket-level costs strictly outside the per-lot term.
- Conservative slippage buffer estimation policy (empirical Demo percentile or
  explicit ENGINEERING DEFAULT fallback / REJECT_INSUFFICIENT_DATA).
- FX conversion & margin provider Protocol interfaces.
- Fail-closed rejection when any essential broker spec field is UNKNOWN/stale/invalid.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_CEILING, Decimal, localcontext
from typing import Protocol

from core.domain.models import (
    PriceBasis,
    ProfitCalcMode,
    RiskProfile,
    RiskRejectionCode,
    SlippageFallbackMode,
    SlippageSource,
)
from core.financial.decimal_math import (
    AFTS_DECIMAL_CONTEXT,
    FinancialMathError,
    convert_to_account_currency_ceiling,
    floor_to_volume_ladder,
    is_on_volume_ladder,
    require_non_negative,
    require_positive,
    round_cost_ceiling,
)


@dataclass(frozen=True, slots=True)
class ProfileLimits:
    """Engineering defaults per risk profile (ADR-0007)."""

    target_risk_pct: Decimal
    max_risk_pct: Decimal
    open_portfolio_cap_pct: Decimal
    dd_warn_pct: Decimal
    dd_reduce_pct: Decimal
    dd_freeze_pct: Decimal
    dd_hard_stop_pct: Decimal


DEFAULT_PROFILE_LIMITS: dict[RiskProfile, ProfileLimits] = {
    RiskProfile.CAPITAL_PRESERVATION: ProfileLimits(
        target_risk_pct=Decimal("0.0010"),
        max_risk_pct=Decimal("0.0020"),
        open_portfolio_cap_pct=Decimal("0.0050"),
        dd_warn_pct=Decimal("0.020"),
        dd_reduce_pct=Decimal("0.030"),
        dd_freeze_pct=Decimal("0.040"),
        dd_hard_stop_pct=Decimal("0.050"),
    ),
    RiskProfile.NORMAL: ProfileLimits(
        target_risk_pct=Decimal("0.0020"),
        max_risk_pct=Decimal("0.0035"),
        open_portfolio_cap_pct=Decimal("0.0100"),
        dd_warn_pct=Decimal("0.030"),
        dd_reduce_pct=Decimal("0.045"),
        dd_freeze_pct=Decimal("0.060"),
        dd_hard_stop_pct=Decimal("0.070"),
    ),
    RiskProfile.CONTROLLED_GROWTH: ProfileLimits(
        target_risk_pct=Decimal("0.0035"),
        max_risk_pct=Decimal("0.0050"),
        open_portfolio_cap_pct=Decimal("0.0150"),
        dd_warn_pct=Decimal("0.040"),
        dd_reduce_pct=Decimal("0.060"),
        dd_freeze_pct=Decimal("0.080"),
        dd_hard_stop_pct=Decimal("0.100"),
    ),
}


@dataclass(frozen=True, slots=True)
class BrokerSpecSnapshot:
    """Broker instrument specification snapshot (UNKNOWN or stale fails closed)."""

    symbol: str
    account_currency: str
    profit_currency: str
    volume_min: Decimal | None
    volume_max: Decimal | None
    volume_step: Decimal | None
    symbol_volume_limit: Decimal | None
    contract_size: Decimal | None
    tick_size: Decimal | None
    tick_value: Decimal | None
    profit_calc_mode: ProfitCalcMode
    stops_level: Decimal | None
    fx_rate_to_account: Decimal | None
    is_fresh: bool = True
    spec_version: str = "unversioned"


@dataclass(frozen=True, slots=True)
class TradeCostInputs:
    """All cost components separated to guarantee exactly-once accounting."""

    loss_per_lot_at_sl_quote_ccy: Decimal
    entry_spread_adj_per_lot: Decimal
    exit_spread_adj_per_lot: Decimal
    commission_entry_per_lot: Decimal
    commission_exit_per_lot: Decimal
    swap_allowance_per_lot: Decimal
    slippage_buffer_per_lot: Decimal
    exec_uncertainty_buffer_per_lot: Decimal
    fixed_order_costs: Decimal
    margin_per_lot: Decimal
    commission_is_known: bool = True


@dataclass(frozen=True, slots=True)
class SlippagePolicyConfig:
    """Configurable slippage buffer policy (no unvalidated ATR/Stop coefficients)."""

    min_slippage_samples: int = 30
    percentile: Decimal = Decimal("95")
    fallback_mode: SlippageFallbackMode = SlippageFallbackMode.CONSERVATIVE_DEFAULT
    engineering_default_buffer_per_lot: Decimal = Decimal("5.00")
    max_slippage_tolerance_per_lot: Decimal = Decimal("25.00")


@dataclass(frozen=True, slots=True)
class SlippageEstimate:
    """Deterministic slippage estimate with provenance metadata."""

    approved: bool
    buffer_per_lot: Decimal
    source: SlippageSource
    method: str
    sample_count: int
    percentile: Decimal | None
    rejection_code: RiskRejectionCode | None = None
    reason: str | None = None


def estimate_slippage_buffer(
    observed_adverse_slippage_per_lot: Sequence[Decimal],
    policy: SlippagePolicyConfig,
    *,
    is_emergency_exit: bool = False,
) -> SlippageEstimate:
    """Estimate conservative adverse slippage buffer (ROUND_CEILING).

    Never shrinks risk estimate; rejects entries exceeding strategy tolerance.
    Emergency exits are tagged but never indefinitely vetoed by tolerance caps.
    """
    samples = [
        require_non_negative(s, field_name="slippage_sample")
        for s in observed_adverse_slippage_per_lot
    ]
    tolerance = require_non_negative(
        policy.max_slippage_tolerance_per_lot,
        field_name="max_slippage_tolerance_per_lot",
    )

    if len(samples) < policy.min_slippage_samples:
        if (
            policy.fallback_mode == SlippageFallbackMode.REJECT_INSUFFICIENT_DATA
            and not is_emergency_exit
        ):
            return SlippageEstimate(
                approved=False,
                buffer_per_lot=Decimal("0"),
                source=SlippageSource.INSUFFICIENT_DATA,
                method="reject_insufficient_samples",
                sample_count=len(samples),
                percentile=None,
                rejection_code=RiskRejectionCode.REJECT_SLIPPAGE_INSUFFICIENT_DATA,
                reason=(
                    f"Sample count {len(samples)} < min_slippage_samples "
                    f"{policy.min_slippage_samples}."
                ),
            )
        fallback = round_cost_ceiling(policy.engineering_default_buffer_per_lot)
        if fallback > tolerance and not is_emergency_exit:
            return SlippageEstimate(
                approved=False,
                buffer_per_lot=fallback,
                source=SlippageSource.ENGINEERING_DEFAULT,
                method="engineering_default_fallback",
                sample_count=len(samples),
                percentile=None,
                rejection_code=RiskRejectionCode.REJECT_SLIPPAGE_TOLERANCE,
                reason=f"ENGINEERING DEFAULT buffer {fallback} exceeds tolerance {tolerance}.",
            )
        return SlippageEstimate(
            approved=True,
            buffer_per_lot=fallback,
            source=SlippageSource.ENGINEERING_DEFAULT,
            method="engineering_default_fallback",
            sample_count=len(samples),
            percentile=None,
        )

    ordered = sorted(samples)
    pct = require_positive(policy.percentile, field_name="percentile")
    if pct > Decimal("100"):
        raise FinancialMathError(
            RiskRejectionCode.REJECT_INVALID_SPEC,
            "percentile must be <= 100.",
        )
    with localcontext(AFTS_DECIMAL_CONTEXT):
        rank_raw = (pct / Decimal("100")) * Decimal(len(ordered))
        idx = int(rank_raw.to_integral_value(rounding=ROUND_CEILING)) - 1
        idx = max(0, min(len(ordered) - 1, idx))
        estimate = round_cost_ceiling(ordered[idx])

    if estimate > tolerance and not is_emergency_exit:
        return SlippageEstimate(
            approved=False,
            buffer_per_lot=estimate,
            source=SlippageSource.EMPIRICAL_DEMO,
            method="empirical_nearest_rank_ceiling",
            sample_count=len(samples),
            percentile=pct,
            rejection_code=RiskRejectionCode.REJECT_SLIPPAGE_TOLERANCE,
            reason=f"Empirical p{pct} slippage {estimate} exceeds tolerance {tolerance}.",
        )

    return SlippageEstimate(
        approved=True,
        buffer_per_lot=estimate,
        source=SlippageSource.EMPIRICAL_DEMO,
        method="empirical_nearest_rank_ceiling",
        sample_count=len(samples),
        percentile=pct,
    )


class FxRateProvider(Protocol):
    """Interface for conservative timestamped FX conversion (implemented in Phase 2/3)."""

    def get_conservative_rate(self, profit_currency: str, account_currency: str) -> Decimal | None:
        ...


class MarginCalculator(Protocol):
    """Interface for broker-accurate margin per lot (implemented in Phase 2/3)."""

    def margin_per_lot(self, spec: BrokerSpecSnapshot) -> Decimal | None:
        ...


@dataclass(frozen=True, slots=True)
class RiskEvaluationRequest:
    """Complete deterministic input for Phase 1 risk sizing & validation."""

    profile: RiskProfile
    equity: Decimal
    open_position_risk: Decimal
    active_reserved_risk: Decimal
    free_margin_after_buffer: Decimal
    price_basis: PriceBasis
    broker_spec: BrokerSpecSnapshot
    costs: TradeCostInputs
    fixed_demo_lot: Decimal | None = None
    profile_limits: ProfileLimits | None = None


@dataclass(frozen=True, slots=True)
class RiskEvaluationResult:
    """Deterministic risk decision (advisory only in Phase 1; never submits orders)."""

    approved: bool
    profile: RiskProfile
    price_basis: PriceBasis
    approved_volume: Decimal | None
    total_risk_account_ccy: Decimal | None
    risk_per_lot_account_ccy: Decimal | None
    required_margin: Decimal | None
    effective_max_risk: Decimal | None
    remaining_portfolio_budget: Decimal | None
    rejection_code: RiskRejectionCode | None = None
    rejection_reason: str | None = None
    authority_tag: str = "PHASE_1_FOUNDATION_ONLY_NO_EXECUTION"


@dataclass(frozen=True, slots=True)
class _ValidatedBrokerSpec:
    volume_min: Decimal
    volume_max: Decimal
    volume_step: Decimal
    symbol_volume_limit: Decimal
    fx_rate_to_account: Decimal


@dataclass(frozen=True, slots=True)
class _BrokerSpecError:
    code: RiskRejectionCode
    reason: str


def _reject(
    req: RiskEvaluationRequest,
    code: RiskRejectionCode,
    reason: str,
    *,
    effective_max_risk: Decimal | None = None,
    remaining_portfolio_budget: Decimal | None = None,
    risk_per_lot: Decimal | None = None,
) -> RiskEvaluationResult:
    return RiskEvaluationResult(
        approved=False,
        profile=req.profile,
        price_basis=req.price_basis,
        approved_volume=None,
        total_risk_account_ccy=None,
        risk_per_lot_account_ccy=risk_per_lot,
        required_margin=None,
        effective_max_risk=effective_max_risk,
        remaining_portfolio_budget=remaining_portfolio_budget,
        rejection_code=code,
        rejection_reason=reason,
    )


def _validate_broker_spec(
    spec: BrokerSpecSnapshot,
) -> _ValidatedBrokerSpec | _BrokerSpecError:
    if not spec.is_fresh:
        return _BrokerSpecError(
            RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
            "Broker spec snapshot is stale.",
        )
    if spec.profit_calc_mode == ProfitCalcMode.UNKNOWN:
        return _BrokerSpecError(
            RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
            "profit_calc_mode is UNKNOWN.",
        )
    required_non_none = {
        "volume_min": spec.volume_min,
        "volume_max": spec.volume_max,
        "volume_step": spec.volume_step,
        "symbol_volume_limit": spec.symbol_volume_limit,
        "contract_size": spec.contract_size,
        "tick_size": spec.tick_size,
        "tick_value": spec.tick_value,
        "stops_level": spec.stops_level,
        "fx_rate_to_account": spec.fx_rate_to_account,
    }
    for name, val in required_non_none.items():
        if val is None:
            return _BrokerSpecError(
                RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
                f"Broker spec field '{name}' is UNKNOWN/missing.",
            )

    assert spec.volume_min is not None
    assert spec.volume_max is not None
    assert spec.volume_step is not None
    assert spec.symbol_volume_limit is not None
    assert spec.contract_size is not None
    assert spec.tick_size is not None
    assert spec.tick_value is not None
    assert spec.stops_level is not None
    assert spec.fx_rate_to_account is not None

    try:
        vmin = require_non_negative(spec.volume_min, field_name="volume_min")
        vmax = require_positive(spec.volume_max, field_name="volume_max")
        step = require_positive(spec.volume_step, field_name="volume_step")
        sym_limit = require_positive(spec.symbol_volume_limit, field_name="symbol_volume_limit")
        require_positive(spec.contract_size, field_name="contract_size")
        require_positive(spec.tick_size, field_name="tick_size")
        require_positive(spec.tick_value, field_name="tick_value")
        require_non_negative(spec.stops_level, field_name="stops_level")
        fx_rate = require_positive(spec.fx_rate_to_account, field_name="fx_rate_to_account")
    except FinancialMathError as exc:
        return _BrokerSpecError(RiskRejectionCode.REJECT_INVALID_BROKER_SPEC, exc.message)

    if vmax < vmin:
        return _BrokerSpecError(
            RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
            "volume_max < volume_min.",
        )
    return _ValidatedBrokerSpec(
        volume_min=vmin,
        volume_max=vmax,
        volume_step=step,
        symbol_volume_limit=sym_limit,
        fx_rate_to_account=fx_rate,
    )


def evaluate_trade_risk(req: RiskEvaluationRequest) -> RiskEvaluationResult:
    """Evaluate position volume and total risk deterministically (fail-closed)."""
    spec_check = _validate_broker_spec(req.broker_spec)
    if isinstance(spec_check, _BrokerSpecError):
        return _reject(req, spec_check.code, spec_check.reason)

    vmin = spec_check.volume_min
    vmax = spec_check.volume_max
    step = spec_check.volume_step
    sym_limit = spec_check.symbol_volume_limit
    fx_rate = spec_check.fx_rate_to_account

    if not req.costs.commission_is_known:
        return _reject(
            req,
            RiskRejectionCode.REJECT_UNKNOWN_COST,
            "Broker commission is UNKNOWN; fail closed.",
        )

    equity = require_positive(req.equity, field_name="equity")
    open_risk = require_non_negative(req.open_position_risk, field_name="open_position_risk")
    reserved_risk = require_non_negative(
        req.active_reserved_risk,
        field_name="active_reserved_risk",
    )
    free_margin = require_non_negative(
        req.free_margin_after_buffer,
        field_name="free_margin_after_buffer",
    )

    loss_sl_quote = require_positive(
        req.costs.loss_per_lot_at_sl_quote_ccy,
        field_name="loss_per_lot_at_sl_quote_ccy",
    )
    entry_spread_adj = require_non_negative(
        req.costs.entry_spread_adj_per_lot,
        field_name="entry_spread_adj_per_lot",
    )
    exit_spread_adj = require_non_negative(
        req.costs.exit_spread_adj_per_lot,
        field_name="exit_spread_adj_per_lot",
    )
    comm_entry = require_non_negative(
        req.costs.commission_entry_per_lot,
        field_name="commission_entry_per_lot",
    )
    comm_exit = require_non_negative(
        req.costs.commission_exit_per_lot,
        field_name="commission_exit_per_lot",
    )
    swap_adj = require_non_negative(
        req.costs.swap_allowance_per_lot,
        field_name="swap_allowance_per_lot",
    )
    slippage_adj = require_non_negative(
        req.costs.slippage_buffer_per_lot,
        field_name="slippage_buffer_per_lot",
    )
    exec_unc = require_non_negative(
        req.costs.exec_uncertainty_buffer_per_lot,
        field_name="exec_uncertainty_buffer_per_lot",
    )
    fixed_costs = require_non_negative(req.costs.fixed_order_costs, field_name="fixed_order_costs")
    margin_per_lot = require_positive(req.costs.margin_per_lot, field_name="margin_per_lot")

    # Zero double-counting guard for EXECUTABLE_PRICE_BASIS.
    if req.price_basis == PriceBasis.EXECUTABLE_PRICE_BASIS and (
        entry_spread_adj > 0 or exit_spread_adj > 0
    ):
        return _reject(
            req,
            RiskRejectionCode.REJECT_SPREAD_DOUBLE_COUNT,
            "EXECUTABLE_PRICE_BASIS already embeds quote spread; spread adjustments must be 0.",
        )

    limits = req.profile_limits or DEFAULT_PROFILE_LIMITS[req.profile]
    loss_sl_acct = convert_to_account_currency_ceiling(loss_sl_quote, fx_rate)

    with localcontext(AFTS_DECIMAL_CONTEXT):
        risk_per_lot = (
            loss_sl_acct
            + entry_spread_adj
            + exit_spread_adj
            + comm_entry
            + comm_exit
            + swap_adj
            + slippage_adj
            + exec_unc
        )
        target_risk = equity * limits.target_risk_pct
        max_risk_per_trade = equity * limits.max_risk_pct
        open_portfolio_cap = equity * limits.open_portfolio_cap_pct
        remaining_budget = max(Decimal("0"), open_portfolio_cap - (open_risk + reserved_risk))
        effective_max_risk = min(max_risk_per_trade, remaining_budget)

        if effective_max_risk <= fixed_costs:
            return _reject(
                req,
                RiskRejectionCode.REJECT_PORTFOLIO_CAP,
                "Remaining portfolio/trade risk budget does not cover fixed order costs.",
                effective_max_risk=round_cost_ceiling(effective_max_risk),
                remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                risk_per_lot=round_cost_ceiling(risk_per_lot),
            )

        max_vol_risk = (effective_max_risk - fixed_costs) / risk_per_lot
        max_vol_margin = free_margin / margin_per_lot
        broker_cap = min(vmax, sym_limit)
        upper_bound = min(broker_cap, max_vol_risk, max_vol_margin)

        if req.profile == RiskProfile.NORMAL:
            if req.fixed_demo_lot is None:
                return _reject(
                    req,
                    RiskRejectionCode.REJECT_FIXED_LOT_REQUIRED,
                    "NORMAL mode requires explicit fixed_demo_lot per Symbol+Strategy+Timeframe.",
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            candidate = require_positive(req.fixed_demo_lot, field_name="fixed_demo_lot")
            if not is_on_volume_ladder(candidate, vmin, step) or candidate > broker_cap:
                return _reject(
                    req,
                    RiskRejectionCode.REJECT_FIXED_LOT_OFF_LADDER,
                    (
                        f"fixed_demo_lot {candidate} is not a valid volume on ladder "
                        f"[{vmin}, {broker_cap}] step {step}."
                    ),
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            total_risk = fixed_costs + (candidate * risk_per_lot)
            req_margin = candidate * margin_per_lot
            if total_risk > effective_max_risk:
                return _reject(
                    req,
                    RiskRejectionCode.REJECT_FIXED_LOT_OVER_BUDGET,
                    (
                        f"fixed_demo_lot risk {total_risk} exceeds "
                        f"effective_max_risk {effective_max_risk}."
                    ),
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            if req_margin > free_margin:
                return _reject(
                    req,
                    RiskRejectionCode.REJECT_MARGIN,
                    f"Required margin {req_margin} exceeds free_margin_after_buffer {free_margin}.",
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
        elif upper_bound < vmin:
            code = (
                RiskRejectionCode.REJECT_MARGIN
                if max_vol_margin < vmin and max_vol_risk >= vmin
                else RiskRejectionCode.REJECT_LOT_001
            )
            return _reject(
                req,
                code,
                (
                    f"Maximum permitted volume {upper_bound} is below volume_min {vmin}; "
                    "upward rounding forbidden."
                ),
                effective_max_risk=round_cost_ceiling(effective_max_risk),
                remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                risk_per_lot=round_cost_ceiling(risk_per_lot),
            )
        elif req.profile == RiskProfile.CAPITAL_PRESERVATION:
            candidate = vmin
            total_risk = fixed_costs + (candidate * risk_per_lot)
            req_margin = candidate * margin_per_lot
        else:
            # CONTROLLED_GROWTH
            if target_risk <= fixed_costs:
                return _reject(
                    req,
                    RiskRejectionCode.REJECT_LOT_001,
                    "Target risk budget does not cover fixed order costs.",
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            target_bound = min(upper_bound, (target_risk - fixed_costs) / risk_per_lot)
            try:
                candidate = floor_to_volume_ladder(target_bound, vmin, step)
            except FinancialMathError as exc:
                return _reject(
                    req,
                    exc.code,
                    exc.message,
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            total_risk = fixed_costs + (candidate * risk_per_lot)
            req_margin = candidate * margin_per_lot

        assert total_risk <= effective_max_risk
        assert req_margin <= free_margin
        assert vmin <= candidate <= broker_cap
        assert is_on_volume_ladder(candidate, vmin, step)

        return RiskEvaluationResult(
            approved=True,
            profile=req.profile,
            price_basis=req.price_basis,
            approved_volume=candidate,
            total_risk_account_ccy=round_cost_ceiling(total_risk),
            risk_per_lot_account_ccy=round_cost_ceiling(risk_per_lot),
            required_margin=round_cost_ceiling(req_margin),
            effective_max_risk=round_cost_ceiling(effective_max_risk),
            remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
        )
