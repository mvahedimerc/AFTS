"""Unit tests for Phase 1 Decimal primitives, Risk Engine, TST-VOL-01..11, and shared vectors.

Written with stdlib unittest so they execute identically under BOTH
`python3 -m unittest` (no third-party deps) and `pytest`.
"""

from __future__ import annotations

import json
import unittest
from decimal import Decimal
from pathlib import Path

from core.domain.models import (
    PriceBasis,
    ProfitCalcMode,
    RiskProfile,
    RiskRejectionCode,
    SlippageFallbackMode,
    SlippageSource,
)
from core.financial.decimal_math import (
    DECIMAL_PRECISION,
    FinancialMathError,
    floor_to_volume_ladder,
    format_exact,
    is_on_volume_ladder,
    round_cost_ceiling,
    to_decimal,
)
from core.risk.engine import (
    BrokerSpecSnapshot,
    RiskEvaluationRequest,
    SlippagePolicyConfig,
    TradeCostInputs,
    estimate_slippage_buffer,
    evaluate_trade_risk,
)

VECTORS_PATH = Path(__file__).resolve().parents[2] / "contracts" / "fixtures" / "risk_calculation_vectors.json"


def _base_spec(**overrides: object) -> BrokerSpecSnapshot:
    defaults: dict[str, object] = {
        "symbol": "EURUSD",
        "account_currency": "USD",
        "profit_currency": "USD",
        "volume_min": Decimal("0.01"),
        "volume_max": Decimal("10.00"),
        "volume_step": Decimal("0.01"),
        "symbol_volume_limit": Decimal("5.00"),
        "contract_size": Decimal("100000"),
        "tick_size": Decimal("0.00001"),
        "tick_value": Decimal("1.00"),
        "profit_calc_mode": ProfitCalcMode.FOREX,
        "stops_level": Decimal("10"),
        "fx_rate_to_account": Decimal("1.00"),
        "is_fresh": True,
        "spec_version": "spec-v1",
    }
    defaults.update(overrides)
    return BrokerSpecSnapshot(**defaults)  # type: ignore[arg-type]


def _base_costs(**overrides: object) -> TradeCostInputs:
    defaults: dict[str, object] = {
        "loss_per_lot_at_sl_quote_ccy": Decimal("200.00"),
        "entry_spread_adj_per_lot": Decimal("0.00"),
        "exit_spread_adj_per_lot": Decimal("0.00"),
        "commission_entry_per_lot": Decimal("3.50"),
        "commission_exit_per_lot": Decimal("3.50"),
        "swap_allowance_per_lot": Decimal("1.00"),
        "slippage_buffer_per_lot": Decimal("5.00"),
        "exec_uncertainty_buffer_per_lot": Decimal("2.00"),
        "fixed_order_costs": Decimal("0.50"),
        "margin_per_lot": Decimal("1000.00"),
        "commission_is_known": True,
    }
    defaults.update(overrides)
    return TradeCostInputs(**defaults)  # type: ignore[arg-type]


class TestDecimalPrimitivesAndLadder(unittest.TestCase):
    def test_precision_at_least_28_digits(self) -> None:
        self.assertGreaterEqual(DECIMAL_PRECISION, 28)

    def test_rejects_implicit_binary_float(self) -> None:
        with self.assertRaises(TypeError):
            to_decimal(0.1, field_name="price")

    def test_rejects_bool_none_nan_inf(self) -> None:
        for bad in (True, False, None):
            with self.assertRaises(TypeError):
                to_decimal(bad, field_name="bad")
        for bad_str in ("NaN", "Infinity", "-Infinity", "", "abc"):
            with self.assertRaises(FinancialMathError):
                to_decimal(bad_str, field_name="bad_str")

    def test_round_cost_ceiling_conservative(self) -> None:
        self.assertEqual(round_cost_ceiling(Decimal("4.001")), Decimal("4.01"))
        self.assertEqual(round_cost_ceiling(Decimal("4.000")), Decimal("4.00"))

    def test_format_exact_no_hardcoded_to_fixed_2(self) -> None:
        self.assertEqual(format_exact(Decimal("0.0303")), "0.0303")
        self.assertEqual(format_exact(Decimal("0.10"), min_decimals=2), "0.10")

    def test_tst_vol_01_to_05_from_shared_fixture(self) -> None:
        fixture = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        for vec in fixture["ladder_vectors"]:
            with self.subTest(vector=vec["id"]):
                if vec["expected_error"] is not None:
                    with self.assertRaises(FinancialMathError) as ctx:
                        floor_to_volume_ladder(
                            vec["upper_bound"],
                            vec["volume_min"],
                            vec["volume_step"],
                        )
                    self.assertEqual(ctx.exception.code.value, vec["expected_error"])
                else:
                    actual = floor_to_volume_ladder(
                        vec["upper_bound"],
                        vec["volume_min"],
                        vec["volume_step"],
                    )
                    self.assertEqual(actual, Decimal(vec["expected_volume"]))
                    self.assertTrue(is_on_volume_ladder(actual, vec["volume_min"], vec["volume_step"]))

    def test_off_ladder_volume_rejected_in_check(self) -> None:
        self.assertFalse(is_on_volume_ladder(Decimal("0.25"), Decimal("0.10"), Decimal("0.25")))
        self.assertTrue(is_on_volume_ladder(Decimal("0.35"), Decimal("0.10"), Decimal("0.25")))


class TestRiskEngineFoundation(unittest.TestCase):
    def test_tst_vol_06_zero_risk_per_lot_rejected(self) -> None:
        req = RiskEvaluationRequest(
            profile=RiskProfile.CONTROLLED_GROWTH,
            equity=Decimal("2000.00"),
            open_position_risk=Decimal("0"),
            active_reserved_risk=Decimal("0"),
            free_margin_after_buffer=Decimal("1800.00"),
            price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
            broker_spec=_base_spec(),
            costs=_base_costs(loss_per_lot_at_sl_quote_ccy=Decimal("0")),
        )
        with self.assertRaises(FinancialMathError) as ctx:
            evaluate_trade_risk(req)
        self.assertEqual(ctx.exception.code, RiskRejectionCode.REJECT_INVALID_SPEC)

    def test_tst_vol_07_normal_mode_fixed_lot_invariant_to_equity(self) -> None:
        for equity in (Decimal("2000.00"), Decimal("5000.00"), Decimal("10000.00")):
            res = evaluate_trade_risk(
                RiskEvaluationRequest(
                    profile=RiskProfile.NORMAL,
                    equity=equity,
                    open_position_risk=Decimal("0"),
                    active_reserved_risk=Decimal("0"),
                    free_margin_after_buffer=equity,
                    price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
                    broker_spec=_base_spec(),
                    costs=_base_costs(),
                    fixed_demo_lot=Decimal("0.01"),
                )
            )
            self.assertTrue(res.approved)
            self.assertEqual(res.approved_volume, Decimal("0.01"))
            self.assertEqual(res.total_risk_account_ccy, Decimal("2.65"))

    def test_normal_mode_rejects_missing_or_off_ladder_fixed_lot(self) -> None:
        missing = evaluate_trade_risk(
            RiskEvaluationRequest(
                profile=RiskProfile.NORMAL,
                equity=Decimal("2000.00"),
                open_position_risk=Decimal("0"),
                active_reserved_risk=Decimal("0"),
                free_margin_after_buffer=Decimal("1800.00"),
                price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
                broker_spec=_base_spec(),
                costs=_base_costs(),
                fixed_demo_lot=None,
            )
        )
        self.assertFalse(missing.approved)
        self.assertEqual(missing.rejection_code, RiskRejectionCode.REJECT_FIXED_LOT_REQUIRED)

        off_ladder = evaluate_trade_risk(
            RiskEvaluationRequest(
                profile=RiskProfile.NORMAL,
                equity=Decimal("2000.00"),
                open_position_risk=Decimal("0"),
                active_reserved_risk=Decimal("0"),
                free_margin_after_buffer=Decimal("1800.00"),
                price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
                broker_spec=_base_spec(volume_min=Decimal("0.10"), volume_step=Decimal("0.25")),
                costs=_base_costs(loss_per_lot_at_sl_quote_ccy=Decimal("5.00")),
                fixed_demo_lot=Decimal("0.25"),
            )
        )
        self.assertFalse(off_ladder.approved)
        self.assertEqual(off_ladder.rejection_code, RiskRejectionCode.REJECT_FIXED_LOT_OFF_LADDER)

    def test_tst_vol_10_spread_double_count_rejected(self) -> None:
        res = evaluate_trade_risk(
            RiskEvaluationRequest(
                profile=RiskProfile.CONTROLLED_GROWTH,
                equity=Decimal("2000.00"),
                open_position_risk=Decimal("0"),
                active_reserved_risk=Decimal("0"),
                free_margin_after_buffer=Decimal("1800.00"),
                price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
                broker_spec=_base_spec(),
                costs=_base_costs(entry_spread_adj_per_lot=Decimal("5.00")),
            )
        )
        self.assertFalse(res.approved)
        self.assertEqual(res.rejection_code, RiskRejectionCode.REJECT_SPREAD_DOUBLE_COUNT)

    def test_tst_vol_11_unknown_or_stale_broker_spec_rejected(self) -> None:
        unknown_mode = evaluate_trade_risk(
            RiskEvaluationRequest(
                profile=RiskProfile.NORMAL,
                equity=Decimal("2000.00"),
                open_position_risk=Decimal("0"),
                active_reserved_risk=Decimal("0"),
                free_margin_after_buffer=Decimal("1800.00"),
                price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
                broker_spec=_base_spec(profit_calc_mode=ProfitCalcMode.UNKNOWN),
                costs=_base_costs(),
                fixed_demo_lot=Decimal("0.01"),
            )
        )
        self.assertFalse(unknown_mode.approved)
        self.assertEqual(unknown_mode.rejection_code, RiskRejectionCode.REJECT_INVALID_BROKER_SPEC)

        missing_fx = evaluate_trade_risk(
            RiskEvaluationRequest(
                profile=RiskProfile.NORMAL,
                equity=Decimal("2000.00"),
                open_position_risk=Decimal("0"),
                active_reserved_risk=Decimal("0"),
                free_margin_after_buffer=Decimal("1800.00"),
                price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
                broker_spec=_base_spec(fx_rate_to_account=None),
                costs=_base_costs(),
                fixed_demo_lot=Decimal("0.01"),
            )
        )
        self.assertFalse(missing_fx.approved)
        self.assertEqual(missing_fx.rejection_code, RiskRejectionCode.REJECT_INVALID_BROKER_SPEC)

        stale = evaluate_trade_risk(
            RiskEvaluationRequest(
                profile=RiskProfile.NORMAL,
                equity=Decimal("2000.00"),
                open_position_risk=Decimal("0"),
                active_reserved_risk=Decimal("0"),
                free_margin_after_buffer=Decimal("1800.00"),
                price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
                broker_spec=_base_spec(is_fresh=False),
                costs=_base_costs(),
                fixed_demo_lot=Decimal("0.01"),
            )
        )
        self.assertFalse(stale.approved)
        self.assertEqual(stale.rejection_code, RiskRejectionCode.REJECT_INVALID_BROKER_SPEC)

        unknown_comm = evaluate_trade_risk(
            RiskEvaluationRequest(
                profile=RiskProfile.NORMAL,
                equity=Decimal("2000.00"),
                open_position_risk=Decimal("0"),
                active_reserved_risk=Decimal("0"),
                free_margin_after_buffer=Decimal("1800.00"),
                price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
                broker_spec=_base_spec(),
                costs=_base_costs(commission_is_known=False),
                fixed_demo_lot=Decimal("0.01"),
            )
        )
        self.assertFalse(unknown_comm.approved)
        self.assertEqual(unknown_comm.rejection_code, RiskRejectionCode.REJECT_UNKNOWN_COST)

    def test_shared_risk_vectors_vec_01_to_04(self) -> None:
        fixture = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        for vec in fixture["risk_vectors"]:
            with self.subTest(vector=vec["id"]):
                bs = vec["broker_spec"]
                c = vec["costs"]
                req = RiskEvaluationRequest(
                    profile=RiskProfile(vec["profile"]),
                    equity=Decimal(vec["equity"]),
                    open_position_risk=Decimal(vec["open_position_risk"]),
                    active_reserved_risk=Decimal(vec["active_reserved_risk"]),
                    free_margin_after_buffer=Decimal(vec["free_margin_after_buffer"]),
                    fixed_demo_lot=Decimal(vec["fixed_demo_lot"]) if vec["fixed_demo_lot"] is not None else None,
                    price_basis=PriceBasis(vec["price_basis"]),
                    broker_spec=BrokerSpecSnapshot(
                        symbol=bs["symbol"],
                        account_currency=bs["account_currency"],
                        profit_currency=bs["profit_currency"],
                        volume_min=Decimal(bs["volume_min"]),
                        volume_max=Decimal(bs["volume_max"]),
                        volume_step=Decimal(bs["volume_step"]),
                        symbol_volume_limit=Decimal(bs["symbol_volume_limit"]),
                        contract_size=Decimal(bs["contract_size"]),
                        tick_size=Decimal(bs["tick_size"]),
                        tick_value=Decimal(bs["tick_value"]),
                        profit_calc_mode=ProfitCalcMode(bs["profit_calc_mode"]),
                        stops_level=Decimal(bs["stops_level"]),
                        fx_rate_to_account=Decimal(bs["fx_rate_to_account"]),
                        is_fresh=bool(bs["is_fresh"]),
                    ),
                    costs=TradeCostInputs(
                        loss_per_lot_at_sl_quote_ccy=Decimal(c["loss_per_lot_at_sl_quote_ccy"]),
                        entry_spread_adj_per_lot=Decimal(c["entry_spread_adj_per_lot"]),
                        exit_spread_adj_per_lot=Decimal(c["exit_spread_adj_per_lot"]),
                        commission_entry_per_lot=Decimal(c["commission_entry_per_lot"]),
                        commission_exit_per_lot=Decimal(c["commission_exit_per_lot"]),
                        swap_allowance_per_lot=Decimal(c["swap_allowance_per_lot"]),
                        slippage_buffer_per_lot=Decimal(c["slippage_buffer_per_lot"]),
                        exec_uncertainty_buffer_per_lot=Decimal(c["exec_uncertainty_buffer_per_lot"]),
                        fixed_order_costs=Decimal(c["fixed_order_costs"]),
                        margin_per_lot=Decimal(c["margin_per_lot"]),
                    ),
                )
                res = evaluate_trade_risk(req)
                self.assertEqual(res.approved, vec["expected_approved"])
                if vec["expected_approved"]:
                    self.assertEqual(res.approved_volume, Decimal(vec["expected_volume"]))
                    self.assertEqual(res.total_risk_account_ccy, Decimal(vec["expected_total_risk"]))
                else:
                    self.assertEqual(res.rejection_code.value if res.rejection_code else None, vec["expected_error"])


class TestSlippageBufferPolicy(unittest.TestCase):
    def test_insufficient_data_engineering_default_fallback(self) -> None:
        policy = SlippagePolicyConfig(
            min_slippage_samples=30,
            fallback_mode=SlippageFallbackMode.CONSERVATIVE_DEFAULT,
            engineering_default_buffer_per_lot=Decimal("6.50"),
            max_slippage_tolerance_per_lot=Decimal("20.00"),
        )
        est = estimate_slippage_buffer([Decimal("1.00")] * 5, policy)
        self.assertTrue(est.approved)
        self.assertEqual(est.source, SlippageSource.ENGINEERING_DEFAULT)
        self.assertEqual(est.buffer_per_lot, Decimal("6.50"))

    def test_insufficient_data_reject_mode(self) -> None:
        policy = SlippagePolicyConfig(
            min_slippage_samples=30,
            fallback_mode=SlippageFallbackMode.REJECT_INSUFFICIENT_DATA,
        )
        est = estimate_slippage_buffer([Decimal("1.00")] * 5, policy)
        self.assertFalse(est.approved)
        self.assertEqual(est.rejection_code, RiskRejectionCode.REJECT_SLIPPAGE_INSUFFICIENT_DATA)

    def test_empirical_p95_exceeds_tolerance_rejected_for_entry_allowed_for_emergency(self) -> None:
        samples = [Decimal("5.00")] * 28 + [Decimal("30.00"), Decimal("35.00")]
        policy = SlippagePolicyConfig(
            min_slippage_samples=30,
            percentile=Decimal("95"),
            max_slippage_tolerance_per_lot=Decimal("20.00"),
        )
        entry_est = estimate_slippage_buffer(samples, policy, is_emergency_exit=False)
        self.assertFalse(entry_est.approved)
        self.assertEqual(entry_est.source, SlippageSource.EMPIRICAL_DEMO)
        self.assertEqual(entry_est.rejection_code, RiskRejectionCode.REJECT_SLIPPAGE_TOLERANCE)

        exit_est = estimate_slippage_buffer(samples, policy, is_emergency_exit=True)
        self.assertTrue(exit_est.approved)
        self.assertEqual(exit_est.buffer_per_lot, Decimal("30.00"))


if __name__ == "__main__":
    unittest.main()
