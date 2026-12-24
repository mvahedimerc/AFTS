"""Canonical AFTS Risk Engine (Phase 1 v1 compatibility + Batch 1 Schema v2.0.0).

Batch 1 v2.0.0 enforces:
- F-001: volume_min > 0; NORMAL fixed_demo_lot strictly validated without adjustment.
- F-002: Explicit Money(amount, currency) per field, 7-way FX broker binding, DIRECT ask /
  INVERSE bid single-step exact scaled-integer ceiling (1e-8), no triangulation.
- F-003: Zero spread under MID_OR_SIGNAL_PRICE_BASIS requires fresh authorized confirmation.
- F-024..F-034: Pinned ISO-4217 registries, 8 per-lot components + separate fixed order costs,
  canonical free_margin_after_buffer, exact P01..P29 priority + mandatory cause,
  deeply immutable PolicyGuard snapshot, and evaluation_digest_sha256 binding.
- Zero `assert` statements; internal invariant bugs raise InternalRiskInvariantError.
- Zero order submission, zero MT5 runtime, zero Multi-Worker authorization.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_CEILING, Decimal, localcontext
from typing import Any, Literal, Protocol

from core.domain._iso4217_generated import ISO4217_MINOR_UNITS
from core.domain.models import (
    QUOTE_ID_RE,
    SCHEMA_VERSION_V2,
    CommissionScheduleMode,
    CommissionSource,
    ExecUncertaintySource,
    FixedCostSource,
    FixedOrderCostCategory,
    FxQuoteOrientation,
    InternalRiskInvariantError,
    LossCalculationSource,
    MarginCalcMode,
    MarginCalculationSource,
    Money,
    PriceBasis,
    ProfitCalcMode,
    RejectionCategory,
    RejectionCause,
    RejectionDetail,
    RiskProfile,
    RiskRejectionCode,
    SlippageFallbackMode,
    SlippageSource,
    SpreadCostSource,
    SwapSource,
)
from core.financial.decimal_math import (
    AFTS_DECIMAL_CONTEXT,
    FinancialMathError,
    ScaledInt,
    convert_currency_ceiling,
    convert_to_account_currency_ceiling,
    exact_floor_ladder_steps,
    floor_to_volume_ladder,
    format_scaled_int,
    format_utc_rfc3339,
    is_on_volume_ladder,
    parse_scaled_int,
    require_non_negative,
    require_positive,
    round_cost_ceiling,
    scaled_add,
    scaled_ceil_to_scale,
    scaled_cmp,
    scaled_is_on_volume_ladder,
    scaled_max,
    scaled_min,
    scaled_mul,
    scaled_sub,
    validate_currency_classification,
    validate_utc_datetime,
)
from core.risk.policy import (
    BrokerSymbolMapping,
    PolicyGuard,
    ProfileLimits,
    RiskGovernancePolicyV2,
    get_production_policy_guard,
)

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

# ===========================================================================
# Phase 1 v1 compatible types & functions (retained without `assert`)
# ===========================================================================


@dataclass(frozen=True, slots=True)
class BrokerSpecSnapshot:
    """Legacy Phase 1 v1 broker snapshot (retained for v1 regression compatibility)."""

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
    """Legacy Phase 1 v1 flat cost inputs."""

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
    """Configurable slippage buffer policy (P28 pre-evaluation estimator)."""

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
    """Estimate conservative adverse slippage buffer (ROUND_CEILING; P28 estimator)."""
    samples = [
        require_non_negative(s, field_name="slippage_sample")
        for s in observed_adverse_slippage_per_lot
    ]
    tolerance = require_non_negative(
        policy.max_slippage_tolerance_per_lot,
        field_name="max_slippage_tolerance_per_lot",
    )

    if len(samples) == 0 or len(samples) < policy.min_slippage_samples:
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
                    f"Sample count {len(samples)} insufficient for min_slippage_samples "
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
            cause=RejectionCause.SIGN_CONSTRAINT_VIOLATION,
            field_name="percentile",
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
    """Interface for conservative timestamped FX conversion (Phase 2/3)."""

    def get_conservative_rate(self, profit_currency: str, account_currency: str) -> Decimal | None:
        ...


class MarginCalculator(Protocol):
    """Interface for broker-accurate margin per lot (Phase 2/3)."""

    def margin_per_lot(self, spec: BrokerSpecSnapshot) -> Decimal | None:
        ...


@dataclass(frozen=True, slots=True)
class RiskEvaluationRequest:
    """Legacy Phase 1 v1 risk evaluation request."""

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
    """Legacy Phase 1 v1 risk evaluation result."""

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


def _reject_v1(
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


def _validate_broker_spec_v1(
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

    try:
        vmin = require_positive(spec.volume_min, field_name="volume_min")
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
    """Legacy Phase 1 v1 risk evaluation (retained for regression tests; no asserts)."""
    spec_check = _validate_broker_spec_v1(req.broker_spec)
    if isinstance(spec_check, _BrokerSpecError):
        return _reject_v1(req, spec_check.code, spec_check.reason)

    vmin = spec_check.volume_min
    vmax = spec_check.volume_max
    step = spec_check.volume_step
    sym_limit = spec_check.symbol_volume_limit
    fx_rate = spec_check.fx_rate_to_account

    if not req.costs.commission_is_known:
        return _reject_v1(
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
    free_margin_after_buffer = require_non_negative(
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

    if req.price_basis == PriceBasis.EXECUTABLE_PRICE_BASIS and (
        entry_spread_adj > 0 or exit_spread_adj > 0
    ):
        return _reject_v1(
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
            return _reject_v1(
                req,
                RiskRejectionCode.REJECT_PORTFOLIO_CAP,
                "Remaining portfolio/trade risk budget does not cover fixed order costs.",
                effective_max_risk=round_cost_ceiling(effective_max_risk),
                remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                risk_per_lot=round_cost_ceiling(risk_per_lot),
            )

        max_vol_risk = (effective_max_risk - fixed_costs) / risk_per_lot
        max_vol_margin = free_margin_after_buffer / margin_per_lot
        broker_cap = min(vmax, sym_limit)
        upper_bound = min(broker_cap, max_vol_risk, max_vol_margin)

        if req.profile == RiskProfile.NORMAL:
            if req.fixed_demo_lot is None:
                return _reject_v1(
                    req,
                    RiskRejectionCode.REJECT_FIXED_LOT_REQUIRED,
                    "NORMAL mode requires explicit fixed_demo_lot per Symbol+Strategy+Timeframe.",
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            candidate = require_positive(req.fixed_demo_lot, field_name="fixed_demo_lot")
            if not is_on_volume_ladder(candidate, vmin, step) or candidate > broker_cap:
                return _reject_v1(
                    req,
                    RiskRejectionCode.REJECT_FIXED_LOT_OFF_LADDER,
                    f"fixed_demo_lot {candidate} is off broker ladder.",
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            total_risk = fixed_costs + (candidate * risk_per_lot)
            req_margin = candidate * margin_per_lot
            if total_risk > effective_max_risk:
                return _reject_v1(
                    req,
                    RiskRejectionCode.REJECT_FIXED_LOT_OVER_BUDGET,
                    "fixed_demo_lot risk exceeds effective_max_risk.",
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            if req_margin > free_margin_after_buffer:
                return _reject_v1(
                    req,
                    RiskRejectionCode.REJECT_MARGIN,
                    "Required margin exceeds free_margin_after_buffer.",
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
            return _reject_v1(
                req,
                code,
                "Maximum permitted volume is below volume_min; upward rounding forbidden.",
                effective_max_risk=round_cost_ceiling(effective_max_risk),
                remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                risk_per_lot=round_cost_ceiling(risk_per_lot),
            )
        elif req.profile == RiskProfile.CAPITAL_PRESERVATION:
            candidate = vmin
            total_risk = fixed_costs + (candidate * risk_per_lot)
            req_margin = candidate * margin_per_lot
        else:
            if target_risk <= fixed_costs:
                return _reject_v1(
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
                return _reject_v1(
                    req,
                    exc.code,
                    exc.message,
                    effective_max_risk=round_cost_ceiling(effective_max_risk),
                    remaining_portfolio_budget=round_cost_ceiling(remaining_budget),
                    risk_per_lot=round_cost_ceiling(risk_per_lot),
                )
            total_risk = fixed_costs + (candidate * risk_per_lot)
            req_margin = candidate * margin_per_lot

        if total_risk > effective_max_risk:
            raise InternalRiskInvariantError(
                "v1 invariant violated: total_risk > effective_max_risk"
            )
        if req_margin > free_margin_after_buffer:
            raise InternalRiskInvariantError(
                "v1 invariant violated: req_margin > free_margin_after_buffer"
            )
        if not (vmin <= candidate <= broker_cap):
            raise InternalRiskInvariantError(
                "v1 invariant violated: candidate out of broker bounds"
            )
        if not is_on_volume_ladder(candidate, vmin, step):
            raise InternalRiskInvariantError(
                "v1 invariant violated: candidate off volume ladder"
            )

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


# ===========================================================================
# Batch 1 Schema v2.0.0 Contracts & Authoritative Risk Engine
# ===========================================================================


@dataclass(frozen=True, slots=True)
class TrustedClockSample:
    """Authoritative UTC clock reading with health indicator."""

    utc_now: datetime
    sync_healthy: bool
    source: str


class TrustedClockProvider(Protocol):
    """Protocol providing verified UTC time (fail-closed if unhealthy)."""

    def now(self) -> TrustedClockSample:
        ...


class SystemUtcClockProvider:
    """Default system UTC clock provider (assumes host NTP/Chrony health check)."""

    def __init__(self, *, sync_healthy: bool = True, source: str = "SERVER_OS_UTC") -> None:
        self._sync_healthy = sync_healthy
        self._source = source

    def now(self) -> TrustedClockSample:
        return TrustedClockSample(
            utc_now=datetime.now(UTC),
            sync_healthy=self._sync_healthy,
            source=self._source,
        )


@dataclass(frozen=True, slots=True)
class FxConversionQuoteV2:
    """Explicit broker-bound FX conversion quote (never embedded in BrokerSpecSnapshot)."""

    quote_id: str
    broker_id: str
    broker_symbol: str
    base_currency: str
    counter_currency: str
    mapping_ref: str
    orientation: FxQuoteOrientation
    bid: Decimal
    ask: Decimal
    source: str
    captured_at_utc: datetime


@dataclass(frozen=True, slots=True)
class SelectedFxQuoteAudit:
    """Audit record of the exact FX quote selected for a currency pair."""

    quote_id: str
    source_currency: str
    account_currency: str
    broker_id: str
    broker_symbol: str
    mapping_ref: str
    orientation: FxQuoteOrientation
    selected_side: Literal["ASK", "BID"]
    selected_rate: str
    bid: str
    ask: str
    source: str
    priority_rank: int
    captured_at_utc: str
    converted_items_count: int


@dataclass(frozen=True, slots=True)
class SpreadZeroConfirmation:
    """Mandatory attestation when entry or exit spread is 0 under MID_OR_SIGNAL_PRICE_BASIS."""

    symbol: str
    broker_id: str
    source: str
    reference_id: str
    confirmed_at_utc: datetime


@dataclass(frozen=True, slots=True)
class SpreadAdjustmentProvenance:
    """Provenance record for entry or exit spread adjustment."""

    source: SpreadCostSource
    source_ref: str
    broker_id: str
    symbol: str
    captured_at_utc: datetime
    zero_confirmation: SpreadZeroConfirmation | None = None


@dataclass(frozen=True, slots=True)
class CommissionProvenance:
    """Provenance record for entry or exit commission per lot."""

    source: CommissionSource
    source_ref: str
    broker_id: str
    symbol: str
    captured_at_utc: datetime


@dataclass(frozen=True, slots=True)
class SwapProvenance:
    """Provenance record for swap allowance per lot."""

    source: SwapSource
    source_ref: str
    broker_id: str
    symbol: str
    captured_at_utc: datetime


@dataclass(frozen=True, slots=True)
class SlippageProvenance:
    """Provenance record for slippage buffer per lot."""

    source: SlippageSource
    source_ref: str
    sample_count: int | None
    captured_at_utc: datetime


@dataclass(frozen=True, slots=True)
class ExecUncertaintyProvenance:
    """Provenance record for execution uncertainty buffer per lot."""

    source: ExecUncertaintySource
    source_ref: str
    policy_version: str
    captured_at_utc: datetime
    sample_count: int | None = None


@dataclass(frozen=True, slots=True)
class FixedOrderCostItem:
    """Itemized ticket-level fixed order cost strictly outside per-lot multiplier."""

    item_id: str
    category: FixedOrderCostCategory
    amount: Money
    source: FixedCostSource
    source_ref: str
    broker_id: str
    symbol: str
    captured_at_utc: datetime
    per_lot_overlap_key: str | None = None
    topup_excludes_per_lot_base: bool = False


@dataclass(frozen=True, slots=True)
class BrokerSpecSnapshotV2:
    """Schema v2.0.0 broker instrument snapshot (no dynamic FX quotes inside)."""

    broker_id: str
    symbol: str
    base_asset: str
    quote_currency: str
    account_currency: str
    profit_currency: str
    margin_currency: str
    volume_min: Decimal | None
    volume_max: Decimal | None
    volume_step: Decimal | None
    symbol_volume_limit: Decimal | None
    contract_size: Decimal | None
    tick_size: Decimal | None
    tick_value: Decimal | None
    profit_calc_mode: ProfitCalcMode
    margin_calc_mode: MarginCalcMode
    stops_level: Decimal | None
    captured_at_utc: datetime
    spec_version: str


@dataclass(frozen=True, slots=True)
class TradeCostInputsV2:
    """Schema v2.0.0 eight per-lot cost components + itemized fixed order costs + margin."""

    loss_per_lot_at_sl: Money
    loss_source: LossCalculationSource
    entry_spread_adj_per_lot: Money
    entry_spread_provenance: SpreadAdjustmentProvenance
    exit_spread_adj_per_lot: Money
    exit_spread_provenance: SpreadAdjustmentProvenance
    commission_schedule_mode: CommissionScheduleMode
    commission_entry_per_lot: Money
    commission_entry_provenance: CommissionProvenance
    commission_exit_per_lot: Money
    commission_exit_provenance: CommissionProvenance
    swap_allowance_per_lot: Money
    swap_provenance: SwapProvenance
    slippage_buffer_per_lot: Money
    slippage_provenance: SlippageProvenance
    exec_uncertainty_buffer_per_lot: Money
    exec_uncertainty_provenance: ExecUncertaintyProvenance
    fixed_order_cost_items: tuple[FixedOrderCostItem, ...]
    margin_per_lot: Money
    margin_source: MarginCalculationSource


@dataclass(frozen=True, slots=True)
class RiskEvaluationRequestV2:
    """Schema v2.0.0 deterministic risk evaluation input (no caller policy override)."""

    schema_version: str
    eval_now_utc: datetime
    profile: RiskProfile
    equity: Money
    open_position_risk: Money
    active_reserved_risk: Money
    free_margin_after_buffer: Money
    price_basis: PriceBasis
    broker_spec: BrokerSpecSnapshotV2
    costs: TradeCostInputsV2
    fx_quotes: tuple[FxConversionQuoteV2, ...]
    fixed_demo_lot: Decimal | None = None


@dataclass(frozen=True, slots=True)
class RiskEvaluationResultV2:
    """Schema v2.0.0 deterministic risk result with audit trail and digest binding."""

    approved: bool
    schema_version: str
    authority_tag: Literal[
        "PHASE_1_FOUNDATION_ONLY_NO_EXECUTION",
        "TEST_POLICY_OVERRIDE_NEVER_AUTHORIZE",
    ]
    policy_version: str | None
    policy_content_sha256: str | None
    evaluation_digest_sha256: str | None
    profile: RiskProfile
    price_basis: PriceBasis
    account_currency: str
    minor_units: int | None
    approved_volume: str | None
    risk_per_lot_account_ccy: str | None
    fixed_order_costs_account_ccy: str | None
    total_risk_account_ccy: str | None
    exact_total_risk_account_ccy: str | None
    required_margin_account_ccy: str | None
    target_risk_account_ccy: str | None
    max_risk_per_trade_account_ccy: str | None
    remaining_portfolio_budget_account_ccy: str | None
    effective_max_risk_account_ccy: str | None
    selected_fx_quotes: tuple[SelectedFxQuoteAudit, ...]
    rejection_code: RiskRejectionCode | None
    primary_cause: RejectionCause | None
    rejection_details: tuple[RejectionDetail, ...]


def _canon_money_dict(val: object) -> dict[str, str] | str:
    if type(val) is Money:
        return {"amount": format(val.amount, "f"), "currency": val.currency}
    return str(val)


def _canon_opt_dec(val: Decimal | None) -> str | None:
    if val is None:
        return None
    if type(val) is Decimal and val.is_finite():
        return format(val, "f")
    return str(val)


def _canon_spread_prov(prov: SpreadAdjustmentProvenance) -> dict[str, Any]:
    conf = prov.zero_confirmation
    conf_dict: dict[str, str] | None = None
    if conf is not None:
        conf_dict = {
            "broker_id": conf.broker_id,
            "confirmed_at_utc": format_utc_rfc3339(conf.confirmed_at_utc),
            "reference_id": conf.reference_id,
            "source": conf.source,
            "symbol": conf.symbol,
        }
    return {
        "broker_id": prov.broker_id,
        "captured_at_utc": format_utc_rfc3339(prov.captured_at_utc),
        "source": prov.source.value,
        "source_ref": prov.source_ref,
        "symbol": prov.symbol,
        "zero_confirmation": conf_dict,
    }


def _canon_comm_prov(prov: CommissionProvenance) -> dict[str, str]:
    return {
        "broker_id": prov.broker_id,
        "captured_at_utc": format_utc_rfc3339(prov.captured_at_utc),
        "source": prov.source.value,
        "source_ref": prov.source_ref,
        "symbol": prov.symbol,
    }


def compute_evaluation_digest_sha256(
    req: RiskEvaluationRequestV2,
    result: RiskEvaluationResultV2,
    policy_content_sha256: str,
) -> str:
    """Compute canonical SHA-256 digest binding result to ALL material inputs & snapshot."""
    bs = req.broker_spec
    c = req.costs
    selected_fx_payload = [
        {
            "account_currency": q.account_currency,
            "ask": q.ask,
            "bid": q.bid,
            "broker_id": q.broker_id,
            "broker_symbol": q.broker_symbol,
            "captured_at_utc": q.captured_at_utc,
            "converted_items_count": q.converted_items_count,
            "mapping_ref": q.mapping_ref,
            "orientation": q.orientation.value,
            "priority_rank": q.priority_rank,
            "quote_id": q.quote_id,
            "selected_rate": q.selected_rate,
            "selected_side": q.selected_side,
            "source": q.source,
            "source_currency": q.source_currency,
        }
        for q in result.selected_fx_quotes
    ]
    supplied_fx_payload = sorted(
        [
            {
                "ask": format(q.ask, "f"),
                "base_currency": q.base_currency,
                "bid": format(q.bid, "f"),
                "broker_id": q.broker_id,
                "broker_symbol": q.broker_symbol,
                "captured_at_utc": format_utc_rfc3339(q.captured_at_utc),
                "counter_currency": q.counter_currency,
                "mapping_ref": q.mapping_ref,
                "orientation": q.orientation.value,
                "quote_id": q.quote_id,
                "source": q.source,
            }
            for q in req.fx_quotes
        ],
        key=lambda item: item["quote_id"],
    )
    fixed_items_payload = [
        {
            "amount": _canon_money_dict(item.amount),
            "broker_id": item.broker_id,
            "captured_at_utc": format_utc_rfc3339(item.captured_at_utc),
            "category": item.category.value,
            "item_id": item.item_id,
            "per_lot_overlap_key": item.per_lot_overlap_key,
            "source": item.source.value,
            "source_ref": item.source_ref,
            "symbol": item.symbol,
            "topup_excludes_per_lot_base": item.topup_excludes_per_lot_base,
        }
        for item in c.fixed_order_cost_items
    ]
    payload: dict[str, Any] = {
        "active_reserved_risk": _canon_money_dict(req.active_reserved_risk),
        "approved": result.approved,
        "approved_volume": result.approved_volume,
        "broker_spec": {
            "account_currency": bs.account_currency,
            "base_asset": bs.base_asset,
            "broker_id": bs.broker_id,
            "captured_at_utc": format_utc_rfc3339(bs.captured_at_utc),
            "contract_size": _canon_opt_dec(bs.contract_size),
            "margin_calc_mode": bs.margin_calc_mode.value,
            "margin_currency": bs.margin_currency,
            "profit_calc_mode": bs.profit_calc_mode.value,
            "profit_currency": bs.profit_currency,
            "quote_currency": bs.quote_currency,
            "spec_version": bs.spec_version,
            "stops_level": _canon_opt_dec(bs.stops_level),
            "symbol": bs.symbol,
            "symbol_volume_limit": _canon_opt_dec(bs.symbol_volume_limit),
            "tick_size": _canon_opt_dec(bs.tick_size),
            "tick_value": _canon_opt_dec(bs.tick_value),
            "volume_max": _canon_opt_dec(bs.volume_max),
            "volume_min": _canon_opt_dec(bs.volume_min),
            "volume_step": _canon_opt_dec(bs.volume_step),
        },
        "costs": {
            "commission_entry_per_lot": _canon_money_dict(c.commission_entry_per_lot),
            "commission_entry_provenance": _canon_comm_prov(c.commission_entry_provenance),
            "commission_exit_per_lot": _canon_money_dict(c.commission_exit_per_lot),
            "commission_exit_provenance": _canon_comm_prov(c.commission_exit_provenance),
            "commission_schedule_mode": c.commission_schedule_mode.value,
            "entry_spread_adj_per_lot": _canon_money_dict(c.entry_spread_adj_per_lot),
            "entry_spread_provenance": _canon_spread_prov(c.entry_spread_provenance),
            "exec_uncertainty_buffer_per_lot": _canon_money_dict(
                c.exec_uncertainty_buffer_per_lot
            ),
            "exec_uncertainty_provenance": {
                "captured_at_utc": format_utc_rfc3339(
                    c.exec_uncertainty_provenance.captured_at_utc
                ),
                "policy_version": c.exec_uncertainty_provenance.policy_version,
                "sample_count": c.exec_uncertainty_provenance.sample_count,
                "source": c.exec_uncertainty_provenance.source.value,
                "source_ref": c.exec_uncertainty_provenance.source_ref,
            },
            "exit_spread_adj_per_lot": _canon_money_dict(c.exit_spread_adj_per_lot),
            "exit_spread_provenance": _canon_spread_prov(c.exit_spread_provenance),
            "fixed_order_cost_items": fixed_items_payload,
            "loss_per_lot_at_sl": _canon_money_dict(c.loss_per_lot_at_sl),
            "loss_source": c.loss_source.value,
            "margin_per_lot": _canon_money_dict(c.margin_per_lot),
            "margin_source": c.margin_source.value,
            "slippage_buffer_per_lot": _canon_money_dict(c.slippage_buffer_per_lot),
            "slippage_provenance": {
                "captured_at_utc": format_utc_rfc3339(c.slippage_provenance.captured_at_utc),
                "sample_count": c.slippage_provenance.sample_count,
                "source": c.slippage_provenance.source.value,
                "source_ref": c.slippage_provenance.source_ref,
            },
            "swap_allowance_per_lot": _canon_money_dict(c.swap_allowance_per_lot),
            "swap_provenance": {
                "broker_id": c.swap_provenance.broker_id,
                "captured_at_utc": format_utc_rfc3339(c.swap_provenance.captured_at_utc),
                "source": c.swap_provenance.source.value,
                "source_ref": c.swap_provenance.source_ref,
                "symbol": c.swap_provenance.symbol,
            },
        },
        "equity": _canon_money_dict(req.equity),
        "eval_now_utc": format_utc_rfc3339(req.eval_now_utc),
        "exact_total_risk_account_ccy": result.exact_total_risk_account_ccy,
        "fixed_demo_lot": _canon_opt_dec(req.fixed_demo_lot),
        "free_margin_after_buffer": _canon_money_dict(req.free_margin_after_buffer),
        "fx_quotes": supplied_fx_payload,
        "open_position_risk": _canon_money_dict(req.open_position_risk),
        "policy_content_sha256": policy_content_sha256,
        "policy_version": result.policy_version,
        "price_basis": req.price_basis.value,
        "profile": req.profile.value,
        "required_margin_account_ccy": result.required_margin_account_ccy,
        "schema_version": SCHEMA_VERSION_V2,
        "selected_fx_quotes": selected_fx_payload,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _mk_detail(
    priority_rank: int,
    code: RiskRejectionCode,
    category: RejectionCategory,
    cause: RejectionCause,
    field_name: str,
    message: str,
) -> RejectionDetail:
    return RejectionDetail(
        priority_rank=priority_rank,
        code=code,
        category=category,
        cause=cause,
        field_name=field_name,
        message=message,
    )


def _reject_v2(
    req: RiskEvaluationRequestV2,
    details: list[RejectionDetail],
    *,
    authority_tag: Literal[
        "PHASE_1_FOUNDATION_ONLY_NO_EXECUTION",
        "TEST_POLICY_OVERRIDE_NEVER_AUTHORIZE",
    ],
    policy_version: str | None = None,
    policy_content_sha256: str | None = None,
    minor_units: int | None = None,
    selected_fx_quotes: tuple[SelectedFxQuoteAudit, ...] = (),
) -> RiskEvaluationResultV2:
    if not details:
        raise InternalRiskInvariantError("_reject_v2 called with empty rejection details.")
    ordered = tuple(sorted(details, key=lambda d: d.sort_key()))
    primary = ordered[0]
    acct_ccy = (
        req.broker_spec.account_currency
        if type(req.broker_spec.account_currency) is str
        else "UNKNOWN"
    )
    return RiskEvaluationResultV2(
        approved=False,
        schema_version=SCHEMA_VERSION_V2,
        authority_tag=authority_tag,
        policy_version=policy_version,
        policy_content_sha256=policy_content_sha256,
        evaluation_digest_sha256=None,
        profile=req.profile,
        price_basis=req.price_basis,
        account_currency=acct_ccy,
        minor_units=minor_units,
        approved_volume=None,
        risk_per_lot_account_ccy=None,
        fixed_order_costs_account_ccy=None,
        total_risk_account_ccy=None,
        exact_total_risk_account_ccy=None,
        required_margin_account_ccy=None,
        target_risk_account_ccy=None,
        max_risk_per_trade_account_ccy=None,
        remaining_portfolio_budget_account_ccy=None,
        effective_max_risk_account_ccy=None,
        selected_fx_quotes=selected_fx_quotes,
        rejection_code=primary.code,
        primary_cause=primary.cause,
        rejection_details=ordered,
    )


def _check_freshness(
    ts: object,
    eval_now_us: int,
    max_age_seconds: int,
    *,
    field_name: str,
    stale_code: RiskRejectionCode,
    stale_cause: RejectionCause,
    stale_rank: int,
) -> tuple[int | None, RejectionDetail | None]:
    try:
        ts_us = validate_utc_datetime(ts, field_name=field_name)
    except FinancialMathError as exc:
        return None, _mk_detail(
            50,
            RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
            RejectionCategory.INVALID_INPUT,
            RejectionCause.INVALID_UTC_TIMESTAMP,
            field_name,
            exc.message,
        )
    if ts_us > eval_now_us:
        return ts_us, _mk_detail(
            130,
            RiskRejectionCode.REJECT_FUTURE_TIMESTAMP,
            RejectionCategory.INVALID_INPUT,
            RejectionCause.TIMESTAMP_IN_FUTURE,
            field_name,
            f"{field_name} is in the future relative to eval_now_utc.",
        )
    if (eval_now_us - ts_us) > max_age_seconds * 1_000_000:
        return ts_us, _mk_detail(
            stale_rank,
            stale_code,
            RejectionCategory.INVALID_INPUT,
            stale_cause,
            field_name,
            f"{field_name} exceeded freshness TTL of {max_age_seconds}s.",
        )
    return ts_us, None


def _active_extension_codes(
    policy: RiskGovernancePolicyV2,
    broker_id: str,
    eval_now_us: int,
) -> frozenset[str]:
    active: set[str] = set()
    for ext in policy.currency_extensions:
        if ext.broker_id != broker_id:
            continue
        start_us = validate_utc_datetime(ext.effective_from_utc, field_name="effective_from_utc")
        end_us = validate_utc_datetime(ext.expires_at_utc, field_name="expires_at_utc")
        if start_us <= eval_now_us < end_us:
            active.add(ext.extension_code.upper())
    return frozenset(active)


def _validate_money_field(
    val: object,
    *,
    field_name: str,
    positive: bool,
    policy: RiskGovernancePolicyV2,
    active_ext_codes: frozenset[str],
    expected_currency: str | None = None,
) -> tuple[ScaledInt | None, str | None, list[RejectionDetail]]:
    details: list[RejectionDetail] = []
    if type(val) is not Money:
        details.append(
            _mk_detail(
                120,
                RiskRejectionCode.REJECT_INVALID_SPEC,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.INVALID_FINANCIAL_VALUE_TYPE,
                field_name,
                f"{field_name}: must be runtime-validated Money instance.",
            )
        )
        return None, None, details

    try:
        ccy = validate_currency_classification(
            val.currency,
            supported_monetary_currencies=policy.supported_monetary_currencies,
            field_name=f"{field_name}.currency",
            allow_active_extension_codes=active_ext_codes,
        )
    except FinancialMathError as exc:
        rank_map = {
            RiskRejectionCode.REJECT_INVALID_CURRENCY: 80,
            RiskRejectionCode.REJECT_NON_MONETARY_UNIT: 90,
            RiskRejectionCode.REJECT_UNSUPPORTED_CURRENCY: 100,
        }
        details.append(
            _mk_detail(
                rank_map.get(exc.code, 80),
                exc.code,
                RejectionCategory.INVALID_INPUT,
                exc.cause,
                f"{field_name}.currency",
                exc.message,
            )
        )
        ccy = None

    if ccy is not None and expected_currency is not None and ccy != expected_currency:
        details.append(
            _mk_detail(
                110,
                RiskRejectionCode.REJECT_CURRENCY_MISMATCH,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.CURRENCY_DENOMINATION_MISMATCH,
                f"{field_name}.currency",
                f"{field_name} currency {ccy} != required {expected_currency}.",
            )
        )

    try:
        amt = parse_scaled_int(val.amount, field_name=field_name)
    except FinancialMathError as exc:
        details.append(
            _mk_detail(
                120,
                RiskRejectionCode.REJECT_INVALID_SPEC,
                RejectionCategory.INVALID_INPUT,
                exc.cause,
                field_name,
                exc.message,
            )
        )
        return None, ccy, details

    if (positive and amt.coeff <= 0) or (not positive and amt.coeff < 0):
        op = "> 0" if positive else ">= 0"
        details.append(
            _mk_detail(
                120,
                RiskRejectionCode.REJECT_INVALID_SPEC,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.SIGN_CONSTRAINT_VIOLATION,
                field_name,
                f"{field_name}: must be {op}.",
            )
        )
        return None, ccy, details

    return amt, ccy, details


def _select_fx_quote_for_pair(
    source_ccy: str,
    account_ccy: str,
    req: RiskEvaluationRequestV2,
    policy: RiskGovernancePolicyV2,
    eval_now_us: int,
) -> tuple[FxConversionQuoteV2 | None, int | None, int | None, list[RejectionDetail]]:
    """Select unique authoritative FX quote for (source_ccy, account_ccy) with zero ambiguity."""
    details: list[RejectionDetail] = []
    broker_id = req.broker_spec.broker_id

    mappings_by_key: dict[tuple[str, str], BrokerSymbolMapping] = {
        (m.broker_id, m.mapping_ref): m for m in policy.symbol_mappings
    }
    bound_candidates: list[tuple[int, int, FxConversionQuoteV2]] = []
    saw_binding_mismatch = False
    saw_stale = False
    saw_future = False
    saw_invalid_rate = False

    for q in req.fx_quotes:
        matches_direct = q.base_currency == source_ccy and q.counter_currency == account_ccy
        matches_inverse = q.base_currency == account_ccy and q.counter_currency == source_ccy
        if not (matches_direct or matches_inverse):
            continue

        # 7-way broker binding
        mapping = mappings_by_key.get((q.broker_id, q.mapping_ref))
        if (
            q.broker_id != broker_id
            or mapping is None
            or mapping.broker_symbol != q.broker_symbol
            or mapping.base_currency != q.base_currency
            or mapping.counter_currency != q.counter_currency
            or q.source not in policy.authorized_fx_quote_sources
            or q.source not in mapping.authorized_quote_sources
        ):
            saw_binding_mismatch = True
            details.append(
                _mk_detail(
                    163,
                    RiskRejectionCode.REJECT_FX_BROKER_BINDING_MISMATCH,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.FX_BROKER_BINDING_MISMATCH,
                    f"fx_quotes.{q.quote_id}",
                    f"FX quote {q.quote_id} failed 7-way broker/mapping/source binding.",
                )
            )
            continue

        expected_orient = (
            FxQuoteOrientation.DIRECT if matches_direct else FxQuoteOrientation.INVERSE
        )
        if q.orientation != expected_orient:
            saw_invalid_rate = True
            details.append(
                _mk_detail(
                    165,
                    RiskRejectionCode.REJECT_INVALID_FX_QUOTE,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.FX_QUOTE_INVALID_OR_MISSING,
                    f"fx_quotes.{q.quote_id}.orientation",
                    f"FX quote {q.quote_id} orientation {q.orientation} "
                    f"!= expected {expected_orient}.",
                )
            )
            continue

        try:
            bid_s = parse_scaled_int(q.bid, field_name=f"fx_quotes.{q.quote_id}.bid")
            ask_s = parse_scaled_int(q.ask, field_name=f"fx_quotes.{q.quote_id}.ask")
        except FinancialMathError as exc:
            saw_invalid_rate = True
            details.append(
                _mk_detail(
                    165,
                    RiskRejectionCode.REJECT_INVALID_FX_QUOTE,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.FX_QUOTE_INVALID_OR_MISSING,
                    f"fx_quotes.{q.quote_id}",
                    exc.message,
                )
            )
            continue

        if bid_s.coeff <= 0 or ask_s.coeff <= 0 or scaled_cmp(ask_s, bid_s) < 0:
            saw_invalid_rate = True
            details.append(
                _mk_detail(
                    165,
                    RiskRejectionCode.REJECT_INVALID_FX_QUOTE,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.FX_QUOTE_INVALID_OR_MISSING,
                    f"fx_quotes.{q.quote_id}",
                    f"FX quote {q.quote_id} has non-positive or inverted bid/ask.",
                )
            )
            continue

        ts_us, ts_err = _check_freshness(
            q.captured_at_utc,
            eval_now_us,
            policy.max_fx_quote_age_seconds,
            field_name=f"fx_quotes.{q.quote_id}.captured_at_utc",
            stale_code=RiskRejectionCode.REJECT_STALE_FX_QUOTE,
            stale_cause=RejectionCause.FX_QUOTE_STALE,
            stale_rank=142,
        )
        if ts_err is not None:
            if ts_err.code == RiskRejectionCode.REJECT_FUTURE_TIMESTAMP:
                saw_future = True
            elif ts_err.code == RiskRejectionCode.REJECT_STALE_FX_QUOTE:
                saw_stale = True
            details.append(ts_err)
            continue

        priority_rank = policy.fx_source_priority.index(q.source)
        if ts_us is None:
            raise InternalRiskInvariantError("Validated FX timestamp unexpectedly None.")
        bound_candidates.append((priority_rank, ts_us, q))

    if not bound_candidates:
        if not (saw_binding_mismatch or saw_stale or saw_future or saw_invalid_rate):
            details.append(
                _mk_detail(
                    165,
                    RiskRejectionCode.REJECT_INVALID_FX_QUOTE,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.FX_QUOTE_INVALID_OR_MISSING,
                    f"fx_quotes.{source_ccy}_{account_ccy}",
                    f"Missing direct/inverse FX quote for {source_ccy}->{account_ccy} "
                    "(triangulation forbidden).",
                )
            )
        return None, None, None, details

    # Priority order: lowest priority_rank first, then latest captured_at_utc
    best_priority = min(p for p, _t, _q in bound_candidates)
    top_priority = [(t, q) for p, t, q in bound_candidates if p == best_priority]
    best_ts = max(t for t, _q in top_priority)
    tied = [q for t, q in top_priority if t == best_ts]

    if len(tied) > 1:
        ref = tied[0]
        conflicting = any(
            q.bid != ref.bid
            or q.ask != ref.ask
            or q.orientation != ref.orientation
            or q.broker_symbol != ref.broker_symbol
            or q.mapping_ref != ref.mapping_ref
            for q in tied[1:]
        )
        if conflicting:
            details.append(
                _mk_detail(
                    162,
                    RiskRejectionCode.REJECT_CONFLICTING_FX_QUOTE,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.FX_QUOTE_CONFLICT,
                    f"fx_quotes.{source_ccy}_{account_ccy}",
                    f"Conflicting FX quotes tied on priority={best_priority} "
                    f"and timestamp for {source_ccy}->{account_ccy}.",
                )
            )
        else:
            details.append(
                _mk_detail(
                    164,
                    RiskRejectionCode.REJECT_AMBIGUOUS_FX_QUOTE,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.FX_QUOTE_AMBIGUOUS_TIE,
                    f"fx_quotes.{source_ccy}_{account_ccy}",
                    f"Ambiguous duplicate-tier FX quotes tied on priority={best_priority} "
                    "and timestamp.",
                )
            )
        return None, None, None, details

    return tied[0], best_priority, best_ts, []


def _check_fx_quote_id_uniqueness(
    quotes: tuple[FxConversionQuoteV2, ...],
) -> list[RejectionDetail]:
    details: list[RejectionDetail] = []
    seen: dict[str, FxConversionQuoteV2] = {}
    for q in quotes:
        if type(q.quote_id) is not str or not QUOTE_ID_RE.fullmatch(q.quote_id):
            details.append(
                _mk_detail(
                    165,
                    RiskRejectionCode.REJECT_INVALID_FX_QUOTE,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.FX_QUOTE_INVALID_OR_MISSING,
                    "fx_quotes.quote_id",
                    f"Invalid FX quote_id: {q.quote_id!r}.",
                )
            )
            continue
        prev = seen.get(q.quote_id)
        if prev is not None:
            if prev == q:
                details.append(
                    _mk_detail(
                        161,
                        RiskRejectionCode.REJECT_DUPLICATE_FX_QUOTE,
                        RejectionCategory.INVALID_INPUT,
                        RejectionCause.FX_QUOTE_ID_DUPLICATED,
                        f"fx_quotes.{q.quote_id}",
                        f"Duplicate byte-identical FX quote_id {q.quote_id!r}.",
                    )
                )
            else:
                details.append(
                    _mk_detail(
                        162,
                        RiskRejectionCode.REJECT_CONFLICTING_FX_QUOTE,
                        RejectionCategory.INVALID_INPUT,
                        RejectionCause.FX_QUOTE_CONFLICT,
                        f"fx_quotes.{q.quote_id}",
                        f"Conflicting FX quotes share quote_id {q.quote_id!r}.",
                    )
                )
        else:
            seen[q.quote_id] = q
    return details


def _evaluate_trade_risk_v2_core(
    req: RiskEvaluationRequestV2,
    policy: RiskGovernancePolicyV2,
    policy_content_sha256: str,
    *,
    authority_tag: Literal[
        "PHASE_1_FOUNDATION_ONLY_NO_EXECUTION",
        "TEST_POLICY_OVERRIDE_NEVER_AUTHORIZE",
    ],
    clock_provider: TrustedClockProvider,
) -> RiskEvaluationResultV2:
    # P02 — Schema version gate (exact match; no v1 fallback)
    if req.schema_version != SCHEMA_VERSION_V2:
        return _reject_v2(
            req,
            [
                _mk_detail(
                    20,
                    RiskRejectionCode.REJECT_SCHEMA_VERSION_MISMATCH,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.SCHEMA_VERSION_MISMATCH,
                    "schema_version",
                    f"Unsupported schema_version {req.schema_version!r} "
                    f"(expected {SCHEMA_VERSION_V2!r}).",
                )
            ],
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )

    # P03 — Trusted UTC clock health
    try:
        clock_sample = clock_provider.now()
    except Exception:
        return _reject_v2(
            req,
            [
                _mk_detail(
                    30,
                    RiskRejectionCode.REJECT_CLOCK_UNAVAILABLE,
                    RejectionCategory.POLICY_CLOCK,
                    RejectionCause.CLOCK_UNAVAILABLE,
                    "trusted_clock",
                    "Trusted UTC clock provider is unavailable.",
                )
            ],
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )
    if not clock_sample.sync_healthy:
        return _reject_v2(
            req,
            [
                _mk_detail(
                    30,
                    RiskRejectionCode.REJECT_CLOCK_UNAVAILABLE,
                    RejectionCategory.POLICY_CLOCK,
                    RejectionCause.CLOCK_UNAVAILABLE,
                    "trusted_clock",
                    "Trusted UTC clock synchronization is unhealthy.",
                )
            ],
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )

    # P05 — Strict UTC validation on eval_now_utc and trusted clock
    try:
        trusted_now_us = validate_utc_datetime(
            clock_sample.utc_now, field_name="trusted_clock.utc_now"
        )
        eval_now_us = validate_utc_datetime(req.eval_now_utc, field_name="eval_now_utc")
    except FinancialMathError as exc:
        return _reject_v2(
            req,
            [
                _mk_detail(
                    50,
                    RiskRejectionCode.REJECT_INVALID_TIMESTAMP,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.INVALID_UTC_TIMESTAMP,
                    exc.field_name,
                    exc.message,
                )
            ],
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )

    # P04 — Clock skew check (production authority mode)
    if authority_tag == "PHASE_1_FOUNDATION_ONLY_NO_EXECUTION":
        skew_us = abs(eval_now_us - trusted_now_us)
        if skew_us > policy.max_clock_drift_seconds * 1_000_000:
            return _reject_v2(
                req,
                [
                    _mk_detail(
                        40,
                        RiskRejectionCode.REJECT_CLOCK_SKEW,
                        RejectionCategory.POLICY_CLOCK,
                        RejectionCause.CLOCK_SKEW_EXCEEDED,
                        "eval_now_utc",
                        f"eval_now_utc skew {skew_us}us exceeds max_clock_drift_seconds.",
                    )
                ],
                authority_tag=authority_tag,
                policy_version=policy.policy_version,
                policy_content_sha256=policy_content_sha256,
            )

    # P06 — Broker specification structural validation
    bs = req.broker_spec
    if (
        type(bs.broker_id) is not str
        or not bs.broker_id.strip()
        or type(bs.symbol) is not str
        or not bs.symbol.strip()
        or type(bs.base_asset) is not str
        or not bs.base_asset.strip()
        or type(bs.spec_version) is not str
        or not bs.spec_version.strip()
        or bs.profit_calc_mode == ProfitCalcMode.UNKNOWN
    ):
        return _reject_v2(
            req,
            [
                _mk_detail(
                    60,
                    RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.BROKER_SPEC_INVALID,
                    "broker_spec",
                    "Missing/UNKNOWN broker specification identity or profit_calc_mode.",
                )
            ],
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )

    try:
        vmin = parse_scaled_int(bs.volume_min, field_name="volume_min")
        vmax = parse_scaled_int(bs.volume_max, field_name="volume_max")
        step = parse_scaled_int(bs.volume_step, field_name="volume_step")
        sym_limit = parse_scaled_int(bs.symbol_volume_limit, field_name="symbol_volume_limit")
        c_size = parse_scaled_int(bs.contract_size, field_name="contract_size")
        t_size = parse_scaled_int(bs.tick_size, field_name="tick_size")
        t_val = parse_scaled_int(bs.tick_value, field_name="tick_value")
        stops = parse_scaled_int(bs.stops_level, field_name="stops_level")
    except FinancialMathError as exc:
        return _reject_v2(
            req,
            [
                _mk_detail(
                    60,
                    RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.BROKER_SPEC_INVALID,
                    exc.field_name,
                    exc.message,
                )
            ],
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )

    if (
        vmin.coeff <= 0
        or vmax.coeff <= 0
        or step.coeff <= 0
        or sym_limit.coeff <= 0
        or c_size.coeff <= 0
        or t_size.coeff <= 0
        or t_val.coeff <= 0
        or stops.coeff < 0
        or scaled_cmp(vmax, vmin) < 0
    ):
        return _reject_v2(
            req,
            [
                _mk_detail(
                    60,
                    RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.BROKER_SPEC_INVALID,
                    "broker_spec",
                    "Broker spec volume/contract/tick/stops bounds invalid "
                    "(volume_min > 0 required).",
                )
            ],
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )

    # P07 — Margin mode supported
    if (
        bs.margin_calc_mode == MarginCalcMode.UNKNOWN
        or bs.margin_calc_mode not in policy.supported_margin_modes
    ):
        return _reject_v2(
            req,
            [
                _mk_detail(
                    70,
                    RiskRejectionCode.REJECT_UNSUPPORTED_MARGIN_MODE,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.MARGIN_MODE_UNSUPPORTED,
                    "margin_calc_mode",
                    f"Margin calc mode {bs.margin_calc_mode!r} is not supported by policy.",
                )
            ],
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )

    # P08..P11 — Monetary currency classification (broker_spec currencies)
    active_ext = _active_extension_codes(policy, bs.broker_id, eval_now_us)
    p08_to_p12: list[RejectionDetail] = []

    validated_ccys: dict[str, str] = {}
    for spec_ccy_field in (
        "account_currency",
        "quote_currency",
        "profit_currency",
        "margin_currency",
    ):
        raw_ccy = getattr(bs, spec_ccy_field)
        try:
            validated_ccys[spec_ccy_field] = validate_currency_classification(
                raw_ccy,
                supported_monetary_currencies=policy.supported_monetary_currencies,
                field_name=spec_ccy_field,
                allow_active_extension_codes=active_ext,
            )
        except FinancialMathError as exc:
            rank_map = {
                RiskRejectionCode.REJECT_INVALID_CURRENCY: 80,
                RiskRejectionCode.REJECT_NON_MONETARY_UNIT: 90,
                RiskRejectionCode.REJECT_UNSUPPORTED_CURRENCY: 100,
            }
            p08_to_p12.append(
                _mk_detail(
                    rank_map.get(exc.code, 80),
                    exc.code,
                    RejectionCategory.INVALID_INPUT,
                    exc.cause,
                    spec_ccy_field,
                    exc.message,
                )
            )

    acct_ccy = validated_ccys.get("account_currency")
    profit_ccy = validated_ccys.get("profit_currency")

    # P08..P12 — Account-level Money fields (must match account_currency)
    eq_s, _, eq_errs = _validate_money_field(
        req.equity,
        field_name="equity",
        positive=True,
        policy=policy,
        active_ext_codes=active_ext,
        expected_currency=acct_ccy,
    )
    open_s, _, open_errs = _validate_money_field(
        req.open_position_risk,
        field_name="open_position_risk",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
        expected_currency=acct_ccy,
    )
    res_s, _, res_errs = _validate_money_field(
        req.active_reserved_risk,
        field_name="active_reserved_risk",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
        expected_currency=acct_ccy,
    )
    fm_s, _, fm_errs = _validate_money_field(
        req.free_margin_after_buffer,
        field_name="free_margin_after_buffer",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
        expected_currency=acct_ccy,
    )
    p08_to_p12.extend(eq_errs + open_errs + res_errs + fm_errs)

    # Loss denomination bound to loss_source
    c = req.costs
    expected_loss_ccy: str | None = None
    if c.loss_source == LossCalculationSource.TICK_VALUE_FORMULA:
        expected_loss_ccy = profit_ccy
    elif c.loss_source in (
        LossCalculationSource.MT5_ORDER_CALC_PROFIT,
        LossCalculationSource.MT5_TRADE_TICK_VALUE_ACCT,
    ):
        expected_loss_ccy = acct_ccy

    loss_s, loss_ccy, loss_errs = _validate_money_field(
        c.loss_per_lot_at_sl,
        field_name="loss_per_lot_at_sl",
        positive=True,
        policy=policy,
        active_ext_codes=active_ext,
        expected_currency=expected_loss_ccy,
    )
    spr_in_s, spr_in_ccy, spr_in_errs = _validate_money_field(
        c.entry_spread_adj_per_lot,
        field_name="entry_spread_adj_per_lot",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
    )
    spr_out_s, spr_out_ccy, spr_out_errs = _validate_money_field(
        c.exit_spread_adj_per_lot,
        field_name="exit_spread_adj_per_lot",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
    )
    comm_in_s, comm_in_ccy, comm_in_errs = _validate_money_field(
        c.commission_entry_per_lot,
        field_name="commission_entry_per_lot",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
    )
    comm_out_s, comm_out_ccy, comm_out_errs = _validate_money_field(
        c.commission_exit_per_lot,
        field_name="commission_exit_per_lot",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
    )
    swap_s, swap_ccy, swap_errs = _validate_money_field(
        c.swap_allowance_per_lot,
        field_name="swap_allowance_per_lot",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
    )
    slip_s, slip_ccy, slip_errs = _validate_money_field(
        c.slippage_buffer_per_lot,
        field_name="slippage_buffer_per_lot",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
    )
    exec_s, exec_ccy, exec_errs = _validate_money_field(
        c.exec_uncertainty_buffer_per_lot,
        field_name="exec_uncertainty_buffer_per_lot",
        positive=False,
        policy=policy,
        active_ext_codes=active_ext,
    )
    mrg_s, mrg_ccy, mrg_errs = _validate_money_field(
        c.margin_per_lot,
        field_name="margin_per_lot",
        positive=True,
        policy=policy,
        active_ext_codes=active_ext,
    )
    p08_to_p12.extend(
        loss_errs
        + spr_in_errs
        + spr_out_errs
        + comm_in_errs
        + comm_out_errs
        + swap_errs
        + slip_errs
        + exec_errs
        + mrg_errs
    )

    fixed_items_validated: list[tuple[FixedOrderCostItem, ScaledInt, str]] = []
    has_none_zero_item = False
    for idx, item in enumerate(c.fixed_order_cost_items):
        fi_s, fi_ccy, fi_errs = _validate_money_field(
            item.amount,
            field_name=f"fixed_order_cost_items[{idx}].amount",
            positive=False,
            policy=policy,
            active_ext_codes=active_ext,
        )
        p08_to_p12.extend(fi_errs)
        if item.category == FixedOrderCostCategory.NONE_CONFIRMED_ZERO:
            has_none_zero_item = True
            if fi_s is not None and fi_s.coeff != 0:
                p08_to_p12.append(
                    _mk_detail(
                        120,
                        RiskRejectionCode.REJECT_INVALID_SPEC,
                        RejectionCategory.INVALID_INPUT,
                        RejectionCause.FIXED_COST_SUMMARY_OR_ITEM_INVALID,
                        "fixed_order_cost_items",
                        "NONE_CONFIRMED_ZERO fixed cost item must have amount 0.",
                    )
                )
        if fi_s is not None and fi_ccy is not None:
            fixed_items_validated.append((item, fi_s, fi_ccy))

    if has_none_zero_item and len(c.fixed_order_cost_items) > 1:
        p08_to_p12.append(
            _mk_detail(
                120,
                RiskRejectionCode.REJECT_INVALID_SPEC,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.FIXED_COST_SUMMARY_OR_ITEM_INVALID,
                "fixed_order_cost_items",
                "NONE_CONFIRMED_ZERO cannot be combined with other fixed cost items.",
            )
        )

    if p08_to_p12:
        return _reject_v2(
            req,
            p08_to_p12,
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
        )

    if (
        acct_ccy is None
        or eq_s is None
        or open_s is None
        or res_s is None
        or fm_s is None
        or loss_s is None
        or loss_ccy is None
        or spr_in_s is None
        or spr_in_ccy is None
        or spr_out_s is None
        or spr_out_ccy is None
        or comm_in_s is None
        or comm_in_ccy is None
        or comm_out_s is None
        or comm_out_ccy is None
        or swap_s is None
        or swap_ccy is None
        or slip_s is None
        or slip_ccy is None
        or exec_s is None
        or exec_ccy is None
        or mrg_s is None
        or mrg_ccy is None
    ):
        raise InternalRiskInvariantError("Validated money fields unexpectedly None.")

    minor_units = ISO4217_MINOR_UNITS.get(acct_ccy, 2)

    # P13 & P14 — Freshness checks on broker spec & all cost provenance timestamps
    p13_p14: list[RejectionDetail] = []
    _, bs_ts_err = _check_freshness(
        bs.captured_at_utc,
        eval_now_us,
        policy.max_broker_spec_age_seconds,
        field_name="broker_spec.captured_at_utc",
        stale_code=RiskRejectionCode.REJECT_STALE_BROKER_SPEC,
        stale_cause=RejectionCause.BROKER_SPEC_STALE,
        stale_rank=141,
    )
    if bs_ts_err is not None:
        p13_p14.append(bs_ts_err)

    for prov_name, prov_ts, max_age in (
        (
            "entry_spread_provenance.captured_at_utc",
            c.entry_spread_provenance.captured_at_utc,
            policy.max_spread_age_seconds,
        ),
        (
            "exit_spread_provenance.captured_at_utc",
            c.exit_spread_provenance.captured_at_utc,
            policy.max_spread_age_seconds,
        ),
        (
            "commission_entry_provenance.captured_at_utc",
            c.commission_entry_provenance.captured_at_utc,
            policy.max_cost_age_seconds,
        ),
        (
            "commission_exit_provenance.captured_at_utc",
            c.commission_exit_provenance.captured_at_utc,
            policy.max_cost_age_seconds,
        ),
        (
            "swap_provenance.captured_at_utc",
            c.swap_provenance.captured_at_utc,
            policy.max_cost_age_seconds,
        ),
        (
            "slippage_provenance.captured_at_utc",
            c.slippage_provenance.captured_at_utc,
            policy.max_cost_age_seconds,
        ),
        (
            "exec_uncertainty_provenance.captured_at_utc",
            c.exec_uncertainty_provenance.captured_at_utc,
            policy.max_cost_age_seconds,
        ),
    ):
        _, ts_err = _check_freshness(
            prov_ts,
            eval_now_us,
            max_age,
            field_name=prov_name,
            stale_code=RiskRejectionCode.REJECT_STALE_COST_PROVENANCE,
            stale_cause=RejectionCause.COST_PROVENANCE_STALE,
            stale_rank=143,
        )
        if ts_err is not None:
            p13_p14.append(ts_err)

    for idx, (item, _fi_s, _fi_ccy) in enumerate(fixed_items_validated):
        _, ts_err = _check_freshness(
            item.captured_at_utc,
            eval_now_us,
            policy.max_cost_age_seconds,
            field_name=f"fixed_order_cost_items[{idx}].captured_at_utc",
            stale_code=RiskRejectionCode.REJECT_STALE_COST_PROVENANCE,
            stale_cause=RejectionCause.COST_PROVENANCE_STALE,
            stale_rank=143,
        )
        if ts_err is not None:
            p13_p14.append(ts_err)

    if p13_p14:
        return _reject_v2(
            req,
            p13_p14,
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
            minor_units=minor_units,
        )

    # P15 — Provenance binding, anti-duplication, spread & zero-spread rules (F-003, F-028)
    p15: list[RejectionDetail] = []
    if c.loss_source == LossCalculationSource.UNKNOWN:
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "loss_source",
                "loss_source is UNKNOWN.",
            )
        )
    if c.margin_source == MarginCalculationSource.UNKNOWN:
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "margin_source",
                "margin_source is UNKNOWN.",
            )
        )
    if c.entry_spread_provenance.source == SpreadCostSource.UNKNOWN:
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "entry_spread_provenance",
                "entry spread source is UNKNOWN.",
            )
        )
    if c.exit_spread_provenance.source == SpreadCostSource.UNKNOWN:
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "exit_spread_provenance",
                "exit spread source is UNKNOWN.",
            )
        )
    if c.commission_entry_provenance.source == CommissionSource.UNKNOWN:
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "commission_entry_provenance",
                "entry commission source is UNKNOWN.",
            )
        )
    if c.commission_exit_provenance.source == CommissionSource.UNKNOWN:
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "commission_exit_provenance",
                "exit commission source is UNKNOWN.",
            )
        )
    if c.swap_provenance.source == SwapSource.UNKNOWN:
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "swap_provenance",
                "swap source is UNKNOWN.",
            )
        )
    if c.slippage_provenance.source in (SlippageSource.UNKNOWN, SlippageSource.INSUFFICIENT_DATA):
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "slippage_provenance",
                "slippage source is UNKNOWN/INSUFFICIENT_DATA.",
            )
        )
    if c.exec_uncertainty_provenance.source == ExecUncertaintySource.UNKNOWN:
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "exec_uncertainty_provenance",
                "exec uncertainty source is UNKNOWN.",
            )
        )

    # AUD-04: Validate broker_id / symbol binding on ALL broker-scoped provenance records
    for prov_label, prov_obj in (
        ("entry_spread_provenance", c.entry_spread_provenance),
        ("exit_spread_provenance", c.exit_spread_provenance),
        ("commission_entry_provenance", c.commission_entry_provenance),
        ("commission_exit_provenance", c.commission_exit_provenance),
        ("swap_provenance", c.swap_provenance),
    ):
        if prov_obj.broker_id != bs.broker_id or prov_obj.symbol != bs.symbol:
            p15.append(
                _mk_detail(
                    60,
                    RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.BROKER_SPEC_INVALID,
                    prov_label,
                    f"{prov_label} broker_id/symbol mismatch.",
                )
            )

    # AUD-04: Require non-empty source_ref across ALL provenance records
    for prov_label, prov_ref in (
        ("entry_spread_provenance.source_ref", c.entry_spread_provenance.source_ref),
        ("exit_spread_provenance.source_ref", c.exit_spread_provenance.source_ref),
        ("commission_entry_provenance.source_ref", c.commission_entry_provenance.source_ref),
        ("commission_exit_provenance.source_ref", c.commission_exit_provenance.source_ref),
        ("swap_provenance.source_ref", c.swap_provenance.source_ref),
        ("slippage_provenance.source_ref", c.slippage_provenance.source_ref),
        ("exec_uncertainty_provenance.source_ref", c.exec_uncertainty_provenance.source_ref),
    ):
        if type(prov_ref) is not str or not prov_ref.strip():
            p15.append(
                _mk_detail(
                    151,
                    RiskRejectionCode.REJECT_UNKNOWN_COST,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.COST_SOURCE_UNKNOWN,
                    prov_label,
                    f"{prov_label} must be a non-empty provenance reference.",
                )
            )

    if (
        type(c.exec_uncertainty_provenance.policy_version) is not str
        or not c.exec_uncertainty_provenance.policy_version.strip()
    ):
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "exec_uncertainty_provenance.policy_version",
                "exec uncertainty policy_version must be non-empty.",
            )
        )

    if (
        c.exec_uncertainty_provenance.source == ExecUncertaintySource.EMPIRICAL_EXECUTION_VARIANCE
        and (
            type(c.exec_uncertainty_provenance.sample_count) is not int
            or c.exec_uncertainty_provenance.sample_count < policy.min_exec_uncertainty_samples
        )
    ):
        p15.append(
            _mk_detail(
                151,
                RiskRejectionCode.REJECT_UNKNOWN_COST,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_SOURCE_UNKNOWN,
                "exec_uncertainty_provenance.sample_count",
                "Insufficient exec uncertainty empirical samples.",
            )
        )

    # Fixed order cost item provenance & anti-duplication (P15.1 & P15.2)
    seen_fixed_keys: set[tuple[str, str]] = set()
    per_lot_overlap_keys = {
        "PER_LOT_ENTRY_COMMISSION",
        "PER_LOT_EXIT_COMMISSION",
        "SPREAD_COST",
        "SWAP_COST",
        "SLIPPAGE_COST",
        "EXEC_UNCERTAINTY_COST",
    }
    if c.commission_schedule_mode == CommissionScheduleMode.FIXED_ONLY and (
        comm_in_s.coeff > 0 or comm_out_s.coeff > 0
    ):
        p15.append(
            _mk_detail(
                152,
                RiskRejectionCode.REJECT_DUPLICATE_COST_COMPONENT,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.COST_COMPONENT_DUPLICATED,
                "commission_schedule_mode",
                "FIXED_ONLY forbids non-zero per-lot commission.",
            )
        )

    for idx, (item, _fi_s, _fi_ccy) in enumerate(fixed_items_validated):
        if item.source == FixedCostSource.UNKNOWN:
            p15.append(
                _mk_detail(
                    151,
                    RiskRejectionCode.REJECT_UNKNOWN_COST,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.COST_SOURCE_UNKNOWN,
                    f"fixed_order_cost_items[{idx}].source",
                    "Fixed order cost item source is UNKNOWN.",
                )
            )
        if type(item.source_ref) is not str or not item.source_ref.strip():
            p15.append(
                _mk_detail(
                    151,
                    RiskRejectionCode.REJECT_UNKNOWN_COST,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.COST_SOURCE_UNKNOWN,
                    f"fixed_order_cost_items[{idx}].source_ref",
                    "Fixed order cost item source_ref must be non-empty.",
                )
            )
        if item.broker_id != bs.broker_id or item.symbol != bs.symbol:
            p15.append(
                _mk_detail(
                    60,
                    RiskRejectionCode.REJECT_INVALID_BROKER_SPEC,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.BROKER_SPEC_INVALID,
                    f"fixed_order_cost_items[{idx}]",
                    "Fixed order cost item broker_id/symbol mismatch.",
                )
            )
        dedup_key = (item.category.value, item.source_ref)
        if dedup_key in seen_fixed_keys:
            p15.append(
                _mk_detail(
                    152,
                    RiskRejectionCode.REJECT_DUPLICATE_COST_COMPONENT,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.COST_COMPONENT_DUPLICATED,
                    f"fixed_order_cost_items[{idx}]",
                    "Duplicate fixed order cost (category, source_ref).",
                )
            )
        seen_fixed_keys.add(dedup_key)
        if item.per_lot_overlap_key is not None and (
            item.per_lot_overlap_key in per_lot_overlap_keys
        ):
            p15.append(
                _mk_detail(
                    152,
                    RiskRejectionCode.REJECT_DUPLICATE_COST_COMPONENT,
                    RejectionCategory.INVALID_INPUT,
                    RejectionCause.COST_COMPONENT_DUPLICATED,
                    f"fixed_order_cost_items[{idx}].per_lot_overlap_key",
                    "Fixed cost overlaps per-lot component.",
                )
            )
        if item.category == FixedOrderCostCategory.TICKET_MIN_COMMISSION_TOPUP:
            if c.commission_schedule_mode == CommissionScheduleMode.PER_LOT_ONLY:
                p15.append(
                    _mk_detail(
                        152,
                        RiskRejectionCode.REJECT_DUPLICATE_COST_COMPONENT,
                        RejectionCategory.INVALID_INPUT,
                        RejectionCause.COST_COMPONENT_DUPLICATED,
                        f"fixed_order_cost_items[{idx}]",
                        "TICKET_MIN_COMMISSION_TOPUP forbidden under PER_LOT_ONLY.",
                    )
                )
            elif (
                c.commission_schedule_mode == CommissionScheduleMode.PER_LOT_PLUS_TOPUP
                and not item.topup_excludes_per_lot_base
            ):
                p15.append(
                    _mk_detail(
                        152,
                        RiskRejectionCode.REJECT_DUPLICATE_COST_COMPONENT,
                        RejectionCategory.INVALID_INPUT,
                        RejectionCause.COST_COMPONENT_DUPLICATED,
                        f"fixed_order_cost_items[{idx}].topup_excludes_per_lot_base",
                        "Top-up must attest topup_excludes_per_lot_base=True.",
                    )
                )

    # Spread double-count (P15.3) & unverified zero spread (P15.4)
    if req.price_basis == PriceBasis.EXECUTABLE_PRICE_BASIS and (
        spr_in_s.coeff > 0 or spr_out_s.coeff > 0
    ):
        p15.append(
            _mk_detail(
                153,
                RiskRejectionCode.REJECT_SPREAD_DOUBLE_COUNT,
                RejectionCategory.INVALID_INPUT,
                RejectionCause.SPREAD_DOUBLE_COUNTED,
                "price_basis",
                "EXECUTABLE_PRICE_BASIS forbids non-zero spread adjustments.",
            )
        )
    if req.price_basis == PriceBasis.MID_OR_SIGNAL_PRICE_BASIS:
        for side_name, side_amt, prov in (
            ("entry_spread_adj_per_lot", spr_in_s, c.entry_spread_provenance),
            ("exit_spread_adj_per_lot", spr_out_s, c.exit_spread_provenance),
        ):
            if side_amt.coeff == 0:
                conf = prov.zero_confirmation
                if conf is None:
                    p15.append(
                        _mk_detail(
                            154,
                            RiskRejectionCode.REJECT_UNVERIFIED_ZERO_SPREAD,
                            RejectionCategory.INVALID_INPUT,
                            RejectionCause.ZERO_SPREAD_UNVERIFIED,
                            side_name,
                            f"{side_name}=0 under MID_OR_SIGNAL_PRICE_BASIS "
                            "requires SpreadZeroConfirmation.",
                        )
                    )
                else:
                    if (
                        conf.broker_id != bs.broker_id
                        or conf.symbol != bs.symbol
                        or conf.source not in policy.authorized_zero_spread_sources
                        or not conf.reference_id.strip()
                    ):
                        p15.append(
                            _mk_detail(
                                154,
                                RiskRejectionCode.REJECT_UNVERIFIED_ZERO_SPREAD,
                                RejectionCategory.INVALID_INPUT,
                                RejectionCause.ZERO_SPREAD_UNVERIFIED,
                                side_name,
                                f"{side_name} SpreadZeroConfirmation binding/source invalid.",
                            )
                        )
                    else:
                        _, conf_ts_err = _check_freshness(
                            conf.confirmed_at_utc,
                            eval_now_us,
                            policy.max_spread_age_seconds,
                            field_name=f"{side_name}.zero_confirmation.confirmed_at_utc",
                            stale_code=RiskRejectionCode.REJECT_UNVERIFIED_ZERO_SPREAD,
                            stale_cause=RejectionCause.ZERO_SPREAD_UNVERIFIED,
                            stale_rank=154,
                        )
                        if conf_ts_err is not None:
                            p15.append(conf_ts_err)

    if p15:
        return _reject_v2(
            req,
            p15,
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
            minor_units=minor_units,
        )

    # P16 — FX quote uniqueness, 7-way broker binding, selection & exact conversion
    p16 = _check_fx_quote_id_uniqueness(req.fx_quotes)
    if p16:
        return _reject_v2(
            req,
            p16,
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
            minor_units=minor_units,
        )

    needed_ccys: list[str] = [
        loss_ccy,
        spr_in_ccy,
        spr_out_ccy,
        comm_in_ccy,
        comm_out_ccy,
        swap_ccy,
        slip_ccy,
        exec_ccy,
        mrg_ccy,
        *[fi_ccy for _item, _fi_s, fi_ccy in fixed_items_validated],
    ]
    unique_foreign = sorted({ccy for ccy in needed_ccys if ccy != acct_ccy})
    selected_quotes_map: dict[str, tuple[FxConversionQuoteV2, int]] = {}
    for src_ccy in unique_foreign:
        q, prio, _ts_us, q_errs = _select_fx_quote_for_pair(
            src_ccy, acct_ccy, req, policy, eval_now_us
        )
        if q_errs or q is None or prio is None:
            p16.extend(q_errs)
        else:
            selected_quotes_map[src_ccy] = (q, prio)

    if p16:
        return _reject_v2(
            req,
            p16,
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
            minor_units=minor_units,
        )

    conversion_counts: dict[str, int] = {ccy: 0 for ccy in unique_foreign}

    def _conv(amount: ScaledInt, src_ccy: str, field_name: str) -> ScaledInt:
        if src_ccy == acct_ccy:
            return amount
        q, _prio = selected_quotes_map[src_ccy]
        conversion_counts[src_ccy] += 1
        rate = q.ask if q.orientation == FxQuoteOrientation.DIRECT else q.bid
        amt_str = format_scaled_int(amount) if amount.coeff else "0"
        return convert_currency_ceiling(amt_str, rate, q.orientation, field_name=field_name)

    c_sl = _conv(loss_s, loss_ccy, "loss_per_lot_at_sl")
    c_spr_in = _conv(spr_in_s, spr_in_ccy, "entry_spread_adj_per_lot")
    c_spr_out = _conv(spr_out_s, spr_out_ccy, "exit_spread_adj_per_lot")
    c_comm_in = _conv(comm_in_s, comm_in_ccy, "commission_entry_per_lot")
    c_comm_out = _conv(comm_out_s, comm_out_ccy, "commission_exit_per_lot")
    c_swap = _conv(swap_s, swap_ccy, "swap_allowance_per_lot")
    c_slip = _conv(slip_s, slip_ccy, "slippage_buffer_per_lot")
    c_exec_unc = _conv(exec_s, exec_ccy, "exec_uncertainty_buffer_per_lot")
    m_acct = _conv(mrg_s, mrg_ccy, "margin_per_lot")

    f_acct = ScaledInt(0, 0)
    for idx, (_item, fi_s, fi_ccy) in enumerate(fixed_items_validated):
        converted_item = _conv(fi_s, fi_ccy, f"fixed_order_cost_items[{idx}]")
        f_acct = scaled_add(f_acct, converted_item)

    selected_audit = tuple(
        SelectedFxQuoteAudit(
            quote_id=q.quote_id,
            source_currency=src_ccy,
            account_currency=acct_ccy,
            broker_id=q.broker_id,
            broker_symbol=q.broker_symbol,
            mapping_ref=q.mapping_ref,
            orientation=q.orientation,
            selected_side="ASK" if q.orientation == FxQuoteOrientation.DIRECT else "BID",
            selected_rate=format(
                q.ask if q.orientation == FxQuoteOrientation.DIRECT else q.bid, "f"
            ),
            bid=format(q.bid, "f"),
            ask=format(q.ask, "f"),
            source=q.source,
            priority_rank=prio,
            captured_at_utc=format_utc_rfc3339(q.captured_at_utc),
            converted_items_count=conversion_counts[src_ccy],
        )
        for src_ccy, (q, prio) in sorted(selected_quotes_map.items())
    )

    # Exact 8-component risk per lot (F-025)
    risk_per_lot_acct = ScaledInt(0, 0)
    for comp in (c_sl, c_spr_in, c_spr_out, c_comm_in, c_comm_out, c_swap, c_slip, c_exec_unc):
        risk_per_lot_acct = scaled_add(risk_per_lot_acct, comp)

    limits = policy.profile_limits[req.profile]
    target_risk = scaled_mul(
        eq_s, parse_scaled_int(limits.target_risk_pct, field_name="target_risk_pct")
    )
    max_risk_per_trade = scaled_mul(
        eq_s, parse_scaled_int(limits.max_risk_pct, field_name="max_risk_pct")
    )
    open_portfolio_cap = scaled_mul(
        eq_s,
        parse_scaled_int(limits.open_portfolio_cap_pct, field_name="open_portfolio_cap_pct"),
    )
    exposure = scaled_add(open_s, res_s)
    remaining_portfolio_budget = scaled_max(
        ScaledInt(0, 0), scaled_sub(open_portfolio_cap, exposure)
    )
    effective_max_risk = scaled_min(max_risk_per_trade, remaining_portfolio_budget)

    broker_volume_cap = scaled_min(vmax, sym_limit)
    policy_lot_cap = (
        parse_scaled_int(policy.max_approved_demo_lot, field_name="max_approved_demo_lot")
        if policy.max_approved_demo_lot is not None
        else None
    )
    # AUD-06: Global max_approved_demo_lot enforced across ALL three profiles.
    effective_volume_cap = (
        scaled_min(broker_volume_cap, policy_lot_cap)
        if policy_lot_cap is not None
        else broker_volume_cap
    )
    one_scaled = ScaledInt(1, 0)

    # P17..P27 — Collect ALL applicable independent rejection details WITHOUT short-circuiting
    details: list[RejectionDetail] = []

    if scaled_cmp(effective_max_risk, f_acct) <= 0:
        details.append(
            _mk_detail(
                170,
                RiskRejectionCode.REJECT_PORTFOLIO_CAP,
                RejectionCategory.RISK_LIMIT,
                RejectionCause.EFFECTIVE_MAX_RISK_NOT_ABOVE_FIXED_COSTS,
                "effective_max_risk",
                "effective_max_risk does not exceed fixed order costs.",
            )
        )

    k_broker_cap = exact_floor_ladder_steps(broker_volume_cap, one_scaled, vmin, step)
    k_cap = exact_floor_ladder_steps(effective_volume_cap, one_scaled, vmin, step)
    k_margin = exact_floor_ladder_steps(fm_s, m_acct, vmin, step)
    k_risk = (
        exact_floor_ladder_steps(
            scaled_sub(effective_max_risk, f_acct), risk_per_lot_acct, vmin, step
        )
        if scaled_cmp(effective_max_risk, f_acct) > 0
        else -1
    )

    candidate: ScaledInt | None = None
    if req.profile == RiskProfile.NORMAL:
        if req.fixed_demo_lot is None:
            details.append(
                _mk_detail(
                    180,
                    RiskRejectionCode.REJECT_FIXED_LOT_REQUIRED,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.FIXED_DEMO_LOT_MISSING,
                    "fixed_demo_lot",
                    "NORMAL mode requires explicit fixed_demo_lot.",
                )
            )
        else:
            # AUD-07: Dedicated P19 validation — strict exact Decimal only (no str/float/bool)
            lot_valid = type(req.fixed_demo_lot) is Decimal
            fixed_s: ScaledInt | None = None
            if lot_valid:
                try:
                    fixed_s = parse_scaled_int(req.fixed_demo_lot, field_name="fixed_demo_lot")
                    if fixed_s.coeff <= 0:
                        lot_valid = False
                except FinancialMathError:
                    lot_valid = False

            if not lot_valid or fixed_s is None:
                details.append(
                    _mk_detail(
                        190,
                        RiskRejectionCode.REJECT_INVALID_SPEC,
                        RejectionCategory.INVALID_INPUT,
                        RejectionCause.FIXED_DEMO_LOT_INVALID_VALUE,
                        "fixed_demo_lot",
                        "fixed_demo_lot must be an exact finite Decimal > 0.",
                    )
                )
            else:
                if scaled_cmp(fixed_s, vmin) < 0:
                    details.append(
                        _mk_detail(
                            200,
                            RiskRejectionCode.REJECT_FIXED_LOT_BELOW_MIN,
                            RejectionCategory.BROKER_CONSTRAINT,
                            RejectionCause.FIXED_DEMO_LOT_BELOW_VOLUME_MIN,
                            "fixed_demo_lot",
                            "fixed_demo_lot is strictly below volume_min.",
                        )
                    )
                above_broker = scaled_cmp(fixed_s, broker_volume_cap) > 0
                above_policy = (
                    policy_lot_cap is not None and scaled_cmp(fixed_s, policy_lot_cap) > 0
                )
                if above_broker or above_policy:
                    details.append(
                        _mk_detail(
                            210,
                            RiskRejectionCode.REJECT_FIXED_LOT_ABOVE_LIMIT,
                            RejectionCategory.BROKER_CONSTRAINT,
                            RejectionCause.FIXED_DEMO_LOT_ABOVE_LIMIT,
                            "fixed_demo_lot",
                            "fixed_demo_lot exceeds broker_volume_cap or max_approved_demo_lot.",
                        )
                    )
                if scaled_cmp(fixed_s, vmin) >= 0 and not scaled_is_on_volume_ladder(
                    fixed_s, vmin, step
                ):
                    details.append(
                        _mk_detail(
                            220,
                            RiskRejectionCode.REJECT_FIXED_LOT_OFF_LADDER,
                            RejectionCategory.BROKER_CONSTRAINT,
                            RejectionCause.FIXED_DEMO_LOT_OFF_LADDER,
                            "fixed_demo_lot",
                            "fixed_demo_lot is not aligned to volume_min + k * volume_step.",
                        )
                    )
                total_risk_cand = scaled_add(f_acct, scaled_mul(fixed_s, risk_per_lot_acct))
                req_margin_cand = scaled_mul(fixed_s, m_acct)
                if scaled_cmp(total_risk_cand, effective_max_risk) > 0:
                    details.append(
                        _mk_detail(
                            250,
                            RiskRejectionCode.REJECT_FIXED_LOT_OVER_BUDGET,
                            RejectionCategory.RISK_LIMIT,
                            RejectionCause.FIXED_DEMO_LOT_RISK_EXCEEDS_BUDGET,
                            "total_risk_exact",
                            "fixed_demo_lot total risk exceeds effective_max_risk.",
                        )
                    )
                if scaled_cmp(req_margin_cand, fm_s) > 0:
                    details.append(
                        _mk_detail(
                            270,
                            RiskRejectionCode.REJECT_MARGIN,
                            RejectionCategory.MARGIN_CONSTRAINT,
                            RejectionCause.MARGIN_INSUFFICIENT,
                            "required_margin_exact",
                            "Required margin exceeds free_margin_after_buffer.",
                        )
                    )
                candidate = fixed_s

        if k_broker_cap < 0:
            details.append(
                _mk_detail(
                    230,
                    RiskRejectionCode.REJECT_LOT_001,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.BROKER_CAP_BELOW_VOLUME_MIN,
                    "broker_volume_cap",
                    "broker_volume_cap is below volume_min.",
                )
            )
    elif req.profile == RiskProfile.CAPITAL_PRESERVATION:
        if k_cap < 0:
            cap_field = "broker_volume_cap" if k_broker_cap < 0 else "max_approved_demo_lot"
            cap_msg = (
                "broker_volume_cap is below volume_min."
                if k_broker_cap < 0
                else "max_approved_demo_lot is below volume_min; upward rounding forbidden."
            )
            details.append(
                _mk_detail(
                    230,
                    RiskRejectionCode.REJECT_LOT_001,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.BROKER_CAP_BELOW_VOLUME_MIN,
                    cap_field,
                    cap_msg,
                )
            )
        if scaled_cmp(effective_max_risk, f_acct) > 0 and k_risk < 0:
            details.append(
                _mk_detail(
                    260,
                    RiskRejectionCode.REJECT_LOT_001,
                    RejectionCategory.RISK_LIMIT,
                    RejectionCause.RISK_VOLUME_BELOW_VOLUME_MIN,
                    "max_volume_risk",
                    "Risk-constrained volume is below volume_min; upward rounding forbidden.",
                )
            )
        if k_margin < 0:
            details.append(
                _mk_detail(
                    270,
                    RiskRejectionCode.REJECT_MARGIN,
                    RejectionCategory.MARGIN_CONSTRAINT,
                    RejectionCause.MARGIN_INSUFFICIENT,
                    "max_volume_margin",
                    "Margin-constrained volume is below volume_min.",
                )
            )
        if not details:
            candidate = vmin
    else:
        # CONTROLLED_GROWTH
        if k_cap < 0:
            cap_field = "broker_volume_cap" if k_broker_cap < 0 else "max_approved_demo_lot"
            cap_msg = (
                "broker_volume_cap is below volume_min."
                if k_broker_cap < 0
                else "max_approved_demo_lot is below volume_min; upward rounding forbidden."
            )
            details.append(
                _mk_detail(
                    230,
                    RiskRejectionCode.REJECT_LOT_001,
                    RejectionCategory.BROKER_CONSTRAINT,
                    RejectionCause.BROKER_CAP_BELOW_VOLUME_MIN,
                    cap_field,
                    cap_msg,
                )
            )
        k_target = -1
        if scaled_cmp(target_risk, f_acct) <= 0:
            details.append(
                _mk_detail(
                    240,
                    RiskRejectionCode.REJECT_LOT_001,
                    RejectionCategory.RISK_LIMIT,
                    RejectionCause.TARGET_RISK_NOT_ABOVE_FIXED_COSTS,
                    "target_risk",
                    "target_risk does not exceed fixed order costs.",
                )
            )
        else:
            k_target = exact_floor_ladder_steps(
                scaled_sub(target_risk, f_acct), risk_per_lot_acct, vmin, step
            )
            if k_target < 0:
                details.append(
                    _mk_detail(
                        240,
                        RiskRejectionCode.REJECT_LOT_001,
                        RejectionCategory.RISK_LIMIT,
                        RejectionCause.TARGET_VOLUME_BELOW_VOLUME_MIN,
                        "target_volume",
                        "Target-risk volume is below volume_min; upward rounding forbidden.",
                    )
                )
        if scaled_cmp(effective_max_risk, f_acct) > 0 and k_risk < 0:
            details.append(
                _mk_detail(
                    260,
                    RiskRejectionCode.REJECT_LOT_001,
                    RejectionCategory.RISK_LIMIT,
                    RejectionCause.RISK_VOLUME_BELOW_VOLUME_MIN,
                    "max_volume_risk",
                    "Risk-constrained volume is below volume_min; upward rounding forbidden.",
                )
            )
        if k_margin < 0:
            details.append(
                _mk_detail(
                    270,
                    RiskRejectionCode.REJECT_MARGIN,
                    RejectionCategory.MARGIN_CONSTRAINT,
                    RejectionCause.MARGIN_INSUFFICIENT,
                    "max_volume_margin",
                    "Margin-constrained volume is below volume_min.",
                )
            )
        if not details:
            k_final = min(k_cap, k_risk, k_margin, k_target)
            candidate = scaled_add(vmin, scaled_mul(ScaledInt(k_final, 0), step))

    if details:
        return _reject_v2(
            req,
            details,
            authority_tag=authority_tag,
            policy_version=policy.policy_version,
            policy_content_sha256=policy_content_sha256,
            minor_units=minor_units,
            selected_fx_quotes=selected_audit,
        )

    if candidate is None:
        raise InternalRiskInvariantError("INV-FATAL: approved branch left candidate None.")

    total_risk_exact = scaled_add(f_acct, scaled_mul(candidate, risk_per_lot_acct))
    required_margin_exact = scaled_mul(candidate, m_acct)

    # INV-FATAL post-condition invariants (active under `python -O`, never mapped to rejection code)
    if scaled_cmp(total_risk_exact, effective_max_risk) > 0:
        raise InternalRiskInvariantError("INV-FATAL: total_risk_exact > effective_max_risk.")
    if scaled_cmp(required_margin_exact, fm_s) > 0:
        raise InternalRiskInvariantError(
            "INV-FATAL: required_margin_exact > free_margin_after_buffer."
        )
    if scaled_cmp(candidate, vmin) < 0 or scaled_cmp(candidate, effective_volume_cap) > 0:
        raise InternalRiskInvariantError(
            "INV-FATAL: candidate outside [volume_min, effective_volume_cap]."
        )
    if not scaled_is_on_volume_ladder(candidate, vmin, step):
        raise InternalRiskInvariantError("INV-FATAL: candidate off broker volume ladder.")
    if (
        scaled_cmp(scaled_sub(total_risk_exact, scaled_mul(candidate, risk_per_lot_acct)), f_acct)
        != 0
    ):
        raise InternalRiskInvariantError(
            "INV-FATAL: fixed_order_costs exactly-once check failed."
        )

    vol_scale = max(vmin.scale, step.scale, candidate.scale)
    prelim = RiskEvaluationResultV2(
        approved=True,
        schema_version=SCHEMA_VERSION_V2,
        authority_tag=authority_tag,
        policy_version=policy.policy_version,
        policy_content_sha256=policy_content_sha256,
        evaluation_digest_sha256=None,
        profile=req.profile,
        price_basis=req.price_basis,
        account_currency=acct_ccy,
        minor_units=minor_units,
        approved_volume=format_scaled_int(candidate, min_decimals=vol_scale),
        risk_per_lot_account_ccy=format_scaled_int(
            scaled_ceil_to_scale(risk_per_lot_acct, minor_units), minor_units
        ),
        fixed_order_costs_account_ccy=format_scaled_int(
            scaled_ceil_to_scale(f_acct, minor_units), minor_units
        ),
        total_risk_account_ccy=format_scaled_int(
            scaled_ceil_to_scale(total_risk_exact, minor_units), minor_units
        ),
        exact_total_risk_account_ccy=format_scaled_int(total_risk_exact),
        required_margin_account_ccy=format_scaled_int(
            scaled_ceil_to_scale(required_margin_exact, minor_units), minor_units
        ),
        target_risk_account_ccy=format_scaled_int(
            scaled_ceil_to_scale(target_risk, minor_units), minor_units
        ),
        max_risk_per_trade_account_ccy=format_scaled_int(
            scaled_ceil_to_scale(max_risk_per_trade, minor_units), minor_units
        ),
        remaining_portfolio_budget_account_ccy=format_scaled_int(
            scaled_ceil_to_scale(remaining_portfolio_budget, minor_units), minor_units
        ),
        effective_max_risk_account_ccy=format_scaled_int(
            scaled_ceil_to_scale(effective_max_risk, minor_units), minor_units
        ),
        selected_fx_quotes=selected_audit,
        rejection_code=None,
        primary_cause=None,
        rejection_details=(),
    )
    digest = compute_evaluation_digest_sha256(req, prelim, policy_content_sha256)
    return RiskEvaluationResultV2(
        approved=prelim.approved,
        schema_version=prelim.schema_version,
        authority_tag=prelim.authority_tag,
        policy_version=prelim.policy_version,
        policy_content_sha256=prelim.policy_content_sha256,
        evaluation_digest_sha256=digest,
        profile=prelim.profile,
        price_basis=prelim.price_basis,
        account_currency=prelim.account_currency,
        minor_units=prelim.minor_units,
        approved_volume=prelim.approved_volume,
        risk_per_lot_account_ccy=prelim.risk_per_lot_account_ccy,
        fixed_order_costs_account_ccy=prelim.fixed_order_costs_account_ccy,
        total_risk_account_ccy=prelim.total_risk_account_ccy,
        exact_total_risk_account_ccy=prelim.exact_total_risk_account_ccy,
        required_margin_account_ccy=prelim.required_margin_account_ccy,
        target_risk_account_ccy=prelim.target_risk_account_ccy,
        max_risk_per_trade_account_ccy=prelim.max_risk_per_trade_account_ccy,
        remaining_portfolio_budget_account_ccy=prelim.remaining_portfolio_budget_account_ccy,
        effective_max_risk_account_ccy=prelim.effective_max_risk_account_ccy,
        selected_fx_quotes=prelim.selected_fx_quotes,
        rejection_code=None,
        primary_cause=None,
        rejection_details=(),
    )


def evaluate_trade_risk_v2(req: RiskEvaluationRequestV2) -> RiskEvaluationResultV2:
    """Production Schema v2.0.0 risk evaluation (NO caller-supplied policy allowed)."""
    guard: PolicyGuard = get_production_policy_guard()
    acquired = guard.acquire_verified_snapshot()
    if acquired is None:
        return _reject_v2(
            req,
            [
                _mk_detail(
                    10,
                    RiskRejectionCode.REJECT_POLICY_INTEGRITY_FAILED,
                    RejectionCategory.POLICY_CLOCK,
                    RejectionCause.POLICY_INTEGRITY_COMPROMISED,
                    "policy_integrity",
                    "Governance policy is unverified or compromised latch is active.",
                )
            ],
            authority_tag="PHASE_1_FOUNDATION_ONLY_NO_EXECUTION",
        )
    snapshot, snap_content_sha256 = acquired
    return _evaluate_trade_risk_v2_core(
        req,
        snapshot,
        snap_content_sha256,
        authority_tag="PHASE_1_FOUNDATION_ONLY_NO_EXECUTION",
        clock_provider=SystemUtcClockProvider(),
    )
