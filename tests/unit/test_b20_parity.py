"""B2.0 financial parity & evaluation-digest completeness regression tests."""

from __future__ import annotations

import dataclasses
import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from core.domain.models import (
    CommissionScheduleMode,
    CommissionSource,
    ExecUncertaintySource,
    FixedCostSource,
    FixedOrderCostCategory,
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
from core.risk._testing import (
    build_test_governance_policy,
    evaluate_trade_risk_v2_with_policy,
)
from core.risk.engine import (
    BrokerSpecSnapshotV2,
    CommissionProvenance,
    ExecUncertaintyProvenance,
    FixedOrderCostItem,
    FxConversionQuoteV2,
    RiskEvaluationRequestV2,
    RiskEvaluationResultV2,
    SlippageProvenance,
    SpreadAdjustmentProvenance,
    SpreadZeroConfirmation,
    SwapProvenance,
    TradeCostInputsV2,
    compute_evaluation_digest_sha256,
)
from core.risk.policy import (
    BrokerSymbolMapping,
    RiskGovernancePolicyV2,
    compute_policy_content_sha256,
)

NOW = datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)
FRESH = datetime(2026, 12, 24, 11, 59, 50, tzinfo=UTC)
SHIFTED = FRESH + timedelta(seconds=1)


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
    fixed_item = FixedOrderCostItem(
        item_id="ticket-fee-1",
        category=FixedOrderCostCategory.TICKET_FLAT_BROKER_FEE,
        amount=Money(Decimal("1.00"), "USD"),
        source=FixedCostSource.BROKER_FEE_SCHEDULE,
        source_ref="flat-fee-v1",
        broker_id="demo-broker",
        symbol="EURGBP",
        captured_at_utc=FRESH,
        per_lot_overlap_key=None,
        topup_excludes_per_lot_base=False,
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
        fixed_order_cost_items=(fixed_item,),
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
        q2_tie = dataclasses.replace(
            q1,
            quote_id="fx-2",
            bid=Decimal("1.2700"),
            ask=Decimal("1.2800"),
        )
        res_tie = evaluate_trade_risk_v2_with_policy(
            dataclasses.replace(req, fx_quotes=(q1, q2_tie)),
            policy=policy,
        )
        self.assertFalse(res_tie.approved)
        self.assertEqual(
            res_tie.rejection_code,
            RiskRejectionCode.REJECT_AMBIGUOUS_FX_QUOTE,
        )

        q2_dup = dataclasses.replace(
            q1,
            bid=Decimal("1.2700"),
            ask=Decimal("1.2800"),
        )
        res_dup = evaluate_trade_risk_v2_with_policy(
            dataclasses.replace(req, fx_quotes=(q1, q2_dup)),
            policy=policy,
        )
        self.assertFalse(res_dup.approved)
        self.assertEqual(
            res_dup.rejection_code,
            RiskRejectionCode.REJECT_DUPLICATE_FX_QUOTE,
        )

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

    def test_digest_covers_all_financial_cost_broker_fx_policy_and_output_groups(
        self,
    ) -> None:
        policy, req = _base_policy_and_req()
        policy_sha = compute_policy_content_sha256(policy)
        base_res = evaluate_trade_risk_v2_with_policy(req, policy=policy)
        self.assertTrue(base_res.approved)
        self.assertEqual(len(base_res.selected_fx_quotes), 1)
        base_digest = base_res.evaluation_digest_sha256
        self.assertIsNotNone(base_digest)

        c = req.costs
        bs = req.broker_spec
        q0 = req.fx_quotes[0]
        fi = c.fixed_order_cost_items[0]
        sel0 = base_res.selected_fx_quotes[0]
        zero_conf = SpreadZeroConfirmation(
            symbol="EURGBP",
            broker_id="demo-broker",
            source="BROKER_TICK",
            reference_id="zc-1",
            confirmed_at_utc=FRESH,
        )

        cases: list[
            tuple[str, RiskEvaluationRequestV2, RiskEvaluationResultV2, str]
        ] = [
            # 1) Financial & request context inputs
            (
                "equity",
                dataclasses.replace(req, equity=Money(Decimal("2000.01"), "USD")),
                base_res,
                policy_sha,
            ),
            (
                "open_position_risk",
                dataclasses.replace(
                    req, open_position_risk=Money(Decimal("0.01"), "USD")
                ),
                base_res,
                policy_sha,
            ),
            (
                "active_reserved_risk",
                dataclasses.replace(
                    req, active_reserved_risk=Money(Decimal("0.01"), "USD")
                ),
                base_res,
                policy_sha,
            ),
            (
                "free_margin_after_buffer",
                dataclasses.replace(
                    req, free_margin_after_buffer=Money(Decimal("1799.99"), "USD")
                ),
                base_res,
                policy_sha,
            ),
            (
                "fixed_demo_lot",
                dataclasses.replace(req, fixed_demo_lot=Decimal("0.02")),
                base_res,
                policy_sha,
            ),
            (
                "price_basis",
                dataclasses.replace(
                    req, price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS
                ),
                base_res,
                policy_sha,
            ),
            (
                "profile",
                dataclasses.replace(req, profile=RiskProfile.CAPITAL_PRESERVATION),
                base_res,
                policy_sha,
            ),
            (
                "eval_now_utc",
                dataclasses.replace(req, eval_now_utc=NOW + timedelta(seconds=1)),
                base_res,
                policy_sha,
            ),
            # 2) All 8 cost components + sources + provenances
            (
                "loss_per_lot_at_sl",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, loss_per_lot_at_sl=Money(Decimal("100.01"), "GBP")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "loss_source",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, loss_source=LossCalculationSource.MT5_ORDER_CALC_PROFIT
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "entry_spread_adj_per_lot",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, entry_spread_adj_per_lot=Money(Decimal("6.01"), "USD")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "entry_spread_provenance.source_ref",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        entry_spread_provenance=dataclasses.replace(
                            c.entry_spread_provenance, source_ref="spr-in-2"
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "entry_spread_provenance.zero_confirmation",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        entry_spread_provenance=dataclasses.replace(
                            c.entry_spread_provenance, zero_confirmation=zero_conf
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "exit_spread_adj_per_lot",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, exit_spread_adj_per_lot=Money(Decimal("6.01"), "USD")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "exit_spread_provenance.captured_at_utc",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        exit_spread_provenance=dataclasses.replace(
                            c.exit_spread_provenance, captured_at_utc=SHIFTED
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "commission_schedule_mode",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        commission_schedule_mode=(
                            CommissionScheduleMode.PER_LOT_PLUS_TOPUP
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "commission_entry_per_lot",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, commission_entry_per_lot=Money(Decimal("3.01"), "USD")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "commission_entry_provenance.source_ref",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        commission_entry_provenance=dataclasses.replace(
                            c.commission_entry_provenance, source_ref="fee-in-2"
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "commission_exit_per_lot",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, commission_exit_per_lot=Money(Decimal("3.01"), "USD")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "commission_exit_provenance.source_ref",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        commission_exit_provenance=dataclasses.replace(
                            c.commission_exit_provenance, source_ref="fee-out-2"
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "swap_allowance_per_lot",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, swap_allowance_per_lot=Money(Decimal("0.01"), "USD")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "swap_provenance.source_ref",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        swap_provenance=dataclasses.replace(
                            c.swap_provenance, source_ref="swap-2"
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "slippage_buffer_per_lot",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, slippage_buffer_per_lot=Money(Decimal("5.01"), "USD")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "slippage_provenance.sample_count",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        slippage_provenance=dataclasses.replace(
                            c.slippage_provenance, sample_count=10
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "exec_uncertainty_buffer_per_lot",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        exec_uncertainty_buffer_per_lot=Money(
                            Decimal("2.01"), "USD"
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "exec_uncertainty_provenance.policy_version",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        exec_uncertainty_provenance=dataclasses.replace(
                            c.exec_uncertainty_provenance,
                            policy_version="policy-alt",
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "margin_per_lot",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, margin_per_lot=Money(Decimal("1201.00"), "USD")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "margin_source",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c, margin_source=MarginCalculationSource.MT5_ORDER_CALC_MARGIN
                    ),
                ),
                base_res,
                policy_sha,
            ),
            # 3) fixed_order_cost_items
            (
                "fixed_order_cost_items.empty",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(c, fixed_order_cost_items=()),
                ),
                base_res,
                policy_sha,
            ),
            (
                "fixed_order_cost_items.amount",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        fixed_order_cost_items=(
                            dataclasses.replace(
                                fi, amount=Money(Decimal("1.01"), "USD")
                            ),
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "fixed_order_cost_items.category",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        fixed_order_cost_items=(
                            dataclasses.replace(
                                fi, category=FixedOrderCostCategory.CLEARING_FLAT_FEE
                            ),
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "fixed_order_cost_items.source_ref",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        fixed_order_cost_items=(
                            dataclasses.replace(fi, source_ref="flat-fee-v2"),
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "fixed_order_cost_items.overlap_key",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        fixed_order_cost_items=(
                            dataclasses.replace(fi, per_lot_overlap_key="comm-1"),
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "fixed_order_cost_items.topup_flag",
                dataclasses.replace(
                    req,
                    costs=dataclasses.replace(
                        c,
                        fixed_order_cost_items=(
                            dataclasses.replace(fi, topup_excludes_per_lot_base=True),
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            # 4) broker_spec
            (
                "broker_spec.spec_version",
                dataclasses.replace(
                    req,
                    broker_spec=dataclasses.replace(bs, spec_version="spec-v2.1"),
                ),
                base_res,
                policy_sha,
            ),
            (
                "broker_spec.contract_size",
                dataclasses.replace(
                    req,
                    broker_spec=dataclasses.replace(
                        bs, contract_size=Decimal("10000")
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "broker_spec.tick_size",
                dataclasses.replace(
                    req,
                    broker_spec=dataclasses.replace(bs, tick_size=Decimal("0.0001")),
                ),
                base_res,
                policy_sha,
            ),
            (
                "broker_spec.tick_value",
                dataclasses.replace(
                    req,
                    broker_spec=dataclasses.replace(bs, tick_value=Decimal("1.01")),
                ),
                base_res,
                policy_sha,
            ),
            (
                "broker_spec.volume_step",
                dataclasses.replace(
                    req,
                    broker_spec=dataclasses.replace(bs, volume_step=Decimal("0.02")),
                ),
                base_res,
                policy_sha,
            ),
            (
                "broker_spec.stops_level",
                dataclasses.replace(
                    req,
                    broker_spec=dataclasses.replace(bs, stops_level=Decimal("11")),
                ),
                base_res,
                policy_sha,
            ),
            (
                "broker_spec.margin_calc_mode",
                dataclasses.replace(
                    req,
                    broker_spec=dataclasses.replace(
                        bs, margin_calc_mode=MarginCalcMode.CFD
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "broker_spec.captured_at_utc",
                dataclasses.replace(
                    req,
                    broker_spec=dataclasses.replace(bs, captured_at_utc=SHIFTED),
                ),
                base_res,
                policy_sha,
            ),
            # 5) FX inputs (fx_quotes) & selected_fx_quotes paths
            (
                "fx_quotes.quote_id",
                dataclasses.replace(
                    req, fx_quotes=(dataclasses.replace(q0, quote_id="fx-2"),)
                ),
                base_res,
                policy_sha,
            ),
            (
                "fx_quotes.bid",
                dataclasses.replace(
                    req, fx_quotes=(dataclasses.replace(q0, bid=Decimal("1.2699")),)
                ),
                base_res,
                policy_sha,
            ),
            (
                "fx_quotes.ask",
                dataclasses.replace(
                    req, fx_quotes=(dataclasses.replace(q0, ask=Decimal("1.2801")),)
                ),
                base_res,
                policy_sha,
            ),
            (
                "fx_quotes.orientation",
                dataclasses.replace(
                    req,
                    fx_quotes=(
                        dataclasses.replace(
                            q0, orientation=FxQuoteOrientation.INVERSE
                        ),
                    ),
                ),
                base_res,
                policy_sha,
            ),
            (
                "fx_quotes.mapping_ref",
                dataclasses.replace(
                    req,
                    fx_quotes=(dataclasses.replace(q0, mapping_ref="map-alt"),),
                ),
                base_res,
                policy_sha,
            ),
            (
                "fx_quotes.captured_at_utc",
                dataclasses.replace(
                    req,
                    fx_quotes=(dataclasses.replace(q0, captured_at_utc=SHIFTED),),
                ),
                base_res,
                policy_sha,
            ),
            (
                "selected_fx_quotes.selected_side",
                req,
                dataclasses.replace(
                    base_res,
                    selected_fx_quotes=(
                        dataclasses.replace(sel0, selected_side="BID"),
                    ),
                ),
                policy_sha,
            ),
            (
                "selected_fx_quotes.selected_rate",
                req,
                dataclasses.replace(
                    base_res,
                    selected_fx_quotes=(
                        dataclasses.replace(sel0, selected_rate="1.2801"),
                    ),
                ),
                policy_sha,
            ),
            (
                "selected_fx_quotes.priority_rank",
                req,
                dataclasses.replace(
                    base_res,
                    selected_fx_quotes=(
                        dataclasses.replace(sel0, priority_rank=sel0.priority_rank + 1),
                    ),
                ),
                policy_sha,
            ),
            (
                "selected_fx_quotes.converted_items_count",
                req,
                dataclasses.replace(
                    base_res,
                    selected_fx_quotes=(
                        dataclasses.replace(
                            sel0, converted_items_count=sel0.converted_items_count + 1
                        ),
                    ),
                ),
                policy_sha,
            ),
            # 6) Policy & decision output fields
            (
                "policy_content_sha256",
                req,
                base_res,
                "f" * 64,
            ),
            (
                "policy_version",
                req,
                dataclasses.replace(base_res, policy_version="policy-v9.9.9"),
                policy_sha,
            ),
            (
                "approved",
                req,
                dataclasses.replace(base_res, approved=False),
                policy_sha,
            ),
            (
                "approved_volume",
                req,
                dataclasses.replace(base_res, approved_volume="0.02"),
                policy_sha,
            ),
            (
                "exact_total_risk_account_ccy",
                req,
                dataclasses.replace(base_res, exact_total_risk_account_ccy="9.99"),
                policy_sha,
            ),
            (
                "required_margin_account_ccy",
                req,
                dataclasses.replace(base_res, required_margin_account_ccy="99.99"),
                policy_sha,
            ),
        ]

        for label, mutated_req, mutated_res, mutated_sha in cases:
            with self.subTest(field=label):
                digest = compute_evaluation_digest_sha256(
                    mutated_req, mutated_res, mutated_sha
                )
                self.assertNotEqual(
                    digest,
                    base_digest,
                    f"mutation '{label}' did not change evaluation digest",
                )


if __name__ == "__main__":
    unittest.main()
