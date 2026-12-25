"""FastAPI HTTP integration tests for ALL 10 Phase 2 strict READ-ONLY endpoints.

Uses explicitly labeled DataSourceStatus.SIMULATED adapters ONLY.
Never represents simulated responses as real MT5 or Windows verification.
Executed automatically in GitHub Actions CI and Windows venv (skipped when
fastapi/pydantic/httpx are not installed in a stdlib-only container).
"""

from __future__ import annotations

import ipaddress
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

fastapi_testclient = pytest.importorskip("fastapi.testclient")
pydantic = pytest.importorskip("pydantic")

from apps.api.main import create_app  # noqa: E402
from apps.application.read_only_mt5_service import (  # noqa: E402
    ReadOnlyMT5ApplicationService,
)
from core.broker.models import (  # noqa: E402
    AccountInfoDTO,
    BarDTO,
    BrokerCapabilityProfile,
    DataSourceStatus,
    DataValidityStatus,
    FreshnessStatus,
    HistoryDealDTO,
    HistoryOrderDTO,
    OrderDTO,
    PositionDTO,
    ReadinessState,
    ReadOnlyEnvelope,
    SymbolSpecDTO,
    TerminalInfoDTO,
    TickQuoteDTO,
)
from core.config.settings import Settings  # noqa: E402

_NOW = datetime.now(tz=UTC)


def _assert_safety_flags(body: dict[str, Any]) -> None:
    assert body["trading_authorized"] is False
    assert body["execution_enabled"] is False
    assert body["phase_4_execution"] == "NOT_AUTHORIZED"
    assert body["demo_order_permission"] is False
    assert body["live_order_permission"] is False


class _SimulatedReadOnlyPort:
    """Explicitly labeled SIMULATED MT5ReadOnlyPort double for HTTP tests."""

    def __init__(self, *, stale_tick: bool = False, incomplete_profile: bool = False) -> None:
        self._stale_tick = stale_tick
        self._incomplete_profile = incomplete_profile

    def _env(
        self,
        *,
        symbol: str | None = None,
        freshness: FreshnessStatus = FreshnessStatus.FRESH,
    ) -> ReadOnlyEnvelope:
        return ReadOnlyEnvelope(
            source_id="sim-http-test",
            source_status=DataSourceStatus.SIMULATED,
            terminal_id="TERM-SIM-01",
            broker_server="SIMULATED-DEMO-SERVER",
            account_id="100001",
            retrieved_at_utc=_NOW,
            source_timestamp_utc=_NOW,
            freshness=freshness,
            validity=DataValidityStatus.VALID,
            symbol=symbol,
        )

    def _spec(self) -> SymbolSpecDTO:
        if self._incomplete_profile:
            return SymbolSpecDTO(symbol="EURUSD")
        return SymbolSpecDTO(
            symbol="EURUSD",
            base_currency="EUR",
            quote_currency="USD",
            profit_currency="USD",
            margin_currency="EUR",
            digits=5,
            point=Decimal("0.00001"),
            trade_tick_size=Decimal("0.00001"),
            trade_tick_value=Decimal("1"),
            contract_size=Decimal("100000"),
            volume_min=Decimal("0.01"),
            volume_max=Decimal("100"),
            volume_step=Decimal("0.01"),
            calculation_mode="0",
        )

    def get_readiness_state(self) -> ReadinessState:
        return ReadinessState.READ_ONLY_CONNECTED

    def get_source_status(self) -> DataSourceStatus:
        return DataSourceStatus.SIMULATED

    def read_terminal_info(self) -> TerminalInfoDTO:
        return TerminalInfoDTO(
            envelope=self._env(),
            connected=True,
            build=4500,
            version_text="5.0.4500",
            terminal_path=None,
            data_path=None,
            company="SIMULATED BROKER",
            name="MetaTrader 5 SIM",
            trade_allowed_flag_observed=False,
        )

    def read_account_info(self) -> AccountInfoDTO:
        return AccountInfoDTO(
            envelope=self._env(),
            login="100001",
            server="SIMULATED-DEMO-SERVER",
            company="SIMULATED BROKER",
            currency="USD",
            account_type="DEMO",
            balance=Decimal("2000.00"),
            balance_raw="2000.00",
            equity=Decimal("2000.00"),
            equity_raw="2000.00",
            margin=Decimal("0"),
            margin_raw="0",
            margin_free=Decimal("2000.00"),
            margin_free_raw="2000.00",
            leverage=100,
            trade_allowed_observed=False,
            trade_expert_observed=False,
        )

    def read_symbols(self) -> tuple[SymbolSpecDTO, ...]:
        return (self._spec(),)

    def read_symbol_info(self, symbol: str) -> tuple[ReadOnlyEnvelope, SymbolSpecDTO]:
        return self._env(symbol=symbol), self._spec()

    def read_tick(self, symbol: str) -> TickQuoteDTO:
        fr = FreshnessStatus.STALE if self._stale_tick else FreshnessStatus.FRESH
        return TickQuoteDTO(
            envelope=self._env(symbol=symbol, freshness=fr),
            symbol=symbol,
            bid=Decimal("1.08450"),
            bid_raw="1.08450",
            ask=Decimal("1.08465"),
            ask_raw="1.08465",
        )

    def read_bars(
        self, symbol: str, timeframe: str, start_utc: datetime, end_utc: datetime
    ) -> tuple[ReadOnlyEnvelope, tuple[BarDTO, ...]]:
        _ = (timeframe, start_utc, end_utc)
        return self._env(symbol=symbol), ()

    def read_ticks_history(
        self, symbol: str, start_utc: datetime, end_utc: datetime
    ) -> tuple[ReadOnlyEnvelope, tuple[TickQuoteDTO, ...]]:
        _ = (start_utc, end_utc)
        return self._env(symbol=symbol), ()

    def read_positions(self) -> tuple[ReadOnlyEnvelope, tuple[PositionDTO, ...]]:
        return self._env(), ()

    def read_orders(self) -> tuple[ReadOnlyEnvelope, tuple[OrderDTO, ...]]:
        return self._env(), ()

    def read_history(
        self, start_utc: datetime, end_utc: datetime
    ) -> tuple[ReadOnlyEnvelope, tuple[HistoryOrderDTO, ...], tuple[HistoryDealDTO, ...]]:
        _ = (start_utc, end_utc)
        return self._env(), (), ()

    def capture_broker_profile(self, profile_version: str) -> BrokerCapabilityProfile:
        return BrokerCapabilityProfile(
            broker_id="SIMULATED-BROKER",
            broker_company="SIMULATED BROKER",
            broker_server="SIMULATED-DEMO-SERVER",
            account_id="100001",
            account_currency="USD",
            account_type="DEMO",
            terminal_id="TERM-SIM-01",
            captured_at_utc=_NOW,
            profile_version=profile_version,
            source_status=DataSourceStatus.SIMULATED,
            symbols=(self._spec(),),
        )


_ALL_TEN_GET_PATHS: tuple[str, ...] = (
    "/v1/mt5/status",
    "/v1/mt5/terminal",
    "/v1/mt5/account",
    "/v1/mt5/symbols",
    "/v1/mt5/symbols/EURUSD",
    "/v1/mt5/quotes/EURUSD",
    "/v1/mt5/positions",
    "/v1/mt5/orders",
    "/v1/mt5/history?start_utc=2026-12-20T00:00:00Z&end_utc=2026-12-25T00:00:00Z",
    "/v1/broker/profile",
)


def test_settings_reject_non_loopback_host() -> None:
    unspecified_ipv4 = str(ipaddress.IPv4Address(0))
    for bad_host in (unspecified_ipv4, "::", "192.168.1.10"):
        with pytest.raises(pydantic.ValidationError):
            Settings(afts_api_host=bad_host)
    for ok_host in ("127.0.0.1", "localhost", "::1"):
        cfg = Settings(afts_api_host=ok_host)
        assert cfg.afts_api_host == ok_host


def test_default_unconfigured_app_fails_closed_on_all_ten_endpoints() -> None:
    app = create_app(settings=Settings(database_url=None), db_engine=None)
    client = fastapi_testclient.TestClient(app)

    # Confirm zero mutation routes exist on /v1/mt5/* or /v1/broker/*
    for route in app.routes:
        path = getattr(route, "path", "")
        if path.startswith("/v1/mt5") or path.startswith("/v1/broker"):
            methods = set(getattr(route, "methods", ()))
            assert methods <= {"GET", "HEAD"}, f"Mutation method found on {path}: {methods}"

    for path in _ALL_TEN_GET_PATHS:
        resp = client.get(path)
        assert resp.status_code == 503, f"Expected 503 for {path}, got {resp.status_code}"
        body = resp.json()
        assert body["ok"] is False
        assert body["readiness_state"] == "NOT_CONFIGURED"
        _assert_safety_flags(body)
        assert "X-Correlation-ID" in resp.headers
        assert resp.headers["X-Content-Type-Options"] == "nosniff"
        # No mutation methods allowed
        base_path = path.split("?")[0]
        assert client.post(base_path).status_code == 405


def test_simulated_port_returns_200_and_exact_envelope_on_all_ten_endpoints() -> None:
    svc = ReadOnlyMT5ApplicationService(port=_SimulatedReadOnlyPort())
    app = create_app(
        settings=Settings(database_url=None),
        db_engine=None,
        read_only_mt5_service=svc,
    )
    client = fastapi_testclient.TestClient(app)

    for path in _ALL_TEN_GET_PATHS:
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"
        body = resp.json()
        assert body["ok"] is True
        assert body["readiness_state"] == "READ_ONLY_CONNECTED"
        _assert_safety_flags(body)

    status_body = client.get("/v1/mt5/status").json()
    assert status_body["source_status"] == "SIMULATED"
    assert status_body["mt5_real_runtime_verified"] is False

    prof_body = client.get("/v1/broker/profile").json()
    assert prof_body["profile"]["source_status"] == "SIMULATED"
    assert prof_body["profile"]["is_complete"] is True
    assert len(prof_body["profile"]["content_sha256"]) == 64

    # Invalid symbol & time range return 400 with full safety invariants
    bad_sym = client.get("/v1/mt5/symbols/BAD$SYM")
    assert bad_sym.status_code == 400
    assert bad_sym.json()["error"]["code"] == "INVALID_SYMBOL"
    _assert_safety_flags(bad_sym.json())

    bad_hist = client.get(
        "/v1/mt5/history?start_utc=2026-12-25T00:00:00&end_utc=2026-12-26T00:00:00Z"
    )
    assert bad_hist.status_code == 400
    assert bad_hist.json()["error"]["code"] == "INVALID_TIME_RANGE"
    _assert_safety_flags(bad_hist.json())


def test_stale_quote_and_incomplete_profile_fail_closed_with_503() -> None:
    stale_svc = ReadOnlyMT5ApplicationService(port=_SimulatedReadOnlyPort(stale_tick=True))
    stale_client = fastapi_testclient.TestClient(
        create_app(
            settings=Settings(database_url=None),
            db_engine=None,
            read_only_mt5_service=stale_svc,
        )
    )
    q = stale_client.get("/v1/mt5/quotes/EURUSD")
    assert q.status_code == 503
    assert q.json()["readiness_state"] == "DATA_STALE"
    _assert_safety_flags(q.json())

    inc_svc = ReadOnlyMT5ApplicationService(
        port=_SimulatedReadOnlyPort(incomplete_profile=True)
    )
    inc_client = fastapi_testclient.TestClient(
        create_app(
            settings=Settings(database_url=None),
            db_engine=None,
            read_only_mt5_service=inc_svc,
        )
    )
    p = inc_client.get("/v1/broker/profile")
    assert p.status_code == 503
    assert p.json()["readiness_state"] == "BROKER_PROFILE_INCOMPLETE"
    _assert_safety_flags(p.json())

    # Future/reversed range check
    end_ts = (_NOW - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    start_ts = _NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
    rev = inc_client.get(f"/v1/mt5/history?start_utc={start_ts}&end_utc={end_ts}")
    assert rev.status_code == 400
    _assert_safety_flags(rev.json())
