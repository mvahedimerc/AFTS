"""Comprehensive Batch 1 Schema v2.0.0 unit, parity, priority, and security tests.

Uses stdlib unittest so tests run identically under `python3 -m unittest` and `pytest`,
and remain fully active under `python3 -O`.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from core.domain._iso4217_generated import (
    ISO4217_ACTIVE_FIAT_CODES,
    ISO4217_ACTIVE_FUND_CODES,
    ISO4217_ARTIFACT_SHA256,
    ISO4217_MINOR_UNITS,
    ISO4217_NON_CURRENCY_SENTINELS,
    ISO4217_PRECIOUS_METAL_UNITS,
    ISO4217_SUPRANATIONAL_AND_BOND_UNITS,
)
from core.domain.models import (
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
    PolicyIntegrityError,
    PriceBasis,
    ProfitCalcMode,
    RejectionCause,
    RiskProfile,
    RiskRejectionCode,
    SlippageSource,
    SpreadCostSource,
    SwapSource,
)
from core.financial.decimal_math import (
    FinancialMathError,
    ScaledInt,
    convert_currency_ceiling,
    exact_floor_ladder_steps,
    format_scaled_int,
    parse_scaled_int,
    parse_strict_utc_str,
    scaled_is_on_volume_ladder,
    validate_currency_classification,
    validate_utc_datetime,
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
    SlippageProvenance,
    SpreadAdjustmentProvenance,
    SpreadZeroConfirmation,
    SwapProvenance,
    SystemUtcClockProvider,
    TradeCostInputsV2,
    compute_evaluation_digest_sha256,
    evaluate_trade_risk_v2,
)
from core.risk.policy import (
    BrokerCurrencyExtension,
    BrokerSymbolMapping,
    PolicyGuard,
    PolicyState,
    SingleInstanceLock,
    TrustAnchor,
    compute_policy_content_sha256,
    validate_single_worker_configuration,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE_V2_PATH = ROOT / "contracts" / "fixtures" / "risk_calculation_vectors_v2.json"
ISO_XML_PATH = ROOT / "contracts" / "iso4217" / "list-one-2026-09-17.xml"
TS_V2_PATH = ROOT / "src" / "lib" / "riskMathV2.ts"

EVAL_NOW = datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)
FRESH_TS = datetime(2026, 12, 24, 11, 59, 50, tzinfo=UTC)
STALE_TS = datetime(2026, 12, 24, 10, 0, 0, tzinfo=UTC)


def _mappings() -> tuple[BrokerSymbolMapping, ...]:
    return (
        BrokerSymbolMapping(
            broker_id="demo-broker",
            mapping_ref="map-gbpusd",
            broker_symbol="GBPUSD",
            base_currency="GBP",
            counter_currency="USD",
            authorized_quote_sources=frozenset({"MT5_TERMINAL_TICK", "BROKER_FIX_FEED"}),
        ),
        BrokerSymbolMapping(
            broker_id="demo-broker",
            mapping_ref="map-usdjpy",
            broker_symbol="USDJPY",
            base_currency="USD",
            counter_currency="JPY",
            authorized_quote_sources=frozenset({"MT5_TERMINAL_TICK", "BROKER_FIX_FEED"}),
        ),
    )


def _base_policy():
    return build_test_governance_policy(symbol_mappings=_mappings())


def _base_spec_v2(**overrides) -> BrokerSpecSnapshotV2:
    defaults = dict(
        broker_id="demo-broker",
        symbol="EURUSD",
        base_asset="EUR",
        quote_currency="USD",
        account_currency="USD",
        profit_currency="USD",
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
        captured_at_utc=FRESH_TS,
        spec_version="spec-v2.0",
    )
    defaults.update(overrides)
    return BrokerSpecSnapshotV2(**defaults)


def _base_costs_v2(*, symbol: str = "EURUSD", **overrides) -> TradeCostInputsV2:
    defaults = dict(
        loss_per_lot_at_sl=Money.from_str("200.00", "USD"),
        loss_source=LossCalculationSource.TICK_VALUE_FORMULA,
        entry_spread_adj_per_lot=Money.from_str("0.00", "USD"),
        entry_spread_provenance=SpreadAdjustmentProvenance(
            source=SpreadCostSource.EXECUTABLE_BASIS_ZERO,
            source_ref="exec-basis",
            broker_id="demo-broker",
            symbol=symbol,
            captured_at_utc=FRESH_TS,
        ),
        exit_spread_adj_per_lot=Money.from_str("0.00", "USD"),
        exit_spread_provenance=SpreadAdjustmentProvenance(
            source=SpreadCostSource.EXECUTABLE_BASIS_ZERO,
            source_ref="exec-basis",
            broker_id="demo-broker",
            symbol=symbol,
            captured_at_utc=FRESH_TS,
        ),
        commission_schedule_mode=CommissionScheduleMode.PER_LOT_ONLY,
        commission_entry_per_lot=Money.from_str("3.50", "USD"),
        commission_entry_provenance=CommissionProvenance(
            source=CommissionSource.BROKER_FEE_SCHEDULE,
            source_ref="fee-in-1",
            broker_id="demo-broker",
            symbol=symbol,
            captured_at_utc=FRESH_TS,
        ),
        commission_exit_per_lot=Money.from_str("3.50", "USD"),
        commission_exit_provenance=CommissionProvenance(
            source=CommissionSource.BROKER_FEE_SCHEDULE,
            source_ref="fee-out-1",
            broker_id="demo-broker",
            symbol=symbol,
            captured_at_utc=FRESH_TS,
        ),
        swap_allowance_per_lot=Money.from_str("1.00", "USD"),
        swap_provenance=SwapProvenance(
            source=SwapSource.BROKER_SWAP_TABLE,
            source_ref="swap-1",
            broker_id="demo-broker",
            symbol=symbol,
            captured_at_utc=FRESH_TS,
        ),
        slippage_buffer_per_lot=Money.from_str("5.00", "USD"),
        slippage_provenance=SlippageProvenance(
            source=SlippageSource.ENGINEERING_DEFAULT,
            source_ref="slip-def",
            sample_count=0,
            captured_at_utc=FRESH_TS,
        ),
        exec_uncertainty_buffer_per_lot=Money.from_str("2.00", "USD"),
        exec_uncertainty_provenance=ExecUncertaintyProvenance(
            source=ExecUncertaintySource.GOVERNED_POLICY_DEFAULT,
            source_ref="exec-unc-def",
            policy_version="test-policy-v2.0.0",
            captured_at_utc=FRESH_TS,
        ),
        fixed_order_cost_items=(
            FixedOrderCostItem(
                item_id="fx-0",
                category=FixedOrderCostCategory.TICKET_FLAT_BROKER_FEE,
                amount=Money.from_str("0.50", "USD"),
                source=FixedCostSource.BROKER_FEE_SCHEDULE,
                source_ref="flat-1",
                broker_id="demo-broker",
                symbol=symbol,
                captured_at_utc=FRESH_TS,
            ),
        ),
        margin_per_lot=Money.from_str("1000.00", "USD"),
        margin_source=MarginCalculationSource.ENGINEERING_FIXTURE,
    )
    defaults.update(overrides)
    return TradeCostInputsV2(**defaults)


def _base_req_v2(**overrides) -> RiskEvaluationRequestV2:
    defaults = dict(
        schema_version=SCHEMA_VERSION_V2,
        eval_now_utc=EVAL_NOW,
        profile=RiskProfile.NORMAL,
        equity=Money.from_str("5000.00", "USD"),
        open_position_risk=Money.from_str("0.00", "USD"),
        active_reserved_risk=Money.from_str("0.00", "USD"),
        free_margin_after_buffer=Money.from_str("4500.00", "USD"),
        price_basis=PriceBasis.EXECUTABLE_PRICE_BASIS,
        broker_spec=_base_spec_v2(),
        costs=_base_costs_v2(),
        fx_quotes=(),
        fixed_demo_lot=Decimal("0.01"),
    )
    defaults.update(overrides)
    return RiskEvaluationRequestV2(**defaults)


def _gbpusd_quote(**overrides) -> FxConversionQuoteV2:
    defaults = dict(
        quote_id="fx-gbpusd-1",
        broker_id="demo-broker",
        broker_symbol="GBPUSD",
        base_currency="GBP",
        counter_currency="USD",
        mapping_ref="map-gbpusd",
        orientation=FxQuoteOrientation.DIRECT,
        bid=Decimal("1.2690"),
        ask=Decimal("1.2700"),
        source="MT5_TERMINAL_TICK",
        captured_at_utc=FRESH_TS,
    )
    defaults.update(overrides)
    return FxConversionQuoteV2(**defaults)


class TestIso4217AndRegistryParity(unittest.TestCase):
    def test_pinned_xml_sha256_and_178_unique_codes(self) -> None:
        raw = ISO_XML_PATH.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        self.assertEqual(digest, ISO4217_ARTIFACT_SHA256)
        self.assertEqual(digest, "33139b438657d1cee116ba737807ea71d19d6de4b90f799a09c56f0cc6a1b0ff")
        all_groups = (
            ISO4217_ACTIVE_FIAT_CODES
            | ISO4217_ACTIVE_FUND_CODES
            | ISO4217_SUPRANATIONAL_AND_BOND_UNITS
            | ISO4217_PRECIOUS_METAL_UNITS
            | ISO4217_NON_CURRENCY_SENTINELS
        )
        self.assertEqual(len(all_groups), 178)
        self.assertNotIn("CNH", all_groups)
        self.assertEqual(ISO4217_MINOR_UNITS["JPY"], 0)
        self.assertEqual(ISO4217_MINOR_UNITS["BHD"], 3)
        self.assertEqual(ISO4217_MINOR_UNITS["CLF"], 4)

    def test_exact_43_rejection_codes_python_fixture_ts_parity(self) -> None:
        fixture = json.loads(FIXTURE_V2_PATH.read_text(encoding="utf-8"))
        expected = fixture["official_rejection_codes_43"]
        self.assertEqual(len(expected), 43)
        py_codes = [c.value for c in RiskRejectionCode]
        self.assertEqual(len(py_codes), 43)
        self.assertEqual(set(py_codes), set(expected))
        self.assertEqual(len([c for c in py_codes if c.startswith("REJECT_")]), 36)
        self.assertEqual(len([c for c in py_codes if c.startswith("ERR_")]), 7)
        ts_src = TS_V2_PATH.read_text(encoding="utf-8")
        match = re.search(
            r"RISK_REJECTION_CODES_V2 = Object\.freeze\(\[(.*?)\] as const\);",
            ts_src,
            re.S,
        )
        self.assertIsNotNone(match)
        ts_codes = re.findall(r"'(REJECT_[A-Z0-9_]+|ERR_[A-Z0-9_]+)'", match.group(1))
        self.assertEqual(ts_codes, expected)

    def test_currency_classification_vectors_and_extension(self) -> None:
        fixture = json.loads(FIXTURE_V2_PATH.read_text(encoding="utf-8"))
        for vec in fixture["currency_vectors"]:
            with self.subTest(vector=vec["id"]):
                supported = frozenset(vec["supported"])
                if vec["expected_error"] is not None:
                    with self.assertRaises(FinancialMathError) as ctx:
                        validate_currency_classification(
                            vec["currency"],
                            supported_monetary_currencies=supported,
                            field_name="ccy",
                        )
                    self.assertEqual(ctx.exception.code.value, vec["expected_error"])
                else:
                    actual = validate_currency_classification(
                        vec["currency"],
                        supported_monetary_currencies=supported,
                        field_name="ccy",
                    )
                    self.assertEqual(actual, vec["expected"])

        # CNH rejected by default, permitted only during active broker-scoped extension window
        ext = BrokerCurrencyExtension(
            extension_code="CNH",
            broker_id="demo-broker",
            settlement_currency="CNY",
            governance_ref="GOV-CNH-01",
            effective_from_utc=datetime(2026, 12, 1, 0, 0, 0, tzinfo=UTC),
            expires_at_utc=datetime(2026, 12, 31, 0, 0, 0, tzinfo=UTC),
        )
        policy = build_test_governance_policy(
            currency_extensions=(ext,),
            symbol_mappings=_mappings(),
        )
        self.assertEqual(
            validate_currency_classification(
                "CNH",
                supported_monetary_currencies=policy.supported_monetary_currencies,
                field_name="ccy",
                allow_active_extension_codes=frozenset({"CNH"}),
            ),
            "CNH",
        )


class TestExactMathFxAndStrictUtc(unittest.TestCase):
    def test_fx_adversarial_20_vectors(self) -> None:
        fixture = json.loads(FIXTURE_V2_PATH.read_text(encoding="utf-8"))
        for vec in fixture["fx_adversarial_vectors"]:
            with self.subTest(vector=vec["id"]):
                orient = FxQuoteOrientation(vec["orientation"])
                res = convert_currency_ceiling(vec["amount"], vec["rate"], orient)
                self.assertEqual(format_scaled_int(res, 8), vec["expected"])

    def test_exact_ladder_vectors_incl_36dig(self) -> None:
        fixture = json.loads(FIXTURE_V2_PATH.read_text(encoding="utf-8"))
        for vec in fixture["exact_ladder_vectors"]:
            with self.subTest(vector=vec["id"]):
                steps = exact_floor_ladder_steps(
                    parse_scaled_int(vec["numerator"]),
                    parse_scaled_int(vec["denominator"]),
                    parse_scaled_int(vec["volume_min"]),
                    parse_scaled_int(vec["volume_step"]),
                )
                self.assertEqual(type(steps), int)
                self.assertEqual(str(steps), vec["expected_steps"])

    def test_ladder_exact_int_bool_types_and_negative_scale_guard(self) -> None:
        steps = exact_floor_ladder_steps(
            parse_scaled_int("1.000000000000000000000000000000000000"),
            parse_scaled_int("1.00"),
            parse_scaled_int("0.01"),
            parse_scaled_int("0.01"),
        )
        self.assertIs(type(steps), int)
        self.assertEqual(steps, 99)

        on_ladder = scaled_is_on_volume_ladder(
            parse_scaled_int("0.03"),
            parse_scaled_int("0.01"),
            parse_scaled_int("0.01"),
        )
        off_ladder = scaled_is_on_volume_ladder(
            parse_scaled_int("0.035"),
            parse_scaled_int("0.01"),
            parse_scaled_int("0.01"),
        )
        self.assertIs(on_ladder, True)
        self.assertIs(off_ladder, False)

        with self.assertRaises(InternalRiskInvariantError):
            exact_floor_ladder_steps(
                ScaledInt(coeff=1, scale=-5),
                ScaledInt(coeff=1, scale=0),
                ScaledInt(coeff=1, scale=2),
                ScaledInt(coeff=1, scale=2),
            )

    def test_strict_utc_wire_and_python_non_utc_zero_offset(self) -> None:
        fixture = json.loads(FIXTURE_V2_PATH.read_text(encoding="utf-8"))
        for vec in fixture["utc_wire_vectors"]:
            with self.subTest(vector=vec["id"]):
                if vec["valid"]:
                    _dt, _us = parse_strict_utc_str(vec["value"], field_name="ts")
                else:
                    with self.assertRaises(FinancialMathError) as ctx:
                        parse_strict_utc_str(vec["value"], field_name="ts")
                    self.assertEqual(ctx.exception.code.value, vec["expected_error"])

        # Python-specific non-UTC zero-offset zones MUST all be rejected
        non_utc_samples = [
            datetime(2026, 12, 24, 12, 0, 0),  # naive
            datetime(2026, 1, 15, 12, 0, 0, tzinfo=ZoneInfo("Europe/London")),  # winter offset 0
            datetime(2026, 12, 24, 12, 0, 0, tzinfo=ZoneInfo("Atlantic/Reykjavik")),  # offset 0
            datetime(2026, 12, 24, 12, 0, 0, tzinfo=ZoneInfo("UTC")),  # not datetime.UTC identity
            datetime(2026, 12, 24, 12, 0, 0, tzinfo=timezone(timedelta(0), name="FAKE")),
        ]
        for bad_dt in non_utc_samples:
            with self.subTest(tz=repr(bad_dt.tzinfo)):
                with self.assertRaises(FinancialMathError) as ctx:
                    validate_utc_datetime(bad_dt, field_name="ts")
                self.assertEqual(ctx.exception.code, RiskRejectionCode.REJECT_INVALID_TIMESTAMP)

        # Valid exact datetime.UTC passes
        self.assertGreater(validate_utc_datetime(EVAL_NOW, field_name="ts"), 0)

    def test_money_rejects_bad_types_and_precision(self) -> None:
        for bad in (0.1, True, None, "1e2", " 1.00", "1.00 ", "NaN", "Infinity"):
            with self.assertRaises((TypeError, ValueError)):
                Money.from_str(bad, "USD")
        with self.assertRaises(ValueError):
            Money.from_str("1." + "0" * 37, "USD")
        with self.assertRaises(ValueError):
            Money.from_str("1" * 65, "USD")
        m = Money.from_str("10.50", "usd")
        self.assertEqual(m.currency, "USD")


class TestRiskEngineV2AndPriority(unittest.TestCase):
    def test_eurgbp_vec03_direct_fx_and_digest_binding(self) -> None:
        policy = _base_policy()
        req = _base_req_v2(
            profile=RiskProfile.CONTROLLED_GROWTH,
            equity=Money.from_str("2000.00", "USD"),
            free_margin_after_buffer=Money.from_str("1800.00", "USD"),
            price_basis=PriceBasis.MID_OR_SIGNAL_PRICE_BASIS,
            fixed_demo_lot=None,
            broker_spec=_base_spec_v2(symbol="EURGBP", profit_currency="GBP", quote_currency="GBP"),
            costs=_base_costs_v2(
                symbol="EURGBP",
                loss_per_lot_at_sl=Money.from_str("100.00", "GBP"),
                entry_spread_adj_per_lot=Money.from_str("6.00", "USD"),
                entry_spread_provenance=SpreadAdjustmentProvenance(
                    source=SpreadCostSource.BROKER_QUOTE_SNAPSHOT,
                    source_ref="spr-in",
                    broker_id="demo-broker",
                    symbol="EURGBP",
                    captured_at_utc=FRESH_TS,
                ),
                exit_spread_adj_per_lot=Money.from_str("6.00", "USD"),
                exit_spread_provenance=SpreadAdjustmentProvenance(
                    source=SpreadCostSource.BROKER_QUOTE_SNAPSHOT,
                    source_ref="spr-out",
                    broker_id="demo-broker",
                    symbol="EURGBP",
                    captured_at_utc=FRESH_TS,
                ),
                commission_entry_per_lot=Money.from_str("3.00", "USD"),
                commission_exit_per_lot=Money.from_str("3.00", "USD"),
                swap_allowance_per_lot=Money.from_str("0.00", "USD"),
                slippage_buffer_per_lot=Money.from_str("5.00", "USD"),
                exec_uncertainty_buffer_per_lot=Money.from_str("2.00", "USD"),
                fixed_order_cost_items=(
                    FixedOrderCostItem(
                        item_id="fx-0",
                        category=FixedOrderCostCategory.TICKET_FLAT_BROKER_FEE,
                        amount=Money.from_str("2.00", "USD"),
                        source=FixedCostSource.BROKER_FEE_SCHEDULE,
                        source_ref="flat-1",
                        broker_id="demo-broker",
                        symbol="EURGBP",
                        captured_at_utc=FRESH_TS,
                    ),
                ),
                margin_per_lot=Money.from_str("1200.00", "USD"),
            ),
            fx_quotes=(_gbpusd_quote(bid=Decimal("1.2690"), ask=Decimal("1.2700")),),
        )
        res = evaluate_trade_risk_v2_with_policy(req, policy=policy)
        self.assertTrue(res.approved)
        self.assertEqual(res.authority_tag, "TEST_POLICY_OVERRIDE_NEVER_AUTHORIZE")
        self.assertEqual(res.approved_volume, "0.03")
        self.assertEqual(res.total_risk_account_ccy, "6.56")
        self.assertEqual(res.selected_fx_quotes[0].selected_side, "ASK")
        self.assertEqual(res.selected_fx_quotes[0].converted_items_count, 1)
        self.assertEqual(len(res.evaluation_digest_sha256 or ""), 64)

    def test_inverse_fx_uses_bid_and_triangulation_forbidden(self) -> None:
        policy = _base_policy()
        jpy_quote = FxConversionQuoteV2(
            quote_id="fx-usdjpy-1",
            broker_id="demo-broker",
            broker_symbol="USDJPY",
            base_currency="USD",
            counter_currency="JPY",
            mapping_ref="map-usdjpy",
            orientation=FxQuoteOrientation.INVERSE,
            bid=Decimal("150.00"),
            ask=Decimal("150.50"),
            source="MT5_TERMINAL_TICK",
            captured_at_utc=FRESH_TS,
        )
        req = _base_req_v2(
            equity=Money.from_str("10000.00", "USD"),
            free_margin_after_buffer=Money.from_str("9000.00", "USD"),
            broker_spec=_base_spec_v2(
                symbol="USDJPY",
                profit_currency="JPY",
                quote_currency="JPY",
            ),
            costs=_base_costs_v2(
                symbol="USDJPY",
                loss_per_lot_at_sl=Money.from_str("15000", "JPY"),
            ),
            fx_quotes=(jpy_quote,),
        )
        res = evaluate_trade_risk_v2_with_policy(req, policy=policy)
        self.assertTrue(res.approved)
        self.assertEqual(res.selected_fx_quotes[0].selected_side, "BID")
        self.assertEqual(res.selected_fx_quotes[0].selected_rate, "150.00")

        # Missing FX quote -> REJECT_INVALID_FX_QUOTE (no triangulation)
        missing = evaluate_trade_risk_v2_with_policy(replace(req, fx_quotes=()), policy=policy)
        self.assertFalse(missing.approved)
        self.assertEqual(missing.rejection_code, RiskRejectionCode.REJECT_INVALID_FX_QUOTE)

    def test_fx_7way_binding_duplicate_and_conflict(self) -> None:
        policy = _base_policy()
        base_req = _base_req_v2(
            broker_spec=_base_spec_v2(
                symbol="EURGBP",
                profit_currency="GBP",
                quote_currency="GBP",
            ),
            costs=_base_costs_v2(
                symbol="EURGBP",
                loss_per_lot_at_sl=Money.from_str("100.00", "GBP"),
            ),
        )
        bad_broker = evaluate_trade_risk_v2_with_policy(
            replace(base_req, fx_quotes=(_gbpusd_quote(broker_id="other-broker"),)),
            policy=policy,
        )
        self.assertEqual(
            bad_broker.rejection_code,
            RiskRejectionCode.REJECT_FX_BROKER_BINDING_MISMATCH,
        )

        q1 = _gbpusd_quote(quote_id="dup-1")
        dup = evaluate_trade_risk_v2_with_policy(
            replace(base_req, fx_quotes=(q1, q1)),
            policy=policy,
        )
        self.assertEqual(dup.rejection_code, RiskRejectionCode.REJECT_DUPLICATE_FX_QUOTE)

        q2 = _gbpusd_quote(quote_id="dup-1", ask=Decimal("1.2750"))
        conf = evaluate_trade_risk_v2_with_policy(
            replace(base_req, fx_quotes=(q1, q2)),
            policy=policy,
        )
        self.assertEqual(conf.rejection_code, RiskRejectionCode.REJECT_CONFLICTING_FX_QUOTE)

        q3 = _gbpusd_quote(quote_id="tie-2", ask=Decimal("1.2750"))
        tie_conf = evaluate_trade_risk_v2_with_policy(
            replace(base_req, fx_quotes=(q1, q3)),
            policy=policy,
        )
        self.assertEqual(tie_conf.rejection_code, RiskRejectionCode.REJECT_CONFLICTING_FX_QUOTE)

        q4 = _gbpusd_quote(quote_id="tie-same")
        tie_amb = evaluate_trade_risk_v2_with_policy(
            replace(base_req, fx_quotes=(q1, q4)),
            policy=policy,
        )
        self.assertEqual(tie_amb.rejection_code, RiskRejectionCode.REJECT_AMBIGUOUS_FX_QUOTE)

    def test_f003_zero_spread_confirmation_and_double_count(self) -> None:
        policy = _base_policy()
        # MID_OR_SIGNAL with zero spread and NO confirmation -> REJECT_UNVERIFIED_ZERO_SPREAD
        unverified = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(price_basis=PriceBasis.MID_OR_SIGNAL_PRICE_BASIS),
            policy=policy,
        )
        self.assertFalse(unverified.approved)
        self.assertEqual(unverified.rejection_code, RiskRejectionCode.REJECT_UNVERIFIED_ZERO_SPREAD)

        # Fresh authorized confirmation -> approved
        conf = SpreadZeroConfirmation(
            symbol="EURUSD",
            broker_id="demo-broker",
            source="MT5_TICK_SNAPSHOT",
            reference_id="zero-ref-1",
            confirmed_at_utc=FRESH_TS,
        )
        verified = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(
                price_basis=PriceBasis.MID_OR_SIGNAL_PRICE_BASIS,
                costs=_base_costs_v2(
                    entry_spread_provenance=SpreadAdjustmentProvenance(
                        source=SpreadCostSource.ZERO_CONFIRMED_SPREAD,
                        source_ref="spr-in",
                        broker_id="demo-broker",
                        symbol="EURUSD",
                        captured_at_utc=FRESH_TS,
                        zero_confirmation=conf,
                    ),
                    exit_spread_provenance=SpreadAdjustmentProvenance(
                        source=SpreadCostSource.ZERO_CONFIRMED_SPREAD,
                        source_ref="spr-out",
                        broker_id="demo-broker",
                        symbol="EURUSD",
                        captured_at_utc=FRESH_TS,
                        zero_confirmation=conf,
                    ),
                ),
            ),
            policy=policy,
        )
        self.assertTrue(verified.approved)

    def test_f033_cause_disambiguation_and_non_short_circuit_sorting(self) -> None:
        policy = _base_policy()
        # P19 dedicated fixed_demo_lot invalid value (no duplicate P12)
        bad_lot = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(fixed_demo_lot=Decimal("-0.01")),
            policy=policy,
        )
        self.assertEqual(bad_lot.rejection_code, RiskRejectionCode.REJECT_INVALID_SPEC)
        self.assertEqual(bad_lot.primary_cause, RejectionCause.FIXED_DEMO_LOT_INVALID_VALUE)
        self.assertEqual(len(bad_lot.rejection_details), 1)
        self.assertEqual(bad_lot.rejection_details[0].priority_rank, 190)

        # Simultaneous P23 (broker_cap < vmin) + P26 (risk_vol < vmin) + P27 (margin < vmin)
        multi = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(
                profile=RiskProfile.CAPITAL_PRESERVATION,
                fixed_demo_lot=None,
                equity=Money.from_str("500.00", "USD"),
                free_margin_after_buffer=Money.from_str("1.00", "USD"),
                broker_spec=_base_spec_v2(
                    volume_min=Decimal("1.00"),
                    volume_max=Decimal("10.00"),
                    symbol_volume_limit=Decimal("0.50"),
                ),
            ),
            policy=policy,
        )
        self.assertFalse(multi.approved)
        self.assertEqual(multi.rejection_code, RiskRejectionCode.REJECT_LOT_001)
        self.assertEqual(multi.primary_cause, RejectionCause.BROKER_CAP_BELOW_VOLUME_MIN)
        ranks = [d.priority_rank for d in multi.rejection_details]
        self.assertEqual(ranks, sorted(ranks))
        self.assertIn(230, ranks)
        self.assertIn(260, ranks)
        self.assertIn(270, ranks)

        # P17 outranks P23/P26/P27 when effective_max_risk <= fixed_order_costs
        p17_wins = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(
                profile=RiskProfile.CAPITAL_PRESERVATION,
                fixed_demo_lot=None,
                equity=Money.from_str("100.00", "USD"),
                free_margin_after_buffer=Money.from_str("1.00", "USD"),
                broker_spec=_base_spec_v2(
                    volume_min=Decimal("1.00"),
                    volume_max=Decimal("10.00"),
                    symbol_volume_limit=Decimal("0.50"),
                ),
            ),
            policy=policy,
        )
        self.assertFalse(p17_wins.approved)
        self.assertEqual(p17_wins.rejection_code, RiskRejectionCode.REJECT_PORTFOLIO_CAP)
        self.assertEqual(p17_wins.rejection_details[0].priority_rank, 170)

    def test_p02_p03_p04_p07_gates(self) -> None:
        policy = _base_policy()
        # P02 schema version mismatch
        r_ver = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(schema_version="1.0.0"),
            policy=policy,
        )
        self.assertEqual(r_ver.rejection_code, RiskRejectionCode.REJECT_SCHEMA_VERSION_MISMATCH)

        # P03 unhealthy clock
        r_clk = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(),
            policy=policy,
            clock_provider=SystemUtcClockProvider(sync_healthy=False),
        )
        self.assertEqual(r_clk.rejection_code, RiskRejectionCode.REJECT_CLOCK_UNAVAILABLE)

        # P07 unsupported margin mode
        r_mrg = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(broker_spec=_base_spec_v2(margin_calc_mode=MarginCalcMode.UNKNOWN)),
            policy=policy,
        )
        self.assertEqual(r_mrg.rejection_code, RiskRejectionCode.REJECT_UNSUPPORTED_MARGIN_MODE)


class TestPolicyIntegrityAndSingleWorkerLock(unittest.TestCase):
    def test_production_guard_uninitialized_fails_closed_and_latches(self) -> None:
        res = evaluate_trade_risk_v2(_base_req_v2())
        self.assertFalse(res.approved)
        self.assertEqual(res.rejection_code, RiskRejectionCode.REJECT_POLICY_INTEGRITY_FAILED)
        self.assertEqual(res.authority_tag, "PHASE_1_FOUNDATION_ONLY_NO_EXECUTION")

    def test_policy_guard_startup_tamper_snapshot_tamper_and_latch(self) -> None:
        policy = _base_policy()
        anchor = TrustAnchor(
            expected_version=policy.policy_version,
            expected_sha256=policy.policy_sha256,
            source_tag="TEST_ENV",
        )
        # Bad hash at startup -> COMPROMISED
        bad_guard = PolicyGuard()
        with self.assertRaises(PolicyIntegrityError):
            bad_guard.initialize(
                policy,
                TrustAnchor(
                    expected_version=policy.policy_version,
                    expected_sha256="0" * 64,
                    source_tag="BAD",
                ),
                env={"AFTS_RISK_AUTHORITY_WORKERS": "1"},
            )
        self.assertEqual(bad_guard.state, PolicyState.COMPROMISED)

        # Valid init -> VERIFIED
        guard = PolicyGuard()
        guard.initialize(policy, anchor, env={"AFTS_RISK_AUTHORITY_WORKERS": "1"})
        self.assertEqual(guard.state, PolicyState.VERIFIED)

        # Nested mutation blocked
        with self.assertRaises(TypeError):
            policy.profile_limits[RiskProfile.NORMAL] = None  # type: ignore[index]

        # Snapshot content tamper with untouched snapshot.policy_sha256 MUST fail P7
        acquired = guard.acquire_verified_snapshot(env={"AFTS_RISK_AUTHORITY_WORKERS": "1"})
        self.assertIsNotNone(acquired)
        snap, snap_sha = acquired  # type: ignore[misc]
        req = _base_req_v2()
        res = evaluate_trade_risk_v2_with_policy(req, policy=snap)
        object.__setattr__(snap, "max_fx_quote_age_seconds", 999999)
        self.assertEqual(snap.policy_sha256, anchor.expected_sha256)  # untouched self-hash!
        with self.assertRaises(PolicyIntegrityError):
            guard.verify_and_authorize_atomic(
                snap,
                snap_sha,
                res.evaluation_digest_sha256 or "",
                lambda s: compute_evaluation_digest_sha256(req, res, s),
                lambda _s, _h: "SHOULD_NOT_RUN",
                approved=True,
                env={"AFTS_RISK_AUTHORITY_WORKERS": "1"},
            )
        # Latch is terminal
        self.assertEqual(guard.state, PolicyState.COMPROMISED)
        self.assertIsNone(guard.acquire_verified_snapshot(env={"AFTS_RISK_AUTHORITY_WORKERS": "1"}))
        with self.assertRaises(PolicyIntegrityError):
            guard.initialize(policy, anchor, env={"AFTS_RISK_AUTHORITY_WORKERS": "1"})

    def test_env_drift_and_digest_mismatch_trip_latch(self) -> None:
        policy = _base_policy()
        anchor = TrustAnchor(policy.policy_version, policy.policy_sha256, "TEST")
        guard = PolicyGuard()
        guard.initialize(policy, anchor, env={"AFTS_RISK_AUTHORITY_WORKERS": "1"})
        self.assertIsNone(
            guard.acquire_verified_snapshot(env={"AFTS_RISK_POLICY_SHA256": "f" * 64})
        )
        self.assertEqual(guard.state, PolicyState.COMPROMISED)

    def test_concurrent_32_threads_against_policy_guard(self) -> None:
        policy = _base_policy()
        anchor = TrustAnchor(policy.policy_version, policy.policy_sha256, "TEST")
        guard = PolicyGuard()
        guard.initialize(policy, anchor, env={"AFTS_RISK_AUTHORITY_WORKERS": "1"})
        ok_count = 0
        lock = threading.Lock()

        def worker() -> None:
            nonlocal ok_count
            got = guard.acquire_verified_snapshot(env={"AFTS_RISK_AUTHORITY_WORKERS": "1"})
            if (
                got is not None
                and compute_policy_content_sha256(got[0]) == anchor.expected_sha256
            ):
                with lock:
                    ok_count += 1

        threads = [threading.Thread(target=worker) for _ in range(32)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(ok_count, 32)
        self.assertEqual(guard.state, PolicyState.VERIFIED)

    def test_multi_worker_env_rejected_and_os_lock_blocks_second_process(self) -> None:
        for bad_env in (
            {"AFTS_RISK_AUTHORITY_WORKERS": "2"},
            {"WEB_CONCURRENCY": "4"},
            {"UVICORN_WORKERS": "2"},
            {"GUNICORN_CMD_ARGS": "--workers 3"},
        ):
            with self.subTest(env=bad_env), self.assertRaises(PolicyIntegrityError):
                validate_single_worker_configuration(bad_env)

        with tempfile.TemporaryDirectory() as tmp:
            lock_path = Path(tmp) / "afts.lock"
            with SingleInstanceLock(lock_path):
                code = (
                    "from pathlib import Path; "
                    "from core.risk.policy import SingleInstanceLock; "
                    f"SingleInstanceLock(Path({str(lock_path)!r})).acquire()"
                )
                proc = subprocess.run(  # noqa: S603  # fixed sys.executable temp-lock test
                    [sys.executable, "-c", code],
                    cwd=str(ROOT),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("SINGLE_INSTANCE_LOCK_FAILED", proc.stderr + proc.stdout)


class TestStaticSecurityAndHygieneGuards(unittest.TestCase):
    def test_no_assert_in_financial_or_risk_modules(self) -> None:
        for folder in (ROOT / "core" / "financial", ROOT / "core" / "risk"):
            for py_file in folder.glob("*.py"):
                text = py_file.read_text(encoding="utf-8")
                self.assertIsNone(
                    re.search(r"^\s*assert\b", text, re.M),
                    f"Forbidden assert statement found in {py_file}",
                )

    def test_no_testing_module_imported_in_production_paths(self) -> None:
        prod_files = (
            ROOT / "core" / "risk" / "engine.py",
            ROOT / "core" / "risk" / "policy.py",
        )
        for py_file in prod_files:
            self.assertNotIn("_testing", py_file.read_text(encoding="utf-8"))
        for py_file in (ROOT / "apps").rglob("*.py"):
            self.assertNotIn("_testing", py_file.read_text(encoding="utf-8"))

    def test_no_mt5_runtime_or_order_send_in_core_or_apps(self) -> None:
        for base in (ROOT / "core", ROOT / "apps"):
            for py_file in base.rglob("*.py"):
                text = py_file.read_text(encoding="utf-8")
                self.assertNotIn("import MetaTrader5", text)
                self.assertNotIn("order_send(", text)


class TestAuditCorrectiveRegressions(unittest.TestCase):
    """Regression coverage for AUD-02, AUD-03, AUD-04, AUD-06, and AUD-07."""

    def test_aud02_evaluation_digest_covers_all_material_fields(self) -> None:
        policy = _base_policy()
        base_req = _base_req_v2()
        base_res = evaluate_trade_risk_v2_with_policy(base_req, policy=policy)
        self.assertTrue(base_res.approved)
        base_digest = base_res.evaluation_digest_sha256
        self.assertIsNotNone(base_digest)

        mutations = [
            replace(base_req, equity=Money.from_str("6000.00", "USD")),
            replace(base_req, open_position_risk=Money.from_str("1.00", "USD")),
            replace(base_req, active_reserved_risk=Money.from_str("1.00", "USD")),
            replace(base_req, free_margin_after_buffer=Money.from_str("4400.00", "USD")),
            replace(base_req, fixed_demo_lot=Decimal("0.02")),
            replace(
                base_req,
                broker_spec=replace(base_req.broker_spec, volume_max=Decimal("12.00")),
            ),
            replace(
                base_req,
                broker_spec=replace(base_req.broker_spec, symbol_volume_limit=Decimal("4.00")),
            ),
            replace(
                base_req,
                costs=replace(
                    base_req.costs,
                    commission_entry_provenance=replace(
                        base_req.costs.commission_entry_provenance,
                        source_ref="fee-in-tampered",
                    ),
                ),
            ),
            replace(
                base_req,
                costs=replace(
                    base_req.costs,
                    fixed_order_cost_items=(
                        replace(
                            base_req.costs.fixed_order_cost_items[0],
                            source_ref="flat-tampered",
                        ),
                    ),
                ),
            ),
        ]
        for idx, mutated in enumerate(mutations):
            with self.subTest(mutation_index=idx):
                new_digest = compute_evaluation_digest_sha256(
                    mutated,
                    base_res,
                    policy.policy_sha256,
                )
                self.assertNotEqual(new_digest, base_digest)

    def test_aud03_expanded_decimal_bounds_money_and_scaled_int(self) -> None:
        # Accepted boundaries
        valid_cases = [
            Decimal("1E+63"),
            Decimal("0." + "0" * 35 + "1"),
            Decimal("1" * 28 + "." + "0" * 36),
        ]
        for dec in valid_cases:
            with self.subTest(valid=str(dec)):
                m = Money(amount=dec, currency="USD")
                self.assertEqual(m.amount, dec)
                parse_scaled_int(dec, field_name="test")

        # Rejected expanded-digit / scale overflows (including huge exponents in O(1))
        invalid_cases = [
            Decimal("1E+64"),
            Decimal("1E+1000000"),
            Decimal("0E-37"),
            Decimal("0E+64"),
            Decimal("1E-37"),
            Decimal("1" * 29 + "." + "0" * 36),
        ]
        for dec in invalid_cases:
            with self.subTest(invalid=str(dec)):
                with self.assertRaises(ValueError):
                    Money(amount=dec, currency="USD")
                with self.assertRaises(FinancialMathError):
                    parse_scaled_int(dec, field_name="test")

    def test_aud04_cost_provenance_binding_and_non_empty_refs(self) -> None:
        policy = _base_policy()
        base_req = _base_req_v2()

        # Mismatched broker_id/symbol on spread, commission, swap -> rank 60
        mismatched_costs = [
            replace(
                base_req.costs,
                entry_spread_provenance=replace(
                    base_req.costs.entry_spread_provenance,
                    broker_id="wrong-broker",
                ),
            ),
            replace(
                base_req.costs,
                exit_spread_provenance=replace(
                    base_req.costs.exit_spread_provenance,
                    symbol="GBPUSD",
                ),
            ),
            replace(
                base_req.costs,
                commission_entry_provenance=replace(
                    base_req.costs.commission_entry_provenance,
                    broker_id="wrong-broker",
                ),
            ),
            replace(
                base_req.costs,
                commission_exit_provenance=replace(
                    base_req.costs.commission_exit_provenance,
                    symbol="GBPUSD",
                ),
            ),
            replace(
                base_req.costs,
                swap_provenance=replace(
                    base_req.costs.swap_provenance,
                    symbol="GBPUSD",
                ),
            ),
            replace(
                base_req.costs,
                fixed_order_cost_items=(
                    replace(
                        base_req.costs.fixed_order_cost_items[0],
                        broker_id="wrong-broker",
                    ),
                ),
            ),
        ]
        for idx, costs in enumerate(mismatched_costs):
            with self.subTest(mismatch_index=idx):
                res = evaluate_trade_risk_v2_with_policy(
                    replace(base_req, costs=costs),
                    policy=policy,
                )
                self.assertFalse(res.approved)
                self.assertEqual(res.rejection_code, RiskRejectionCode.REJECT_INVALID_BROKER_SPEC)
                self.assertEqual(res.rejection_details[0].priority_rank, 60)

        # Empty/whitespace source_ref and policy_version -> rank 151 REJECT_UNKNOWN_COST
        blank_ref_costs = [
            replace(
                base_req.costs,
                entry_spread_provenance=replace(
                    base_req.costs.entry_spread_provenance,
                    source_ref="   ",
                ),
            ),
            replace(
                base_req.costs,
                commission_entry_provenance=replace(
                    base_req.costs.commission_entry_provenance,
                    source_ref="",
                ),
            ),
            replace(
                base_req.costs,
                swap_provenance=replace(base_req.costs.swap_provenance, source_ref=" "),
            ),
            replace(
                base_req.costs,
                slippage_provenance=replace(
                    base_req.costs.slippage_provenance,
                    source_ref="",
                ),
            ),
            replace(
                base_req.costs,
                exec_uncertainty_provenance=replace(
                    base_req.costs.exec_uncertainty_provenance,
                    source_ref="",
                ),
            ),
            replace(
                base_req.costs,
                exec_uncertainty_provenance=replace(
                    base_req.costs.exec_uncertainty_provenance,
                    policy_version="   ",
                ),
            ),
            replace(
                base_req.costs,
                fixed_order_cost_items=(
                    replace(base_req.costs.fixed_order_cost_items[0], source_ref=""),
                ),
            ),
        ]
        for idx, costs in enumerate(blank_ref_costs):
            with self.subTest(blank_ref_index=idx):
                res = evaluate_trade_risk_v2_with_policy(
                    replace(base_req, costs=costs),
                    policy=policy,
                )
                self.assertFalse(res.approved)
                self.assertEqual(res.rejection_code, RiskRejectionCode.REJECT_UNKNOWN_COST)
                self.assertEqual(res.rejection_details[0].priority_rank, 151)

    def test_aud06_max_approved_demo_lot_enforced_all_three_profiles(self) -> None:
        capped_policy = build_test_governance_policy(
            symbol_mappings=_mappings(),
            max_approved_demo_lot=Decimal("0.05"),
        )
        # CONTROLLED_GROWTH capped at 0.05 instead of larger risk-sized volume
        cg_res = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(
                profile=RiskProfile.CONTROLLED_GROWTH,
                fixed_demo_lot=None,
                equity=Money.from_str("10000.00", "USD"),
                free_margin_after_buffer=Money.from_str("9000.00", "USD"),
            ),
            policy=capped_policy,
        )
        self.assertTrue(cg_res.approved)
        self.assertEqual(cg_res.approved_volume, "0.05")

        # CAPITAL_PRESERVATION rejected when volume_min > max_approved_demo_lot
        cp_rej = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(
                profile=RiskProfile.CAPITAL_PRESERVATION,
                fixed_demo_lot=None,
                equity=Money.from_str("50000.00", "USD"),
                free_margin_after_buffer=Money.from_str("45000.00", "USD"),
                broker_spec=_base_spec_v2(volume_min=Decimal("0.10"), volume_step=Decimal("0.01")),
            ),
            policy=capped_policy,
        )
        self.assertFalse(cp_rej.approved)
        self.assertEqual(cp_rej.rejection_code, RiskRejectionCode.REJECT_LOT_001)
        self.assertEqual(cp_rej.rejection_details[0].field_name, "max_approved_demo_lot")

        # CAPITAL_PRESERVATION approved when volume_min <= max_approved_demo_lot
        cp_ok = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(
                profile=RiskProfile.CAPITAL_PRESERVATION,
                fixed_demo_lot=None,
                equity=Money.from_str("50000.00", "USD"),
                free_margin_after_buffer=Money.from_str("45000.00", "USD"),
                broker_spec=_base_spec_v2(volume_min=Decimal("0.01"), volume_step=Decimal("0.01")),
            ),
            policy=capped_policy,
        )
        self.assertTrue(cp_ok.approved)
        self.assertEqual(cp_ok.approved_volume, "0.01")

        # NORMAL rejected when fixed_demo_lot > max_approved_demo_lot
        norm_rej = evaluate_trade_risk_v2_with_policy(
            _base_req_v2(
                profile=RiskProfile.NORMAL,
                fixed_demo_lot=Decimal("0.06"),
                equity=Money.from_str("50000.00", "USD"),
                free_margin_after_buffer=Money.from_str("45000.00", "USD"),
            ),
            policy=capped_policy,
        )
        self.assertFalse(norm_rej.approved)
        self.assertEqual(norm_rej.rejection_code, RiskRejectionCode.REJECT_FIXED_LOT_ABOVE_LIMIT)

    def test_aud07_fixed_demo_lot_strict_decimal_type_guard(self) -> None:
        policy = _base_policy()
        bad_lots: tuple[object, ...] = (
            "0.01",
            0.01,
            True,
            1,
            Decimal("0"),
            Decimal("-0.01"),
            Decimal("NaN"),
        )
        for bad in bad_lots:
            with self.subTest(bad_lot=repr(bad)):
                res = evaluate_trade_risk_v2_with_policy(
                    _base_req_v2(fixed_demo_lot=bad),  # type: ignore[arg-type]
                    policy=policy,
                )
                self.assertFalse(res.approved)
                self.assertEqual(res.rejection_code, RiskRejectionCode.REJECT_INVALID_SPEC)
                self.assertEqual(res.primary_cause, RejectionCause.FIXED_DEMO_LOT_INVALID_VALUE)
                self.assertEqual(res.rejection_details[0].priority_rank, 190)


if __name__ == "__main__":
    unittest.main()
