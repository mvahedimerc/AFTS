"""B2.0 financial parity & evaluation-digest completeness regression tests."""

from __future__ import annotations

import dataclasses
import unittest
from datetime import UTC, datetime
from decimal import Decimal

from core.domain.models import (
    CommissionScheduleMode,
    CommissionSource,
    ExecUncertaintySource,
    FxQuoteOrientation,
    LossCalculationSource,
    MarginCalcMode,
    MarginCalculationSource,
    Money,
    PriceBasis,
    ProfitCalcMode,
    RiskProfile,
    RiskRejectionCode,
    SlippageSource,
    SpreadCostSource,
    SwapSource,
)
from core.risk._testing import build_test_governance_policy, evaluate_trade_risk_v2_with_policy
from core.risk.engine import (
    BrokerSpecSnapshotV2,
    CommissionProvenance,
    ExecUncertaintyProvenance,
    FxConversionQuoteV2,
    RiskEvaluationRequestV2,
    SlippageProvenance,
    SpreadAdjustmentProvenance,
    SwapProvenance,
    TradeCostInputsV2,
    compute_evaluation_digest_sha256,
)
from core.risk.policy import BrokerSymbolMapping, RiskGovernancePolicyV2, compute_policy_content_sha256

NOW = datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)
FRESH = datetime(2026, 12, 24, 11, 59, 50, tzinfo=UTC)


def _base_policy_and_req() -> tuple[RiskGovernancePolicyV2, RiskEvaluationRequestV2]:
    mapping = BrokerSymbolMapping(
        broker_id="demo-broker",
        mapping_ref="map-gbpusd",
        broker_symbol="GBPUSD",
        base_currency="GBP",
        counter_currency="USD",
        authorized_quote_sources=frozenset({"MT5_TERMINAL_TICK"}),
    )
    policy = build_test_governance_policy(
        symbol_mappings=(mapping,),
        fx_source_priority=("MT5_TERMINAL_TICK",),
    )
    bs = BrokerSpecSnapshotV2(
        broker_id="demo-broker",
        symbol="EURGBP",
        base_asset="EUR",
        quote_currency="GBP",
        account_currency="USD",
        profit_currency="GBP",
        margin_currency="USD",
        volume_min=Decimal("0.01"),
        volume_max=Decimal("10.00"),
        volume_step=Decimal("0.01"),
        symbol_volume_limit=Decimal("5.00"),
        contract_size=Decimal("100000"),
        tick_size=Decimal("0.00001"),
        tick_value=Decimal("1.00"),
        profit_calc_mode=ProfitCalcMode.FOREX,
        margin_calc_mode=MarginCalcMode.FOREX,
        stops_level=Decimal("10"),
        captured_at_utc=FRESH,
        spec_version="spec-v2.0",
    )
    costs = TradeCostInputsV2(
        loss_per_lot_at_sl=Money(Decimal("100.00"), "GBP"),
        loss_source=LossCalculationSource.TICK_VALUE_FORMULA,
        entry_spread_adj_per_lot=Money(Decimal("6.00"), "USD"),
        entry_spread_provenance=SpreadAdjustmentProvenance(
            source=SpreadCostSource.BROKER_QUOTE_SNAPSHOT,
            source_ref="spr-in",
            broker_id="demo-broker",
            symbol="EURGBP",
            captured_at_utc=FRESH,
        ),
        exit_spread_adj_per_lot=Money(Decimal("6.00"), "USD"),
        exit_spread_provenance=SpreadAdjustmentProvenance(
            source=SpreadCostSource.BROKER_QUOTE_SNAPSHOT,
            source_ref="spr-out",
            broker_id="demo-broker",
            symbol="EURGBP",
            captured_at_utc=FRESH,
        ),
        commission_schedule_mode=CommissionScheduleMode.PER_LOT_ONLY,
        commission_entry_per_lot=Money(Decimal("3.00"), "USD"),
        commission_entry_provenance=CommissionProvenance(
            source=CommissionSource.BROKER_FEE_SCHEDULE,
            source_ref="fee-in-1",
            broker_id="demo-broker",
            symbol="EURGBP",
            captured_at_utc=FRESH,
        ),
        commission_exit_per_lot=Money(Decimal("3.00"), "USD"),
        commission_exit_provenance=CommissionProvenance(
            source=CommissionSource.BROKER_FEE_SCHEDULE,
            source_ref="fee-out-1",
            broker_id="demo-broker",
            symbol="EURGBP",
            captured_at_utc=FRESH,
        ),
        swap_allowance_per_lot=Money(Decimal("0.00"), "USD"),
        swap_provenance=SwapProvenance(
            source=SwapSource.BROKER_SWAP_TABLE,
            source_ref="swap-1",
            broker_id="demo-broker",
            symbol="EURGBP",
            captured_at_utc=FRESH,
        ),
        slippage_buffer_per_lot=Money(Decimal("5.00"), "USD"),
        slippage_provenance=SlippageProvenance(
            source=SlippageSource.ENGINEERING_DEFAULT,
            source_ref="slip-def",
            sample_count=0,
            captured_at_utc=FRESH,
        ),
        exec_uncertainty_buffer_per_lot=Money(Decimal("2.00"), "USD"),
        exec_uncertainty_provenance=ExecUncertaintyProvenance(
            source=ExecUncertaintySource.GOVERNED_POLICY_DEFAULT,
            source_ref="exec-unc-def",
            policy_version=policy.policy_version,
            captured_at_utc=FRESH,
        ),
        fixed_order_cost_items=(),
        margin_per_lot=Money(Decimal("1200.00"), "USD"),
        margin_source=MarginCalculationSource.ENGINEERING_FIXTURE,
    )
    q1 = FxConversionQuoteV2(
        quote_id="fx-1",
        broker_id="demo-broker",
        broker_symbol="GBPUSD",
        base_currency="GBP",
        counter_currency="USD",
        mapping_ref="map-gbpusd",
        orientation=FxQuoteOrientation.DIRECT,
        bid=Decimal("1.27"),
        ask=Decimal("1.28"),
        source="MT5_TERMINAL_TICK",
        captured_at_utc=FRESH,
    )
    req = RiskEvaluationRequestV2(
        schema_version="2.0.0",
        eval_now_utc=NOW,
        profile=RiskProfile.NORMAL,
        equity=Money(Decimal("2000.00"), "USD"),
        open_position_risk=Money(Decimal("0.00"), "USD"),
        active_reserved_risk=Money(Decimal("0.00"), "USD"),
        free_margin_after_buffer=Money(Decimal("1800.00"), "USD"),
        fixed_demo_lot=Decimal("0.01"),
        price_basis=PriceBasis.MID_OR_SIGNAL_PRICE_BASIS,
        broker_spec=bs,
        costs=costs,
        fx_quotes=(q1,),
    )
    return policy, req


class TestB20ParityAndDigest(unittest.TestCase):
    def test_trailing_zero_fx_tie_and_duplicate_id_semantics(self) -> None:
        policy, req = _base_policy_and_req()
        q1 = req.fx_quotes[0]
        q2_tie = dataclasses.replace(q1, quote_id="fx-2", bid=Decimal("1.2700"), ask=Decimal("1.2800"))
        res_tie = evaluate_trade_risk_v2_with_policy(
            dataclasses.replace(req, fx_quotes=(q1, q2_tie)),
            policy=policy,
        )
        self.assertFalse(res_tie.approved)
        self.assertEqual(res_tie.rejection_code, RiskRejectionCode.REJECT_AMBIGUOUS_FX_QUOTE)

        q2_dup = dataclasses.replace(q1, bid=Decimal("1.2700"), ask=Decimal("1.2800"))
        res_dup = evaluate_trade_risk_v2_with_policy(
            dataclasses.replace(req, fx_quotes=(q1, q2_dup)),
            policy=policy,
        )
        self.assertFalse(res_dup.approved)
        self.assertEqual(res_dup.rejection_code, RiskRejectionCode.REJECT_DUPLICATE_FX_QUOTE)

    def test_digest_normalizes_plus_and_leading_zeros_on_fx_rates(self) -> None:
        policy, req = _base_policy_and_req()
        policy_sha = compute_policy_content_sha256(policy)
        res = evaluate_trade_risk_v2_with_policy(req, policy=policy)
        self.assertTrue(res.approved)
        q_norm = dataclasses.replace(
            req.fx_quotes[0],
            bid=Decimal("+001.27"),
            ask=Decimal("01.28"),
        )
        req_norm = dataclasses.replace(req, fx_quotes=(q_norm,))
        d1 = compute_evaluation_digest_sha256(req, res, policy_sha)
        d2 = compute_evaluation_digest_sha256(req_norm, res, policy_sha)
        self.assertEqual(d1, d2)

    def test_digest_changes_on_every_authoritative_input(self) -> None:
        policy, req = _base_policy_and_req()
        policy_sha = compute_policy_content_sha256(policy)
        base_res = evaluate_trade_risk_v2_with_policy(req, policy=policy)
        self.assertTrue(base_res.approved)
        base_digest = base_res.evaluation_digest_sha256

        mutations = [
            dataclasses.replace(req, equity=Money(Decimal("2000.01"), "USD")),
            dataclasses.replace(req, open_position_risk=Money(Decimal("0.01"), "USD")),
            dataclasses.replace(req, active_reserved_risk=Money(Decimal("0.01"), "USD")),
            dataclasses.replace(req, free_margin_after_buffer=Money(Decimal("1799.99"), "USD")),
            dataclasses.replace(req, fixed_demo_lot=Decimal("0.02")),
            dataclasses.replace(req, broker_spec=dataclasses.replace(req.broker_spec, stops_level=Decimal("11"))),
            dataclasses.replace(req, costs=dataclasses.replace(req.costs, slippage_buffer_per_lot=Money(Decimal("5.01"), "USD"))),
            dataclasses.replace(req, costs=dataclasses.replace(req.costs, margin_per_lot=Money(Decimal("1201.00"), "USD"))),
            dataclasses.replace(req, fx_quotes=(dataclasses.replace(req.fx_quotes[0], bid=Decimal("1.2699")),)),
        ]
        for idx, mutated in enumerate(mutations):
            d = compute_evaluation_digest_sha256(mutated, base_res, policy_sha)
            self.assertNotEqual(d, base_digest, f"mutation {idx} did not change evaluation digest")


if __name__ == "__main__":
    unittest.main()
