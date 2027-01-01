"""Unit tests for Phase 2 read-only MT5 runtime composition root (apps.runtime).

Runs with pure stdlib unittest (no live MT5 terminal, no Windows, no FastAPI
required) using explicitly injected SIMULATED MT5 client doubles. Never claims
real Windows or live IFC Markets verification.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import types
import unittest
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest import mock

from apps.application.read_only_mt5_service import ReadOnlyMT5ApplicationService
from apps.runtime import ReadOnlyMT5Runtime, build_read_only_mt5_runtime
from core.broker.models import (
    UNKNOWN_SENTINEL,
    DataSourceStatus,
    ReadinessState,
)
from infrastructure.mt5.adapter import MT5ReadOnlyAdapter

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
_NOW = datetime.now(tz=UTC).replace(microsecond=0)
_WIN_TERMINAL_PATH = r"C:\Program Files\IFC Markets MT5\terminal64.exe"
_RAW_LOGIN = "987654321"


@dataclass
class _SettingsStub:
    afts_trading_enabled: bool = False
    afts_allow_live_mode: bool = False
    afts_risk_authority_workers: int = 1
    afts_execution_mode: str = "READ_ONLY"
    afts_broker_id: str | None = "ifc_markets"
    afts_broker_server: str | None = "IFCMarkets-Demo"
    afts_mt5_terminal_path: str | None = _WIN_TERMINAL_PATH
    afts_account_login: str | None = None
    afts_terminal_id: str | None = None
    afts_quote_max_age_seconds: int = 15
    afts_profile_max_age_seconds: int = 3600


class _FakeMT5Client:
    """Explicit fake MetaTrader5 client for offline composition unit tests."""

    def __init__(
        self,
        *,
        init_ok: bool = True,
        init_exc: Exception | None = None,
        terminal_connected: bool = True,
        terminal_none: bool = False,
        account_none: bool = False,
        server: str = "IFCMarkets-Demo",
        login: str = _RAW_LOGIN,
        tick_time: datetime | None = None,
        shutdown_exc: Exception | None = None,
    ) -> None:
        self._init_ok = init_ok
        self._init_exc = init_exc
        self._terminal_connected = terminal_connected
        self._terminal_none = terminal_none
        self._account_none = account_none
        self._server = server
        self._login = login
        self._tick_time = tick_time if tick_time is not None else _NOW
        self._shutdown_exc = shutdown_exc
        self.init_calls: list[str | None] = []
        self.shutdown_calls = 0

    def initialize(self, path: str | None = None) -> bool:
        self.init_calls.append(path)
        if self._init_exc is not None:
            raise self._init_exc
        return self._init_ok

    def shutdown(self) -> None:
        self.shutdown_calls += 1
        if self._shutdown_exc is not None:
            raise self._shutdown_exc

    def version(self) -> tuple[int, int, int]:
        return (5, 0, 4755)

    def terminal_info(self) -> Any:
        if self._terminal_none:
            return None
        return types.SimpleNamespace(
            connected=self._terminal_connected,
            build=4755,
            path=_WIN_TERMINAL_PATH,
            data_path=r"C:\Users\op\AppData\Roaming\MetaQuotes\Terminal\SIM",
            company="IFC Markets Corp.",
            name="IFC Markets MT5",
            trade_allowed=False,
        )

    def account_info(self) -> Any:
        if self._account_none:
            return None
        return types.SimpleNamespace(
            login=self._login,
            server=self._server,
            company="IFC Markets Corp.",
            currency="USD",
            trade_mode=0,
            balance=2000.0,
            equity=2000.0,
            margin=0.0,
            margin_free=2000.0,
            leverage=100,
            trade_allowed=False,
            trade_expert=False,
            margin_so_call=100.0,
            margin_so_so=50.0,
        )

    def _eurusd(self) -> Any:
        return types.SimpleNamespace(
            name="EURUSD",
            currency_base="EUR",
            currency_quote="USD",
            currency_profit="USD",
            currency_margin="EUR",
            digits=5,
            point=0.00001,
            trade_tick_size=0.00001,
            trade_tick_value=1.0,
            trade_contract_size=100000.0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            volume_limit=0.0,
            trade_stops_level=10,
            trade_freeze_level=5,
            trade_mode=4,
            trade_calc_mode=0,
            trade_exemode=1,
            filling_mode=1,
            expiration_mode=1,
            swap_mode=1,
            swap_long=-2.5,
            swap_short=0.5,
            margin_initial=0.0,
            margin_maintenance=0.0,
            order_mode=63,
            time=int(_NOW.timestamp()),
        )

    def symbols_get(self) -> tuple[Any, ...]:
        return (self._eurusd(),)

    def symbol_info(self, symbol: str) -> Any:
        return self._eurusd() if symbol == "EURUSD" else None

    def symbol_info_tick(self, symbol: str) -> Any:
        if symbol != "EURUSD":
            return None
        return types.SimpleNamespace(
            bid=1.08450,
            ask=1.08465,
            last=0.0,
            volume=0.0,
            time=int(self._tick_time.timestamp()),
        )

    def positions_get(self) -> tuple[Any, ...]:
        return ()

    def orders_get(self) -> tuple[Any, ...]:
        return ()

    def history_orders_get(self, start_utc: datetime, end_utc: datetime) -> tuple[Any, ...]:
        _ = (start_utc, end_utc)
        return ()

    def history_deals_get(self, start_utc: datetime, end_utc: datetime) -> tuple[Any, ...]:
        _ = (start_utc, end_utc)
        return ()


def _assert_safety_flags(body: dict[str, Any]) -> None:
    assert body["trading_authorized"] is False
    assert body["execution_enabled"] is False
    assert body["phase_4_execution"] == "NOT_AUTHORIZED"
    assert body["demo_order_permission"] is False
    assert body["live_order_permission"] is False


class TestPhase2RuntimeComposition(unittest.TestCase):
    def test_wires_adapter_into_service_without_requiring_account_login(self) -> None:
        for login_val in (None, "", "   ", "NOT_CONFIGURED"):
            with self.subTest(login_val=login_val):
                fake = _FakeMT5Client()
                cfg = _SettingsStub(afts_account_login=login_val)
                rt = build_read_only_mt5_runtime(
                    cfg,  # type: ignore[arg-type]
                    mt5_client=fake,
                    clock=lambda: _NOW,
                )
                self.assertIsInstance(rt, ReadOnlyMT5Runtime)
                self.assertTrue(rt.enabled)
                self.assertIsInstance(rt.adapter, MT5ReadOnlyAdapter)
                self.assertIsInstance(rt.service, ReadOnlyMT5ApplicationService)
                self.assertIs(rt.service._port, rt.adapter)
                self.assertEqual(rt.adapter._broker_id, "ifc_markets")
                self.assertEqual(rt.adapter._expected_broker_server, "IFCMarkets-Demo")
                self.assertEqual(rt.adapter._terminal_path, _WIN_TERMINAL_PATH)
                self.assertIsNone(rt.adapter._expected_account_login)
                self.assertEqual(rt.adapter._terminal_id, UNKNOWN_SENTINEL)
                # Construction must NOT initialize MT5 eagerly
                self.assertEqual(fake.init_calls, [])

                state = rt.startup()
                self.assertEqual(state, ReadinessState.READ_ONLY_CONNECTED)
                self.assertEqual(fake.init_calls, [_WIN_TERMINAL_PATH])
                # Idempotent second startup call
                self.assertEqual(rt.startup(), ReadinessState.READ_ONLY_CONNECTED)
                self.assertEqual(fake.init_calls, [_WIN_TERMINAL_PATH])

                code, status_body = rt.service.get_status()
                self.assertEqual(code, 200)
                self.assertTrue(status_body["ok"])
                self.assertTrue(status_body["adapter_configured"])
                self.assertEqual(status_body["broker_id"], "ifc_markets")
                self.assertEqual(status_body["expected_broker_server"], "IFCMarkets-Demo")
                self.assertFalse(status_body["broker_profile_configured"])
                self.assertEqual(status_body["profile_storage_mode"], "NOT_CONFIGURED")
                self.assertFalse(status_body["mt5_real_runtime_verified"])
                self.assertEqual(status_body["source_status"], DataSourceStatus.SIMULATED.value)
                _assert_safety_flags(status_body)

                # Graceful & idempotent shutdown
                rt.shutdown()
                rt.shutdown()
                self.assertEqual(fake.shutdown_calls, 1)

    def test_disabled_or_incomplete_config_fails_closed(self) -> None:
        cases: list[dict[str, Any]] = [
            {"afts_execution_mode": "DISABLED"},
            {"afts_broker_id": None},
            {"afts_broker_id": "   "},
            {"afts_broker_id": "NOT_CONFIGURED"},
            {"afts_broker_server": None},
            {"afts_broker_server": "NOT_CONFIGURED"},
            {"afts_mt5_terminal_path": None},
            {"afts_mt5_terminal_path": ""},
            {"afts_mt5_terminal_path": "NOT_CONFIGURED"},
        ]
        for overrides in cases:
            with self.subTest(overrides=overrides):
                cfg = _SettingsStub(**overrides)
                rt = build_read_only_mt5_runtime(cfg)  # type: ignore[arg-type]
                self.assertFalse(rt.enabled)
                self.assertIsNone(rt.adapter)
                self.assertEqual(rt.startup(), ReadinessState.NOT_CONFIGURED)
                code, body = rt.service.get_status()
                self.assertEqual(code, 503)
                self.assertEqual(body["readiness_state"], "NOT_CONFIGURED")
                self.assertFalse(body["adapter_configured"])
                self.assertEqual(body["profile_storage_mode"], "NOT_CONFIGURED")
                _assert_safety_flags(body)

    def test_adapter_init_failures_stay_fail_closed_without_crashing(self) -> None:
        scenarios: list[tuple[str, _FakeMT5Client, ReadinessState]] = [
            ("init_false", _FakeMT5Client(init_ok=False), ReadinessState.TERMINAL_DISCONNECTED),
            (
                "init_exception",
                _FakeMT5Client(init_exc=RuntimeError("boom")),
                ReadinessState.ERROR,
            ),
            (
                "terminal_none",
                _FakeMT5Client(terminal_none=True),
                ReadinessState.TERMINAL_DISCONNECTED,
            ),
            (
                "terminal_disconnected",
                _FakeMT5Client(terminal_connected=False),
                ReadinessState.TERMINAL_DISCONNECTED,
            ),
            (
                "account_none",
                _FakeMT5Client(account_none=True),
                ReadinessState.ACCOUNT_UNAVAILABLE,
            ),
            (
                "wrong_broker_server",
                _FakeMT5Client(server="UNEXPECTED-SERVER"),
                ReadinessState.ERROR,
            ),
        ]
        for label, fake, expected_state in scenarios:
            with self.subTest(scenario=label):
                rt = build_read_only_mt5_runtime(
                    _SettingsStub(),  # type: ignore[arg-type]
                    mt5_client=fake,
                    clock=lambda: _NOW,
                )
                self.assertEqual(rt.startup(), expected_state)
                code, body = rt.service.get_status()
                self.assertEqual(code, 503)
                self.assertEqual(body["readiness_state"], expected_state.value)
                _assert_safety_flags(body)
                rt.shutdown()

    def test_missing_metatrader5_package_fails_closed(self) -> None:
        rt = build_read_only_mt5_runtime(
            _SettingsStub(),  # type: ignore[arg-type]
            mt5_client=None,
            clock=lambda: _NOW,
        )
        self.assertTrue(rt.enabled)
        with mock.patch("infrastructure.mt5.adapter.importlib.import_module") as imp:
            imp.side_effect = ModuleNotFoundError("No module named 'MetaTrader5'")
            state = rt.startup()
            self.assertEqual(state, ReadinessState.TERMINAL_NOT_FOUND)
            code, body = rt.service.get_status()
            self.assertEqual(code, 503)
            self.assertEqual(body["readiness_state"], "TERMINAL_NOT_FOUND")
            self.assertEqual(body["source_status"], "NOT_AVAILABLE")
            _assert_safety_flags(body)
        rt.shutdown()

    def test_shutdown_swallows_adapter_exception_safely(self) -> None:
        fake = _FakeMT5Client(shutdown_exc=RuntimeError("terminal vanished"))
        rt = build_read_only_mt5_runtime(
            _SettingsStub(),  # type: ignore[arg-type]
            mt5_client=fake,
            clock=lambda: _NOW,
        )
        self.assertEqual(rt.startup(), ReadinessState.READ_ONLY_CONNECTED)
        rt.shutdown()
        self.assertEqual(fake.shutdown_calls, 1)

    def test_safety_guards_reject_forbidden_flags_and_multi_worker(self) -> None:
        with self.assertRaises(ValueError):
            build_read_only_mt5_runtime(
                _SettingsStub(afts_trading_enabled=True)  # type: ignore[arg-type]
            )
        with self.assertRaises(ValueError):
            build_read_only_mt5_runtime(
                _SettingsStub(afts_allow_live_mode=True)  # type: ignore[arg-type]
            )
        with self.assertRaises(ValueError):
            build_read_only_mt5_runtime(
                _SettingsStub(afts_risk_authority_workers=2)  # type: ignore[arg-type]
            )

    def test_all_ten_operations_work_and_redact_raw_login(self) -> None:
        fake = _FakeMT5Client()
        rt = build_read_only_mt5_runtime(
            _SettingsStub(afts_terminal_id="TERM-IFC-01"),  # type: ignore[arg-type]
            mt5_client=fake,
            clock=lambda: _NOW,
        )
        self.assertEqual(rt.startup(), ReadinessState.READ_ONLY_CONNECTED)
        svc = rt.service

        results: list[tuple[str, tuple[int, dict[str, Any]]]] = [
            ("status", svc.get_status()),
            ("terminal", svc.get_terminal_info()),
            ("account", svc.get_account_info()),
            ("symbols", svc.get_symbols()),
            ("symbol", svc.get_symbol_info("EURUSD")),
            ("quote", svc.get_quote("EURUSD")),
            ("positions", svc.get_positions()),
            ("orders", svc.get_orders()),
            (
                "history",
                svc.get_history(
                    start_utc=_NOW - timedelta(days=1),
                    end_utc=_NOW,
                ),
            ),
            ("profile", svc.get_broker_profile()),
        ]
        for name, (code, body) in results:
            with self.subTest(endpoint=name):
                self.assertEqual(code, 200, f"{name} returned {code}: {body}")
                self.assertTrue(body["ok"])
                _assert_safety_flags(body)
                self.assertNotIn(
                    _RAW_LOGIN,
                    json.dumps(body),
                    f"Raw account login leaked in {name} response!",
                )

        _, acct = svc.get_account_info()
        self.assertEqual(acct["data"]["login"], "***321")
        self.assertEqual(acct["data"]["login_redacted"], "***321")
        self.assertEqual(acct["data"]["envelope"]["account_id"], "***321")

        _, prof = svc.get_broker_profile()
        self.assertEqual(prof["profile_storage_mode"], "NOT_CONFIGURED")
        self.assertEqual(prof["profile"]["broker_id"], "ifc_markets")
        self.assertEqual(prof["profile"]["broker_server"], "IFCMarkets-Demo")
        self.assertEqual(prof["profile"]["terminal_id"], "TERM-IFC-01")
        self.assertEqual(prof["profile"]["account_id"], "***321")
        self.assertEqual(len(prof["profile"]["content_sha256"]), 64)

        rt.shutdown()

    def test_stale_quote_fails_closed_through_wired_adapter(self) -> None:
        stale_fake = _FakeMT5Client(tick_time=_NOW - timedelta(seconds=60))
        rt = build_read_only_mt5_runtime(
            _SettingsStub(afts_quote_max_age_seconds=15),  # type: ignore[arg-type]
            mt5_client=stale_fake,
            clock=lambda: _NOW,
        )
        self.assertEqual(rt.startup(), ReadinessState.READ_ONLY_CONNECTED)
        code, body = rt.service.get_quote("EURUSD")
        self.assertEqual(code, 503)
        self.assertEqual(body["readiness_state"], "DATA_STALE")
        self.assertNotIn(_RAW_LOGIN, json.dumps(body))
        _assert_safety_flags(body)
        rt.shutdown()

    def test_apps_runtime_and_main_do_not_import_mt5_or_hardcode_broker_path(self) -> None:
        runtime_src = (REPO_ROOT / "apps" / "runtime.py").read_text(encoding="utf-8")
        main_src = (REPO_ROOT / "apps" / "api" / "main.py").read_text(encoding="utf-8")
        runtime_tree = ast.parse(runtime_src)
        runtime_imports = {
            node.module
            for node in ast.walk(runtime_tree)
            if isinstance(node, ast.ImportFrom) and node.module
        } | {
            alias.name
            for node in ast.walk(runtime_tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        self.assertNotIn("MetaTrader5", runtime_imports)
        self.assertNotIn("IFCMarkets-Demo", runtime_src)
        self.assertNotIn("terminal64.exe", runtime_src)
        self.assertNotIn("build_unconfigured_read_only_service", main_src)
        self.assertIn("build_read_only_mt5_runtime", main_src)
        self.assertIn("lifespan=", main_src)
        tree = ast.parse(main_src)
        imported = {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module
        }
        self.assertIn("apps.runtime", imported)
        self.assertNotIn("infrastructure.mt5.adapter", imported)

    @unittest.skipUnless(
        importlib.util.find_spec("fastapi") is not None
        and importlib.util.find_spec("httpx") is not None
        and importlib.util.find_spec("pydantic_settings") is not None,
        "fastapi/httpx/pydantic_settings not installed in stdlib container",
    )
    def test_fastapi_di_override_and_lifespan_when_deps_present(self) -> None:
        from apps.api.main import create_app
        from core.config.settings import Settings
        from fastapi.testclient import TestClient

        custom_svc = ReadOnlyMT5ApplicationService(port=None, profile_store=None)
        app = create_app(
            settings=Settings(
                database_url=None,
                afts_execution_mode="READ_ONLY",
                afts_broker_id="ifc_markets",
                afts_broker_server="IFCMarkets-Demo",
                afts_mt5_terminal_path=_WIN_TERMINAL_PATH,
            ),
            db_engine=None,
            read_only_mt5_service=custom_svc,
        )
        self.assertIsNone(app.state.read_only_mt5_runtime)
        with TestClient(app) as client:
            resp = client.get("/v1/mt5/status")
            self.assertEqual(resp.status_code, 503)
            self.assertEqual(resp.json()["readiness_state"], "NOT_CONFIGURED")
            self.assertEqual(client.post("/v1/mt5/status").status_code, 405)


if __name__ == "__main__":
    unittest.main()
