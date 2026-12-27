"""Phase 2 P2-B, P2-C, and P2-D unit tests (simulated MT5 doubles ONLY).

Every test double is explicitly tagged DataSourceStatus.SIMULATED and proves
deterministic discovery, exact Decimal conversion, freshness/validity guards,
identity mismatch rejection, 27-field BrokerCapabilityProfile mapping,
comparison/invalidation, non-Forex metadata handling, and missing/UNKNOWN
preservation. Zero real MT5 or Windows runtime claims are made.
"""

from __future__ import annotations

import json
import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from core.broker.models import (
    MT5_TO_AFTS_SYMBOL_FIELD_MAP,
    UNKNOWN_SENTINEL,
    BrokerCapabilityProfile,
    DataSourceStatus,
    DataValidityStatus,
    FreshnessStatus,
    MT5ReadOnlyError,
    ReadinessState,
    SymbolSpecDTO,
    compare_broker_profiles,
    parse_exact_mt5_decimal,
    serialize_broker_profile,
    validate_profile_binding,
)
from infrastructure.mt5.adapter import (
    ALLOWED_MT5_READ_OPERATIONS,
    MT5ReadOnlyAdapter,
)
from infrastructure.mt5.discovery import discover_mt5_runtime

_BASE_NOW = datetime(2026, 12, 26, 12, 0, 0, tzinfo=UTC)


def _sample_symbol(
    name: str = "EURUSD",
    *,
    profit_currency: str | None = "USD",
    trade_tick_value: Any = 1.0,
    calc_mode: int | None = 0,
    contract_size: Any = 100000.0,
    order_mode: int | None = 31,
) -> SimpleNamespace:
    return SimpleNamespace(
        name=name,
        currency_base="EUR" if name.startswith("EUR") else "XAU",
        currency_quote="USD",
        currency_profit=profit_currency,
        currency_margin="EUR" if name.startswith("EUR") else "USD",
        digits=5 if name == "EURUSD" else 2,
        point=0.00001 if name == "EURUSD" else 0.01,
        trade_tick_size=0.00001 if name == "EURUSD" else 0.01,
        trade_tick_value=trade_tick_value,
        trade_contract_size=contract_size,
        volume_min=0.01,
        volume_max=100.0,
        volume_step=0.01,
        volume_limit=500.0,
        trade_stops_level=10,
        trade_freeze_level=5,
        trade_mode=4,
        trade_calc_mode=calc_mode,
        trade_exemode=2,
        filling_mode=1,
        expiration_mode=15,
        swap_mode=1,
        swap_long=-2.5,
        swap_short=0.8,
        margin_initial=0.0,
        margin_maintenance=0.0,
        order_mode=order_mode,
        time=int(_BASE_NOW.timestamp()),
    )


class _FakeMT5ReadOnlyClient:
    """Strictly read-only simulated MT5 client double (explicitly SIMULATED)."""

    __version__ = "5.0.45-sim"
    TIMEFRAME_H1 = 16385
    COPY_TICKS_ALL = 1

    def __init__(
        self,
        *,
        init_ok: bool = True,
        connected: bool = True,
        account_present: bool = True,
        login: int = 123456,
        server: str = "SIMULATED-DEMO-SERVER",
        company: str = "SIMULATED BROKER",
        tick_age_seconds: int = 2,
        tick_bid: float = 1.08452,
        tick_ask: float = 1.08467,
        symbols: list[SimpleNamespace] | None = None,
    ) -> None:
        self._init_ok = init_ok
        self._connected = connected
        self._account_present = account_present
        self._login = login
        self._server = server
        self._company = company
        self._tick_age_seconds = tick_age_seconds
        self._tick_bid = tick_bid
        self._tick_ask = tick_ask
        self._symbols = symbols if symbols is not None else [_sample_symbol("EURUSD")]
        self.shutdown_called = False

    def initialize(self, path: str | None = None) -> bool:
        _ = path
        return self._init_ok

    def shutdown(self) -> None:
        self.shutdown_called = True

    def version(self) -> tuple[int, int, str]:
        return (500, 4500, "sim-build")

    def terminal_info(self) -> SimpleNamespace:
        return SimpleNamespace(
            connected=self._connected,
            build=4500,
            path="C:\\SIM\\terminal64.exe",
            data_path="C:\\SIM\\data",
            company=self._company,
            name="MetaTrader 5 SIM",
            trade_allowed=False,
        )

    def account_info(self) -> SimpleNamespace | None:
        if not self._account_present:
            return None
        return SimpleNamespace(
            login=self._login,
            server=self._server,
            company=self._company,
            currency="USD",
            trade_mode=0,
            balance=10000.55,
            equity=10012.30,
            margin=108.45,
            margin_free=9903.85,
            leverage=100,
            trade_allowed=True,
            trade_expert=False,
            margin_so_call=100.0,
            margin_so_so=50.0,
        )

    def symbols_get(self) -> list[SimpleNamespace]:
        return list(self._symbols)

    def symbol_info(self, symbol: str) -> SimpleNamespace | None:
        for s in self._symbols:
            if s.name == symbol:
                return s
        return None

    def symbol_info_tick(self, symbol: str) -> SimpleNamespace | None:
        if symbol != "EURUSD":
            return None
        ts = int((_BASE_NOW - timedelta(seconds=self._tick_age_seconds)).timestamp())
        return SimpleNamespace(
            bid=self._tick_bid,
            ask=self._tick_ask,
            last=0.0,
            volume=12,
            time=ts,
        )

    def copy_rates_range(
        self, symbol: str, timeframe: int, start_utc: datetime, end_utc: datetime
    ) -> list[dict[str, Any]]:
        _ = (symbol, timeframe, start_utc, end_utc)
        return [
            {
                "time": int((_BASE_NOW - timedelta(hours=1)).timestamp()),
                "open": 1.08400,
                "high": 1.08510,
                "low": 1.08380,
                "close": 1.08452,
                "tick_volume": 420,
            }
        ]

    def copy_ticks_range(
        self, symbol: str, start_utc: datetime, end_utc: datetime, flags: int
    ) -> list[dict[str, Any]]:
        _ = (symbol, start_utc, end_utc, flags)
        return [
            {
                "time": int((_BASE_NOW - timedelta(seconds=3)).timestamp()),
                "bid": 1.08451,
                "ask": 1.08466,
                "last": 0.0,
                "volume": 5,
            }
        ]

    def positions_get(self) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(
                ticket=9001,
                symbol="EURUSD",
                type=0,
                volume=0.10,
                price_open=1.08400,
                sl=1.08200,
                tp=1.08800,
                profit=5.20,
                swap=-0.15,
                time=int((_BASE_NOW - timedelta(minutes=30)).timestamp()),
            )
        ]

    def orders_get(self) -> list[SimpleNamespace]:
        return [
            SimpleNamespace(
                ticket=9101,
                symbol="EURUSD",
                type=2,
                volume_initial=0.20,
                volume_current=0.20,
                price_open=1.08000,
                sl=1.07800,
                tp=1.08500,
                time_setup=int((_BASE_NOW - timedelta(minutes=15)).timestamp()),
            )
        ]

    def history_orders_get(
        self, start_utc: datetime, end_utc: datetime
    ) -> list[SimpleNamespace]:
        _ = (start_utc, end_utc)
        return [
            SimpleNamespace(
                ticket=8001,
                symbol="EURUSD",
                type=0,
                state=4,
                volume_initial=0.10,
                volume_current=0.0,
                time_done=int((_BASE_NOW - timedelta(days=1)).timestamp()),
            )
        ]

    def history_deals_get(
        self, start_utc: datetime, end_utc: datetime
    ) -> list[SimpleNamespace]:
        _ = (start_utc, end_utc)
        return [
            SimpleNamespace(
                ticket=7001,
                order=8001,
                symbol="EURUSD",
                type=0,
                volume=0.10,
                price=1.08350,
                commission=-0.70,
                swap=0.0,
                profit=12.40,
                time=int((_BASE_NOW - timedelta(days=1)).timestamp()),
            )
        ]


class TestPhase2DiscoveryAndAdapter(unittest.TestCase):
    def test_discovery_reports_not_available_on_non_windows(self) -> None:
        report = discover_mt5_runtime(is_windows_override=False)
        self.assertFalse(report.is_windows)
        self.assertEqual(report.readiness_state, ReadinessState.TERMINAL_NOT_FOUND)
        self.assertEqual(report.source_status, DataSourceStatus.NOT_AVAILABLE)
        payload = report.to_dict()
        self.assertFalse(payload["trading_authorized"])
        self.assertFalse(payload["execution_enabled"])

    def test_discovery_with_simulated_loader_marks_simulated_and_shuts_down(self) -> None:
        fake = _FakeMT5ReadOnlyClient()
        report = discover_mt5_runtime(
            mt5_loader=lambda: fake,
            process_probe=lambda: True,
            is_windows_override=True,
        )
        self.assertEqual(report.source_status, DataSourceStatus.SIMULATED)
        self.assertEqual(report.readiness_state, ReadinessState.READ_ONLY_CONNECTED)
        self.assertEqual(report.terminal_build, 4500)
        self.assertEqual(report.account_login_observed, "123456")
        self.assertEqual(report.to_dict()["account_login_observed"], "***456")
        self.assertNotIn('"123456"', json.dumps(report.to_dict()))
        self.assertTrue(report.terminal_process_running)
        self.assertTrue(fake.shutdown_called)

    def test_discovery_handles_disconnected_and_missing_account(self) -> None:
        disc = discover_mt5_runtime(
            mt5_loader=lambda: _FakeMT5ReadOnlyClient(connected=False),
            is_windows_override=True,
        )
        self.assertEqual(disc.readiness_state, ReadinessState.TERMINAL_DISCONNECTED)
        no_acct = discover_mt5_runtime(
            mt5_loader=lambda: _FakeMT5ReadOnlyClient(account_present=False),
            is_windows_override=True,
        )
        self.assertEqual(no_acct.readiness_state, ReadinessState.ACCOUNT_UNAVAILABLE)

    def test_allowlist_contains_only_read_only_mt5_calls(self) -> None:
        for forbidden in ("order_send", "order_check", "order_modify", "order_delete"):
            self.assertNotIn(forbidden, ALLOWED_MT5_READ_OPERATIONS)

    def test_parse_exact_mt5_decimal_rejects_invalid_inputs(self) -> None:
        dec, raw = parse_exact_mt5_decimal(0.1, field_name="bid")
        self.assertEqual(dec, Decimal("0.1"))
        self.assertEqual(raw, "0.1")
        for bad in (True, False, float("nan"), float("inf"), "", "abc"):
            with self.subTest(bad=bad), self.assertRaises(MT5ReadOnlyError):
                parse_exact_mt5_decimal(bad, field_name="bid")

    def test_adapter_reads_groups_a_through_f_as_simulated_exact_decimal(self) -> None:
        fake = _FakeMT5ReadOnlyClient(symbols=[_sample_symbol("EURUSD"), _sample_symbol("XAUUSD")])
        adapter = MT5ReadOnlyAdapter(
            source_id="sim-mt5",
            terminal_id="TERM-SIM-01",
            broker_id="BROKER-SIM",
            expected_account_login="123456",
            expected_broker_server="SIMULATED-DEMO-SERVER",
            mt5_client=fake,
            clock=lambda: _BASE_NOW,
        )
        self.assertEqual(adapter.get_source_status(), DataSourceStatus.SIMULATED)
        self.assertEqual(adapter.get_readiness_state(), ReadinessState.READ_ONLY_CONNECTED)

        term = adapter.read_terminal_info()
        self.assertEqual(term.build, 4500)
        self.assertFalse(term.envelope.to_dict()["trading_authorized"])

        acct = adapter.read_account_info()
        self.assertEqual(acct.balance, Decimal("10000.55"))
        self.assertEqual(acct.balance_raw, "10000.55")
        self.assertEqual(acct.account_type, "DEMO")

        syms = adapter.read_symbols()
        self.assertEqual([s.symbol for s in syms], ["EURUSD", "XAUUSD"])
        self.assertEqual(len(MT5_TO_AFTS_SYMBOL_FIELD_MAP), 27)

        env, spec = adapter.read_symbol_info("EURUSD")
        self.assertEqual(env.validity, DataValidityStatus.VALID)
        self.assertEqual(spec.contract_size, Decimal("100000"))
        self.assertEqual(spec.missing_essential_fields(), ())
        self.assertEqual(len(spec.to_dict()), 27)

        tick = adapter.read_tick("EURUSD")
        self.assertEqual(tick.bid, Decimal("1.08452"))
        self.assertEqual(tick.ask, Decimal("1.08467"))
        self.assertEqual(tick.envelope.freshness, FreshnessStatus.FRESH)

        b_env, bars = adapter.read_bars(
            "EURUSD", "H1", _BASE_NOW - timedelta(hours=2), _BASE_NOW
        )
        self.assertEqual(b_env.source_status, DataSourceStatus.SIMULATED)
        self.assertEqual(bars[0].close_price, Decimal("1.08452"))

        _, h_ticks = adapter.read_ticks_history(
            "EURUSD", _BASE_NOW - timedelta(minutes=1), _BASE_NOW
        )
        self.assertEqual(len(h_ticks), 1)
        self.assertEqual(h_ticks[0].bid, Decimal("1.08451"))

        _, positions = adapter.read_positions()
        self.assertEqual(positions[0].side, "BUY")
        self.assertEqual(positions[0].volume, Decimal("0.1"))

        _, orders = adapter.read_orders()
        self.assertEqual(orders[0].volume_initial, Decimal("0.2"))

        _, h_orders, h_deals = adapter.read_history(
            _BASE_NOW - timedelta(days=7), _BASE_NOW
        )
        self.assertEqual(len(h_orders), 1)
        self.assertEqual(h_deals[0].commission, Decimal("-0.7"))

        adapter.shutdown()
        self.assertTrue(fake.shutdown_called)

    def test_adapter_detects_stale_and_inverted_quotes(self) -> None:
        stale_adapter = MT5ReadOnlyAdapter(
            mt5_client=_FakeMT5ReadOnlyClient(tick_age_seconds=120),
            quote_max_age_seconds=15,
            clock=lambda: _BASE_NOW,
        )
        self.assertEqual(
            stale_adapter.read_tick("EURUSD").envelope.freshness, FreshnessStatus.STALE
        )
        inv_adapter = MT5ReadOnlyAdapter(
            mt5_client=_FakeMT5ReadOnlyClient(tick_bid=1.09, tick_ask=1.08),
            clock=lambda: _BASE_NOW,
        )
        self.assertEqual(
            inv_adapter.read_tick("EURUSD").envelope.validity,
            DataValidityStatus.INVALID,
        )

    def test_adapter_rejects_identity_mismatch_fail_closed(self) -> None:
        adapter = MT5ReadOnlyAdapter(
            expected_account_login="999999",
            expected_broker_server="OTHER-SERVER",
            mt5_client=_FakeMT5ReadOnlyClient(),
            clock=lambda: _BASE_NOW,
        )
        with self.assertRaises(MT5ReadOnlyError) as ctx:
            adapter.read_account_info()
        self.assertEqual(ctx.exception.code, "IDENTITY_MISMATCH")

    def test_broker_capability_profile_unknown_comparison_and_invalidation(self) -> None:
        incomplete_sym = _sample_symbol(
            "XAUUSD", profit_currency=None, trade_tick_value=None, calc_mode=None
        )
        fake = _FakeMT5ReadOnlyClient(symbols=[incomplete_sym])
        adapter = MT5ReadOnlyAdapter(
            terminal_id="TERM-01",
            broker_id="BROKER-NEUTRAL",
            mt5_client=fake,
            clock=lambda: _BASE_NOW,
        )
        profile = adapter.capture_broker_profile("v1")
        self.assertFalse(profile.is_complete())
        self.assertIn("XAUUSD", profile.missing_essential_by_symbol())
        self.assertIn("profit_currency", profile.missing_essential_by_symbol()["XAUUSD"])
        self.assertIn("trade_tick_value", profile.missing_essential_by_symbol()["XAUUSD"])
        self.assertIn("calculation_mode", profile.missing_essential_by_symbol()["XAUUSD"])

        # Deterministic serialization round-trip
        json_a = serialize_broker_profile(profile)
        json_b = serialize_broker_profile(profile)
        self.assertEqual(json_a, json_b)
        parsed = json.loads(json_a)
        self.assertEqual(parsed["content_sha256"], profile.content_sha256())
        self.assertFalse(parsed["trading_authorized"])

        # Comparison detects contract_size drift and flags invalidation
        spec_a = SymbolSpecDTO(
            symbol="EURUSD",
            profit_currency="USD",
            margin_currency="EUR",
            trade_tick_size=Decimal("0.00001"),
            trade_tick_value=Decimal("1"),
            contract_size=Decimal("100000"),
            volume_min=Decimal("0.01"),
            volume_max=Decimal("100"),
            volume_step=Decimal("0.01"),
            calculation_mode="0",
        )
        spec_b = SymbolSpecDTO(
            symbol="EURUSD",
            profit_currency="USD",
            margin_currency="EUR",
            trade_tick_size=Decimal("0.00001"),
            trade_tick_value=Decimal("1"),
            contract_size=Decimal("10000"),
            volume_min=Decimal("0.01"),
            volume_max=Decimal("100"),
            volume_step=Decimal("0.01"),
            calculation_mode="0",
        )
        prof_a = BrokerCapabilityProfile(
            broker_id="B1",
            broker_company="CO",
            broker_server="SRV1",
            account_id="100",
            account_currency="USD",
            account_type="DEMO",
            terminal_id="T1",
            captured_at_utc=_BASE_NOW,
            profile_version="1",
            source_status=DataSourceStatus.SIMULATED,
            symbols=(spec_a,),
        )
        prof_b = BrokerCapabilityProfile(
            broker_id="B1",
            broker_company="CO",
            broker_server="SRV1",
            account_id="100",
            account_currency="USD",
            account_type="DEMO",
            terminal_id="T1",
            captured_at_utc=_BASE_NOW,
            profile_version="2",
            source_status=DataSourceStatus.SIMULATED,
            symbols=(spec_b,),
        )
        self.assertTrue(prof_a.is_complete())
        self.assertTrue(prof_a.is_fresh(_BASE_NOW + timedelta(minutes=5)))
        self.assertFalse(prof_a.is_fresh(_BASE_NOW + timedelta(hours=2)))
        diff = compare_broker_profiles(prof_a, prof_b)
        self.assertTrue(diff.requires_invalidation)
        self.assertEqual(diff.changed_symbols["EURUSD"], ("contract_size",))

        mismatch = validate_profile_binding(
            prof_a, expected_broker_server="SRV2", expected_account_id="100"
        )
        self.assertFalse(mismatch.valid)
        self.assertEqual(mismatch.mismatched_fields, ("broker_server",))

        unknown_prof = BrokerCapabilityProfile(
            broker_id=UNKNOWN_SENTINEL,
            broker_company=UNKNOWN_SENTINEL,
            broker_server="SRV1",
            account_id="100",
            account_currency="USD",
            account_type="DEMO",
            terminal_id="T1",
            captured_at_utc=_BASE_NOW,
            profile_version="1",
            source_status=DataSourceStatus.UNKNOWN,
            symbols=(spec_a,),
        )
        self.assertFalse(unknown_prof.is_complete())


if __name__ == "__main__":
    unittest.main()
