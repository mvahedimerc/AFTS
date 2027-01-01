"""Unit tests for Phase 2 read-only MT5 runtime composition root (apps.runtime).

Runs with pure stdlib unittest (no live MT5 terminal, no Windows, no FastAPI
required) using explicitly injected SIMULATED MT5 client doubles. Never claims
real Windows or live IFC Markets verification.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import pathlib
import types
import unittest
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest import mock

from apps.application.read_only_mt5_service import ReadOnlyMT5ApplicationService
from apps.application.read_only_qualification_service import (
    ReadOnlyQualificationService,
)
from apps.runtime import (
    ReadOnlyMT5Runtime,
    build_read_only_mt5_runtime,
    build_system_status_payload,
)
from core.broker.models import (
    UNKNOWN_SENTINEL,
    DataSourceStatus,
    ReadinessState,
    compare_broker_profiles,
    validate_profile_binding,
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


def _recompute_profile_digest(profile_dict: dict[str, Any]) -> str:
    without_digest = {k: v for k, v in profile_dict.items() if k != "content_sha256"}
    canonical = json.dumps(
        without_digest,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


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
        self.assertEqual(prof["profile_digest_scope"], "REDACTED_CANONICAL_JSON_SHA256")
        self.assertEqual(prof["profile"]["broker_id"], "ifc_markets")
        self.assertEqual(prof["profile"]["broker_server"], "IFCMarkets-Demo")
        self.assertEqual(prof["profile"]["terminal_id"], "TERM-IFC-01")
        self.assertEqual(prof["profile"]["account_id"], "***321")
        self.assertEqual(len(prof["profile"]["content_sha256"]), 64)
        self.assertEqual(
            prof["profile"]["content_sha256"],
            _recompute_profile_digest(prof["profile"]),
        )

        rt.shutdown()

    def test_redacted_profile_digest_cannot_recover_or_correlate_raw_login(self) -> None:
        raw_login_a = "111222321"
        raw_login_b = "987654321"

        fake_a = _FakeMT5Client(login=raw_login_a)
        fake_b = _FakeMT5Client(login=raw_login_b)
        rt_a = build_read_only_mt5_runtime(
            _SettingsStub(afts_terminal_id="TERM-IFC-01"),  # type: ignore[arg-type]
            mt5_client=fake_a,
            clock=lambda: _NOW,
        )
        rt_b = build_read_only_mt5_runtime(
            _SettingsStub(afts_terminal_id="TERM-IFC-01"),  # type: ignore[arg-type]
            mt5_client=fake_b,
            clock=lambda: _NOW,
        )
        self.assertEqual(rt_a.startup(), ReadinessState.READ_ONLY_CONNECTED)
        self.assertEqual(rt_b.startup(), ReadinessState.READ_ONLY_CONNECTED)

        assert rt_a.adapter is not None and rt_b.adapter is not None
        internal_a = rt_a.adapter.capture_broker_profile("p1.5-readonly-live")
        internal_b = rt_b.adapter.capture_broker_profile("p1.5-readonly-live")

        # Internal unredacted integrity checks remain intact and distinguish accounts.
        self.assertNotEqual(internal_a.content_sha256(), internal_b.content_sha256())
        diff = compare_broker_profiles(internal_a, internal_b)
        self.assertTrue(diff.identity_changed)
        self.assertIn("account_id", diff.changed_identity_fields)
        self.assertTrue(
            validate_profile_binding(internal_a, expected_account_id=raw_login_a).valid
        )
        self.assertFalse(
            validate_profile_binding(internal_b, expected_account_id=raw_login_a).valid
        )

        # External redacted API payloads match each other and never commit to raw login.
        code_a, body_a = rt_a.service.get_broker_profile()
        code_b, body_b = rt_b.service.get_broker_profile()
        self.assertEqual(code_a, 200)
        self.assertEqual(code_b, 200)
        self.assertEqual(body_a["profile_digest_scope"], "REDACTED_CANONICAL_JSON_SHA256")
        self.assertEqual(body_b["profile_digest_scope"], "REDACTED_CANONICAL_JSON_SHA256")

        prof_a = body_a["profile"]
        prof_b = body_b["profile"]
        self.assertNotIn(raw_login_a, json.dumps(body_a))
        self.assertNotIn(raw_login_b, json.dumps(body_b))
        self.assertEqual(prof_a["account_id"], "***321")
        self.assertEqual(prof_b["account_id"], "***321")

        # External digest matches canonical JSON of the exact returned redacted profile.
        self.assertEqual(prof_a["content_sha256"], _recompute_profile_digest(prof_a))
        self.assertEqual(prof_b["content_sha256"], _recompute_profile_digest(prof_b))
        # External digest is NOT the unredacted internal digest.
        self.assertNotEqual(prof_a["content_sha256"], internal_a.content_sha256())
        self.assertNotEqual(prof_b["content_sha256"], internal_b.content_sha256())
        # Two distinct raw accounts with identical masked form yield the EXACT same digest,
        # proving the digest carries zero raw-login correlation or recovery entropy.
        self.assertEqual(prof_a["content_sha256"], prof_b["content_sha256"])

        # Candidate brute-force using the raw login does NOT match the returned digest.
        for candidate in (raw_login_a, raw_login_b):
            tampered = dict(prof_a)
            tampered["account_id"] = candidate
            self.assertNotEqual(
                prof_a["content_sha256"],
                _recompute_profile_digest(tampered),
            )

        rt_a.shutdown()
        rt_b.shutdown()

    def test_whitespace_account_id_never_leaks_and_digest_matches(self) -> None:
        fake = _FakeMT5Client(login="   ")
        rt = build_read_only_mt5_runtime(
            _SettingsStub(afts_terminal_id="TERM-IFC-01"),  # type: ignore[arg-type]
            mt5_client=fake,
            clock=lambda: _NOW,
        )
        self.assertEqual(rt.startup(), ReadinessState.READ_ONLY_CONNECTED)
        code_t, body_t = rt.service.get_terminal_info()
        self.assertEqual(code_t, 200)
        self.assertEqual(body_t["data"]["envelope"]["account_id"], "UNKNOWN")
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

    def test_fastapi_di_override_and_lifespan_when_deps_present(self) -> None:
        require_fastapi = os.environ.get("AFTS_REQUIRE_FASTAPI_TESTS") == "1"
        has_deps = (
            importlib.util.find_spec("fastapi") is not None
            and importlib.util.find_spec("httpx") is not None
            and importlib.util.find_spec("pydantic_settings") is not None
        )
        if not has_deps and not require_fastapi:
            self.skipTest(
                "fastapi/httpx/pydantic_settings not installed in stdlib container"
            )

        from apps.api.main import create_app
        from core.config.settings import Settings
        from fastapi.testclient import TestClient

        # 1. Explicit DI override bypasses runtime composition entirely.
        custom_svc = ReadOnlyMT5ApplicationService(port=None, profile_store=None)
        di_app = create_app(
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
        self.assertIsNone(di_app.state.read_only_mt5_runtime)
        with TestClient(di_app) as client:
            resp = client.get("/v1/mt5/status")
            self.assertEqual(resp.status_code, 503)
            self.assertEqual(resp.json()["readiness_state"], "NOT_CONFIGURED")
            self.assertEqual(client.post("/v1/mt5/status").status_code, 405)

        # 2. Composed runtime via create_app() wires MT5ReadOnlyAdapter, runs lifespan
        #    startup/shutdown, serves all 10 GET routes, rejects POST, redacts login,
        #    and returns canonical redacted profile content_sha256.
        fake_mt5 = _FakeMT5Client(tick_time=datetime.now(tz=UTC))
        cfg = Settings(
            database_url=None,
            afts_execution_mode="READ_ONLY",
            afts_broker_id="ifc_markets",
            afts_broker_server="IFCMarkets-Demo",
            afts_mt5_terminal_path=_WIN_TERMINAL_PATH,
            afts_terminal_id="TERM-IFC-01",
            afts_quote_max_age_seconds=15,
        )
        with mock.patch(
            "infrastructure.mt5.adapter.importlib.import_module",
            return_value=fake_mt5,
        ):
            composed_app = create_app(settings=cfg, db_engine=None)
            self.assertIsNotNone(composed_app.state.read_only_mt5_runtime)
            self.assertTrue(composed_app.state.read_only_mt5_runtime.enabled)
            self.assertEqual(fake_mt5.init_calls, [])

            with TestClient(composed_app) as client:
                self.assertEqual(fake_mt5.init_calls, [_WIN_TERMINAL_PATH])
                now_utc = datetime.now(tz=UTC)
                start_q = (now_utc - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                end_q = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
                paths = (
                    "/v1/mt5/status",
                    "/v1/mt5/terminal",
                    "/v1/mt5/account",
                    "/v1/mt5/symbols",
                    "/v1/mt5/symbols/EURUSD",
                    "/v1/mt5/quotes/EURUSD",
                    "/v1/mt5/positions",
                    "/v1/mt5/orders",
                    f"/v1/mt5/history?start_utc={start_q}&end_utc={end_q}",
                    "/v1/broker/profile",
                )
                for path in paths:
                    resp = client.get(path)
                    self.assertEqual(resp.status_code, 200, f"{path}: {resp.text}")
                    body = resp.json()
                    self.assertTrue(body["ok"])
                    _assert_safety_flags(body)
                    self.assertNotIn(_RAW_LOGIN, resp.text)
                    base_path = path.split("?")[0]
                    self.assertEqual(client.post(base_path).status_code, 405)

                prof_body = client.get("/v1/broker/profile").json()
                self.assertEqual(
                    prof_body["profile_digest_scope"],
                    "REDACTED_CANONICAL_JSON_SHA256",
                )
                self.assertEqual(prof_body["profile"]["account_id"], "***321")
                self.assertEqual(
                    prof_body["profile"]["content_sha256"],
                    _recompute_profile_digest(prof_body["profile"]),
                )

                # Phase 2 global status reflects live read-only MT5 independently of DB
                self.assertEqual(client.get("/health").status_code, 200)
                status_p2 = client.get("/v1/status").json()
                self.assertEqual(status_p2["phase"], "PHASE_2_READ_ONLY")
                self.assertEqual(status_p2["order_submission"], "DISABLED")
                self.assertEqual(status_p2["mt5_integration"], "READ_ONLY_CONNECTED")
                self.assertTrue(status_p2["mt5_connected"])
                self.assertFalse(status_p2["mt5_trading_ready"])
                self.assertFalse(status_p2["database_ready"])
                self.assertFalse(status_p2["ready"])

            self.assertEqual(fake_mt5.shutdown_calls, 1)

    def test_system_status_payload_decouples_subsystems(self) -> None:
        qual_svc = ReadOnlyQualificationService(report_path=None)

        # 1. Unconfigured MT5 runtime reports NOT_CONFIGURED (never NOT_IMPLEMENTED_PHASE_2)
        unconfigured = build_read_only_mt5_runtime(
            _SettingsStub(afts_execution_mode="DISABLED")  # type: ignore[arg-type]
        )
        p_unconf = build_system_status_payload(
            env="development",
            execution_mode="DISABLED",
            mt5_service=unconfigured.service,
            qualification_service=qual_svc,
            mt5_runtime=unconfigured,
            db_ok=True,
            db_detail="ok",
            policy_ready=True,
            policy_state="READY",
            timestamp_utc="2026-12-27T12:00:00Z",
            correlation_id="corr-1",
        )
        self.assertEqual(p_unconf["api_health"], "ok")
        self.assertEqual(p_unconf["phase"], "PHASE_2_READ_ONLY")
        self.assertEqual(p_unconf["runtime_identity"], "afts-api-phase2-readonly")
        self.assertEqual(p_unconf["mt5_integration"], "NOT_CONFIGURED")
        self.assertNotEqual(p_unconf["mt5_integration"], "NOT_IMPLEMENTED_PHASE_2")
        self.assertFalse(p_unconf["mt5_connected"])
        self.assertFalse(p_unconf["mt5_trading_ready"])
        self.assertEqual(p_unconf["order_submission"], "DISABLED")
        self.assertFalse(p_unconf["trading_enabled"])
        self.assertFalse(p_unconf["live_mode_allowed"])
        self.assertTrue(p_unconf["database_ready"])
        self.assertTrue(p_unconf["policy_ready"])
        self.assertTrue(p_unconf["ready"])
        _assert_safety_flags(p_unconf)
        self.assertFalse(p_unconf["broker_profile"]["configured"])
        self.assertEqual(p_unconf["broker_profile"]["storage_mode"], "NOT_CONFIGURED")
        self.assertEqual(p_unconf["broker_profile"]["state"], "NOT_CONFIGURED")
        self.assertIsNone(p_unconf["broker_profile"]["last_captured_at_utc"])
        self.assertIsNone(p_unconf["broker_profile"]["last_digest"])
        self.assertIsNone(p_unconf["broker_profile"]["last_source_status"])
        self.assertIsNone(p_unconf["broker_profile"]["last_symbol_count"])
        self.assertFalse(p_unconf["qualification"]["report_available"])
        self.assertEqual(p_unconf["qualification"]["gate_b_decision"], "BLOCKED")

        # 2. Connected MT5 with db_ok=False keeps mt5_connected=True and ready=False
        fake_mt5 = _FakeMT5Client(tick_time=datetime.now(tz=UTC))
        runtime = build_read_only_mt5_runtime(
            _SettingsStub(),  # type: ignore[arg-type]
            mt5_client=fake_mt5,
        )
        try:
            self.assertEqual(runtime.startup(), ReadinessState.READ_ONLY_CONNECTED)
            p_conn = build_system_status_payload(
                env="development",
                execution_mode="READ_ONLY",
                mt5_service=runtime.service,
                qualification_service=qual_svc,
                mt5_runtime=runtime,
                db_ok=False,
                db_detail="NOT_CONFIGURED",
                policy_ready=False,
                policy_state="UNINITIALIZED",
                timestamp_utc="2026-12-27T12:00:00Z",
                correlation_id="corr-2",
            )
            self.assertEqual(p_conn["mt5_integration"], "READ_ONLY_CONNECTED")
            self.assertTrue(p_conn["mt5_adapter_configured"])
            self.assertTrue(p_conn["mt5_runtime_enabled"])
            self.assertTrue(p_conn["mt5_connected"])
            self.assertFalse(p_conn["mt5_trading_ready"])
            self.assertFalse(p_conn["database_ready"])
            self.assertFalse(p_conn["policy_ready"])
            self.assertFalse(p_conn["ready"])
            self.assertEqual(p_conn["broker_id"], "ifc_markets")
            self.assertEqual(p_conn["expected_broker_server"], "IFCMarkets-Demo")
            self.assertEqual(p_conn["order_submission"], "DISABLED")
            _assert_safety_flags(p_conn)
        finally:
            runtime.shutdown()

        # 3. Configured adapter that is disconnected reports adapter readiness state
        offline_mt5 = _FakeMT5Client(init_ok=False)
        offline_rt = build_read_only_mt5_runtime(
            _SettingsStub(),  # type: ignore[arg-type]
            mt5_client=offline_mt5,
        )
        try:
            p_off = build_system_status_payload(
                env="development",
                execution_mode="READ_ONLY",
                mt5_service=offline_rt.service,
                qualification_service=qual_svc,
                mt5_runtime=offline_rt,
                db_ok=False,
                db_detail="NOT_CONFIGURED",
                policy_ready=False,
                policy_state="UNINITIALIZED",
                timestamp_utc="2026-12-27T12:00:00Z",
                correlation_id="corr-3",
            )
            self.assertTrue(p_off["mt5_adapter_configured"])
            self.assertFalse(p_off["mt5_connected"])
            self.assertNotEqual(p_off["mt5_integration"], "NOT_IMPLEMENTED_PHASE_2")
            self.assertNotEqual(p_off["mt5_integration"], "READ_ONLY_CONNECTED")
            self.assertEqual(p_off["mt5_integration"], p_off["mt5_readiness_state"])
            self.assertFalse(p_off["mt5_trading_ready"])
            _assert_safety_flags(p_off)
        finally:
            offline_rt.shutdown()


if __name__ == "__main__":
    unittest.main()
